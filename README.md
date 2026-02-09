# loglens

loglens is a small CLI tool that summarizes noisy logs into a ranked list of repeated error “signatures.”

It answers one simple question:

What is failing most often?

loglens is intentionally deterministic and offline. It does not attempt root-cause analysis. It reduces noise so humans can decide what to fix first.

---

## Purpose

Logs are often too verbose to read line-by-line during debugging or incident triage. loglens turns large log files into a short, ranked list of error patterns with counts and example lines.

This helps you focus attention on the problems that occur most frequently.

---

## What loglens does

Given a log file, loglens:

- Reads lines from disk
- Normalizes variable tokens (timestamps, UUIDs, long hex strings, numeric IDs)
- Groups lines by their normalized pattern (“signature”)
- Counts occurrences per signature
- Sorts results by frequency (deterministic tie-breaking)
- Outputs:
  - human-readable summary (default)
  - structured JSON (`--json`)

---

## What loglens does *not* do

loglens deliberately does not:

- stream or tail logs
- infer log formats from external schemas
- use machine learning or AI
- perform stack trace symbolication
- send data anywhere (offline only)

It is a deterministic grouping and counting tool.

---

## Installation 

loglens is a developer CLI intended to be installed using Python.

### Requirements
- Python 3.10 or newer
- pip installed for that Python

Install in editable mode from the project root:

```bash
python3 -m pip install -e .
```

## Usage

Analyze a log file (top 10 patterns by default):
```bash
loglens analyze /path/to/app.log
```
Show only the top N patterns:
```bash
loglens analyze --top 5 /path/to/app.log
```
Machine-readable output:
```bash
loglens analyze --json /path/to/app.log
```
If the loglens command is not on your PATH, you can run:
```bash
python3 -m loglens.cli analyze /path/to/app.log
```

## Exit codes

•	0 — analysis completed successfully
•	1 — invalid log file or read error
•	2 — usage error

## Example

Input log:
2024-01-15T10:00:00Z ERROR connection refused to db-1
2024-01-15T10:01:00Z ERROR connection refused to db-2
2024-01-15T10:02:00Z ERROR timeout on request id=99127

Output log:
1. (2x) <TIMESTAMP> ERROR connection refused to db-<NUM>
2. (1x) <TIMESTAMP> ERROR timeout on request id=<NUM>

# License

MIT