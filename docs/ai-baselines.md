# AI-generated test baselines

The test files under `projects/*/api/ai/generated/` were written by Claude and committed. Later runs trust them, so they are baselines. This page explains how they are versioned.

## The problem it solves

Until December 11, 2026 the repo recorded nothing about these files beyond a "Generated" date in the header:

- Which model wrote them was not recorded. When the pinned model changes, nobody could tell which files came from the old model.
- Two of the three files were edited by hand after generation, despite their "DO NOT EDIT MANUALLY" header, and no review was recorded.
- A hand edit that weakened an assertion would merge as a normal code change.

## The manifest

`projects/ai_generated_manifest.json` has one entry per generated file:

| Field | Meaning |
|---|---|
| model | The model id that generated the file. `unrecorded` for files made before the manifest existed |
| generator | The script that generated it |
| generated_on | Generation date |
| sha256 | Fingerprint of the file as last reviewed |
| status | `approved` or `pending-review` |
| reviewed_by, reviewed_on | The human sign-off |
| notes | History worth knowing, such as earlier hand edits |

## The rules

`tests/unit/test_ai_baselines.py` runs in every unit run.

| Situation | Result | Why |
|---|---|---|
| A generated file has no manifest entry | Fails | Every baseline must be tracked |
| An entry has no file | Fails | The manifest must match the repo |
| A file changed since its last review | Fails | A change to an AI baseline needs a human sign-off |
| A file is pending review | Warning | Known work, not a broken build |
| The file's model differs from the pinned `GENERATOR_MODEL` | Warning | A model upgrade is a planned re-baselining event, not a red build and not a silent green one |

## The workflow

1. Regenerate: `python generate_tests.py` (or the fintech or insurance script). The script writes the file and records it in the manifest as `pending-review`, with the pinned model and a new fingerprint.
2. A human reads the diff and runs the tests.
3. Approve: `python scripts/ai_baselines.py approve <file> --reviewer "Name"`.
4. Check at any time: `python scripts/ai_baselines.py status`.

A hand edit follows the same path: after the edit, a reviewer runs `approve`, and the commit carries both the edit and the sign-off.

## Current state (December 11, 2026)

All three files are `pending-review`. They were generated in June and July 2026 before the manifest existed; the model, `claude-sonnet-4-6`, comes from git history (the generator's default model at each generating commit). The insurance file is unchanged since generation. The FHIR and fintech files were hand-edited afterwards. Approving them is a human decision for the framework owner.
