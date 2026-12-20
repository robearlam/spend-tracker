# T011 orchestrator notes

- Plan, Build (805a96d) done. I re-ran `factory/validate all`: 5/5 pass.
- Correctness pass (code-review medium): 5 findings, all nits (Other-protected error swaps full page into drawer; edit_save non-numeric colour_index silently ignored; starter toggle treats missing `enabled` as off; rule form lacks hx-disabled-elt; safe_next prefix too loose).
- QA (Pass With Minor Issues): confirmed findings 1-4 as low/non-blocking (all need a stale or crafted request); rejected 5 (`safe_next` follows the plan, not an open redirect). Acceptance assertions unedited. The auth-gate test edit and the `category_options()` driver fallback are acceptable.
- Advanced to Ship. The factory ships it.

## Follow-ups
- Tidy T011 edge cases: return a small error fragment (not a full page) for HTMX requests that hit Other-protected errors; make `edit_save` reject a non-numeric `colour_index`; reject a missing or invalid `enabled` on the starter toggle; add `hx-disabled-elt` to `_rule_form.html`; consider tightening `safe_next`.
