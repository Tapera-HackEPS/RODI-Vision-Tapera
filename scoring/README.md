# rodi-score

Graded CLI: one JSON envelope per element, written as `<element_id>.json`.

```
uv run rodi-score l1 --in DIR --out DIR [--today YYYY-MM-DD]
```

- `l1` input: each `*.txt` is one element (file stem = id); each `*.csv` has columns `id,text`; each `*.jsonl` has `{"id","text"}` per line.
- Bad input never crashes the CLI: the element gets `status: "failed"` and the exit code stays 0. Exit code 1 means a broken environment (missing input directory, unwritable output).
- Records with an unsafe id (empty, containing a path separator, `.` or `..`) are skipped with a stderr warning.
- A one-line summary is printed to stderr: `N elements: ok=…, partial=…, failed=…`.
- `l2` and `l3` are not implemented yet and return 1.
- Accepted for all levels: `--allow-external-ai`, `--calib PATH`.
