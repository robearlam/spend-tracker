# T055 notes

- Correctness pass: 2 nits, no bugs. QA: (1) local builds linking `?v=0.0.0` is out of scope under
  PRD 007 / ADR-015, CHANGELOG wording stays (logged in decisions); (2) hidden files in the unit
  test scan confirmed, Low, not blocking.
- The Docker installer tests were skipped in both Build and QA runs; no T055 criterion needs them.

## Follow-ups

- `tests/unit/test_static_addresses.py` should skip files whose names start with a dot (a stray
  `.DS_Store` could make it fail to decode).
