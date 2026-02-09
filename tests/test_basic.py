import json
import os
import subprocess
import sys
import tempfile

import pytest

from loglens.normalizer import normalize_line
from loglens.analyzer import analyze_lines, Signature
from loglens.cli import main


# ---------------------------------------------------------------------------
# Normalization tests
# ---------------------------------------------------------------------------

class TestNormalization:
    def test_iso8601_timestamp(self):
        line = "2024-01-15T10:30:45.123Z ERROR something broke"
        result = normalize_line(line)
        assert "2024" not in result
        assert "<TIMESTAMP>" in result

    def test_iso8601_with_offset(self):
        line = "2024-01-15T10:30:45+05:30 WARN timeout"
        result = normalize_line(line)
        assert "<TIMESTAMP>" in result

    def test_iso8601_space_separator(self):
        line = "2024-01-15 10:30:45 ERROR db failure"
        result = normalize_line(line)
        assert "<TIMESTAMP>" in result

    def test_syslog_timestamp(self):
        line = "Jan 15 10:30:45 myhost kernel: segfault"
        result = normalize_line(line)
        assert "<TIMESTAMP>" in result

    def test_apache_timestamp(self):
        line = "10/Oct/2024:13:55:36 +0000 GET /index.html"
        result = normalize_line(line)
        assert "<TIMESTAMP>" in result

    def test_uuid_replaced(self):
        line = "Request 550e8400-e29b-41d4-a716-446655440000 failed"
        result = normalize_line(line)
        assert "550e8400" not in result
        assert "<UUID>" in result

    def test_hex_string_long(self):
        line = "Hash: 0x1a2b3c4d5e6f7 invalid"
        result = normalize_line(line)
        assert "<HEX>" in result

    def test_hex_without_prefix(self):
        line = "Commit deadbeef01234 merged"
        result = normalize_line(line)
        assert "<HEX>" in result

    def test_numeric_ids_replaced(self):
        line = "User 12345 failed login from 10.0.0.1 port 8080"
        result = normalize_line(line)
        assert "12345" not in result
        assert "8080" not in result
        assert "<NUM>" in result

    def test_preserves_words(self):
        line = "ERROR: connection refused"
        result = normalize_line(line)
        assert "ERROR" in result
        assert "connection refused" in result

    def test_multiple_replacements(self):
        line = "2024-01-15T10:30:45Z user 42 req 550e8400-e29b-41d4-a716-446655440000 failed"
        result = normalize_line(line)
        assert "<TIMESTAMP>" in result
        assert "<NUM>" in result
        assert "<UUID>" in result


# ---------------------------------------------------------------------------
# Analyzer / grouping tests
# ---------------------------------------------------------------------------

class TestAnalyzer:
    def test_groups_similar_lines(self):
        lines = [
            "2024-01-15T10:00:00Z ERROR connection refused to host db-1",
            "2024-01-15T10:01:00Z ERROR connection refused to host db-2",
            "2024-01-15T10:02:00Z ERROR connection refused to host db-3",
        ]
        sigs = analyze_lines(lines)
        # All three lines should group into one signature
        assert len(sigs) == 1
        assert sigs[0].count == 3

    def test_different_patterns_separate(self):
        lines = [
            "ERROR connection refused",
            "ERROR disk full",
        ]
        sigs = analyze_lines(lines)
        assert len(sigs) == 2

    def test_counts_are_correct(self):
        lines = [
            "ERROR timeout on request 1",
            "ERROR timeout on request 2",
            "ERROR timeout on request 3",
            "WARN disk usage 90%",
        ]
        sigs = analyze_lines(lines)
        timeout_sig = [s for s in sigs if "timeout" in s.pattern][0]
        assert timeout_sig.count == 3
        disk_sig = [s for s in sigs if "disk" in s.pattern][0]
        assert disk_sig.count == 1

    def test_sorted_by_descending_frequency(self):
        lines = [
            "ERROR a",
            "ERROR b",
            "ERROR b",
            "ERROR c",
            "ERROR c",
            "ERROR c",
        ]
        sigs = analyze_lines(lines)
        counts = [s.count for s in sigs]
        assert counts == sorted(counts, reverse=True)

    def test_deterministic_ordering(self):
        """Running analyze_lines twice on the same input produces identical order."""
        lines = [
            "ERROR alpha 1",
            "ERROR beta 2",
            "ERROR alpha 3",
            "ERROR beta 4",
        ]
        result1 = analyze_lines(lines)
        result2 = analyze_lines(lines)
        assert [(s.pattern, s.count) for s in result1] == [
            (s.pattern, s.count) for s in result2
        ]

    def test_ties_broken_deterministically(self):
        """When two signatures have the same count, they are ordered by pattern."""
        lines = [
            "ERROR aaa",
            "ERROR zzz",
        ]
        sigs = analyze_lines(lines)
        assert sigs[0].pattern < sigs[1].pattern

    def test_sample_preserved(self):
        lines = [
            "2024-01-15T10:00:00Z ERROR db timeout",
            "2024-01-15T11:00:00Z ERROR db timeout",
        ]
        sigs = analyze_lines(lines)
        assert sigs[0].sample == "2024-01-15T10:00:00Z ERROR db timeout"

    def test_empty_lines_skipped(self):
        lines = ["", "ERROR something", "", "\n"]
        sigs = analyze_lines(lines)
        assert len(sigs) == 1

    def test_empty_input(self):
        sigs = analyze_lines([])
        assert sigs == []


# ---------------------------------------------------------------------------
# CLI tests
# ---------------------------------------------------------------------------

class TestCLI:
    def _write_logfile(self, lines: list[str]) -> str:
        f = tempfile.NamedTemporaryFile(
            mode="w", suffix=".log", delete=False
        )
        f.write("\n".join(lines) + "\n")
        f.close()
        return f.name

    def test_analyze_human_output(self, capsys):
        path = self._write_logfile([
            "ERROR timeout on request 1",
            "ERROR timeout on request 2",
            "WARN low memory",
        ])
        try:
            with pytest.raises(SystemExit) as exc_info:
                main(["analyze", path])
            assert exc_info.value.code == 0
            output = capsys.readouterr().out
            assert "(2x)" in output
            assert "(1x)" in output
        finally:
            os.unlink(path)

    def test_analyze_json_output(self, capsys):
        path = self._write_logfile([
            "ERROR timeout on request 1",
            "ERROR timeout on request 2",
            "WARN low memory",
        ])
        try:
            with pytest.raises(SystemExit) as exc_info:
                main(["analyze", "--json", path])
            assert exc_info.value.code == 0
            output = capsys.readouterr().out
            data = json.loads(output)
            assert isinstance(data, list)
            assert len(data) == 2
            assert data[0]["count"] == 2
            assert "pattern" in data[0]
            assert "sample" in data[0]
        finally:
            os.unlink(path)

    def test_json_output_schema_stable(self, capsys):
        path = self._write_logfile(["ERROR foo 1"])
        try:
            with pytest.raises(SystemExit) as exc_info:
                main(["analyze", "--json", path])
            assert exc_info.value.code == 0
            data = json.loads(capsys.readouterr().out)
            entry = data[0]
            assert set(entry.keys()) == {"pattern", "count", "sample"}
        finally:
            os.unlink(path)

    def test_top_flag(self, capsys):
        words = ["alpha", "bravo", "charlie", "delta", "echo",
                 "foxtrot", "golf", "hotel", "india", "juliet",
                 "kilo", "lima", "mike", "november", "oscar",
                 "papa", "quebec", "romeo", "sierra", "tango"]
        lines = [f"ERROR {w} failed" for w in words]
        path = self._write_logfile(lines)
        try:
            with pytest.raises(SystemExit) as exc_info:
                main(["analyze", "--top", "5", "--json", path])
            assert exc_info.value.code == 0
            data = json.loads(capsys.readouterr().out)
            assert len(data) == 5
        finally:
            os.unlink(path)

    def test_missing_file_exit_code_1(self):
        with pytest.raises(SystemExit) as exc_info:
            main(["analyze", "/nonexistent/file.log"])
        assert exc_info.value.code == 1

    def test_no_subcommand_exit_code_2(self):
        with pytest.raises(SystemExit) as exc_info:
            main([])
        assert exc_info.value.code == 2

    def test_cli_entry_point(self):
        """Verify the CLI can be invoked as `python -m loglens.cli`."""
        result = subprocess.run(
            [sys.executable, "-m", "loglens.cli"],
            capture_output=True, text=True,
        )
        assert result.returncode == 2
