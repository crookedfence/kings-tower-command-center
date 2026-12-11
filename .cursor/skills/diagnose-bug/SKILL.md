---
name: diagnose-bug
description: Diagnose a Kings Tower bug. Build a pass/fail repro before guessing, then rank hypotheses. Redact secrets in every command and artifact.
---

# Diagnose a bug

Do not guess first. A tight pass/fail loop comes before a theory.

## Redact

Anything you print, save, or commit is scrubbed. Replace a client secret, refresh token, session token, or the contents of `.env` with `<REDACTED>`. Quote the line that shows the bug, not the whole log. If the redacted text is not enough, say so. Do not ask the user to paste a key.

## 1. Pass/fail

Build one command that goes red on this bug and green when it is fixed. Prefer, in order:

1. A unit test that asserts the user's exact symptom.
2. `python -m kings_tower --demo --check`, diffed against a known-good print.
3. `scripts/verify.sh` and the shot that shows the symptom (the signal line, the bezel, the hover).
4. A few lines of Python that call the function with a fixture. No window, no network.

Run it once and keep the output, redacted. The loop has to be deterministic and finish in seconds. A flake gets a tighter trigger, not a theory.

If you cannot build the loop, stop. Say what you tried. Do not list hypotheses yet.

## 2. Make it small

Cut inputs until every remaining piece is required for the red result. That small case becomes the regression test.

## 3. Hypotheses

Write 3 to 5, best first, before testing any of them. Each one predicts a change:

If X is the cause, then changing Y makes the loop go green.

Show the list. Keep going if nobody answers. Test one change at a time. Tag a temporary log `[DEBUG-kt]` and delete every one of those lines before you finish.

## 4. Fix

When a unit test can express the bug, add the failing test, watch it fail, then fix it. Re-run the original loop, not only the new test.

Before done: the original loop is green, the debug tags are gone, and the commit says which hypothesis was right.
