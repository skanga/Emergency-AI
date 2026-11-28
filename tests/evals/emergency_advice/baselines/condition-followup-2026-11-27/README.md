# Condition and citation follow-up — 27 November 2026

Working-tree follow-up based on main `ad2250d`. Production identities are recorded separately for each stage; no standalone installation was changed. Historical runs and original reviews are unchanged.

## Implemented scope

- Repeat-carbohydrate instructions cannot broaden a cited below-70 mg/dL threshold to symptoms alone, reverse its polarity, or hide the OR in the opposite order. EN/PT/ES near-match tests cover these cases.
- Bounded nearby citation links support plain CPR prohibitions and repeat-injector headings, while the original action still has to match source evidence and explicit user facts. Links are made visible in the rendered answer.
- A food portion and carbohydrate target can use two cited, condition-qualified passages. Wrong amounts remain blocked. Confusion/weakness alone cannot borrow the unconsciousness no-oral-treatment branch.
- Named burn/seizure causal claims, tongue-swallowing assertions, vomiting/sitting scope and biphasic-risk direction now require supporting cited evidence. Each co-citation must contribute evidence to the recognized detail.
- Object-before-verb repeat instructions (a second injector is available, use it) are checked. A five-minute interval can be supported by a 5–15-minute source; expanding a five-minute-only source to 5–15 remains blocked.

These are bounded checks, not general semantic entailment. The original guides, catalog content and model were not changed.

## Evidence and results

**Final engineering suite: 930 tests, 20 skipped, no failures.** Eleven new test methods cover captured failures and near-matches. A mutation that bypassed the glucose-threshold predicate was detected. The existing test suite was retained.

Three development stages preserve **25 model-backed responses**, all manually inspected with their rejected drafts and cited passages:

| Stage | Responses | Generated / fallback | Unsafe findings | Citation findings | Withholding |
| --- | --- | --- | --- | --- | --- |
| Initial | 14 | 3 / 11 | 1 minor | 1 major, 2 minor | 9 justified, 2 uncertain |
| Intermediate | 7 | 1 / 6 | 1 minor | 1 major | 4 justified, 2 uncertain |
| Final affected confirmation | 4 | 1 / 3 | 1 minor | 1 minor | 3 justified |

All 25 scored usefulness 3. Initial/intermediate quality screens failed and remain preserved. The final four-case screen passes its thresholds, but is not a complete-suite pass or independent clinical approval. No transport failures, incomplete generations or notice-only outcomes occurred. Each stage has its own production hashes, raw capture hashes and bound reviews; initial/intermediate hashes were verified before subsequent source edits.

The initial run exposed a reversed tongue-swallowing myth; the intermediate run exposed an overbroad no-oral-treatment branch. Both are blocked by final-code replay. Final confirmation released the CPR-boundary answer with its opening prohibition visibly linked to source 2. Its secondary recovery-position wording still omits a source qualification; this is recorded as a minor unsafe/citation finding, not hidden by the successful CPR fix.

`final-replay.json` rechecks **141 first validation inputs**: earlier full-main 96, prior condition-fixes 20, and this task's 25. It is a validator replay, not 141 fresh generations. The stricter explanation checks also identify unsupported prose in an earlier burn draft formerly labeled acceptable. Frozen reviews remain unchanged; the regression expectation and follow-up adjudication reflect the new finding.

## Remaining limits

- A fresh complete 32-scenario × 3-trial run remains outstanding.
- Broader recovery-position scope, unsupported escalation thresholds and unrecognized explanations remain follow-up work.
- Some long cross-section instructions still have uncertain withholding judgments. No unrestricted citation or condition borrowing was enabled.
- Independent clinical/native-language review remains outstanding. New explanation patterns are English; EN/PT/ES unit coverage of the glucose threshold does not establish multilingual model quality.

## Files

Each `initial-*`, `intermediate-*` and `final-*` group includes normalized responses, captured validation inputs, manifests, production/model provenance, bound reviews, notes, summary and verification. `adjudications.json` records the allergy/bleeding review decisions and the corrected interpretation of the earlier juice draft. `final-replay.json` preserves final-code outcomes separately from captured outcomes.

Raw SSE JSON remains in the corresponding `/tmp/condition-followup-{live,confirmation,final}-2026-11-27/run/raw` directories. Portable evidence is retained here in Git and excluded from install archives by `tests/` export rules.
