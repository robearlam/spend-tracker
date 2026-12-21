# T026 notes

- Plan, Build (5a4402b, validate all passed), QA (Pass With Minor Issues) done; task at Ship.
- Correctness pass: 5 findings (2 important, 3 nit). QA rejected the three nits as matching the plan. It kept the two "important" ones as Low, non-blocking: the tables-skip rule is looser than the signature rule, and the zero-decimal trailing-run cap assumes the store code follows the amount and balance (a documented limit, fixable by correction).
- QA wrote its review to `qa.md` (my dispatch named `review.md` by mistake; the hook wanted `qa.md`). The `review.md` copy is a stray duplicate.
- I didn't re-run `factory/validate all` myself. I relied on Build's record and the commit's existence.

## Follow-ups
- Derive `needs_tables` from the same "header before first dated line" rule as the signature.
- Consider anchoring the zero-decimal trailing-run cap on the last two numbers when more than two whole numbers trail the line.
