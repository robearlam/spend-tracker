# T028 notes

- Build: re-ran `factory/validate all` myself after Build's last lint fix; all 5 passed (2135 passed, 8 skipped).
- Correctness pass: 6 findings (all nits). QA confirmed 1-5 as non-blocking, 6 left as-is (acceptance module frozen). Verdict: Pass With Minor Issues.

## Follow-ups
- Harden `bump_pyproject` (low priority): multi-line array/string lines vs table-header regex, atomic write, lone-CR/Unicode line separators, UTF-8 BOM, single-quoted/quoted-key version forms with a clearer error message.
