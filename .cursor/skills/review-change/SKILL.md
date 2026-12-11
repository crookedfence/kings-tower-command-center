---
name: review-change
description: Review a Kings Tower diff on two axes, standards and spec, then a short QA pass. No external review tools.
---

# Review a change

Ask for the fixed point if it was not given (`main`, a SHA, a branch). Confirm it resolves and the diff is not empty:

```bash
git rev-parse <fixed-point>
git diff --merge-base <fixed-point>
git log <fixed-point>..HEAD --oneline
```

Read `.cursor/rules/kings-tower.mdc`, `.cursor/rules/karpathy-guidelines.mdc`, and `docs/design-review-checklist.md` before commenting.

## Standards

Report, per file, where the diff breaks a rule in those files. Cite the rule. These smells are judgement calls, and a project rule wins when they disagree:

- A name that hides what the value is.
- The same logic copied twice in the diff.
- A new abstraction the request did not need.
- A switch on the same status copied into a second file.

Skip anything the unit tests already enforce. Under 400 words.

## Spec

The spec is the user request, then a doc under `docs/` if one matches. Report what was asked and is missing, what landed that was not asked, and what looks done but is wrong. Quote the request. If there is no spec, say so and skip this axis. Under 400 words.

Keep the two reports separate. A change can match the spec and break a rule, or the reverse. End with the count on each axis and the worst item on each. Do not pick a single winner.

## QA pass

No browser tooling beyond the app itself. On a UI diff, the proof is `scripts/verify.sh`, and you look at the shots. On any diff:

- No order, cancel, or account call. `tests/test_safety.py` is the backstop, not a substitute for reading the diff.
- No `.env` value, key, or token in the diff, a log, or a screenshot path.
- `kings_call` strategy files are untouched unless the request said to change them.
- A packaging change still has the single `kings-tower/` folder. `tests/test_pack.py` must pass.
- A new status string is handled everywhere that string is branched on.
- Shell commands use an argument list. No `shell=True` with a formatted string.

Redact secrets before quoting a failure. Say what you ran and what the shots showed.
