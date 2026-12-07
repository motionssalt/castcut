# CastCut fix round: remove the verification gate that blocks every download

## HARD RULE: NO APPLET WORK. USE THE PREBUILT HOST FRONT-END FROM THE REPO
Work happens in the GitHub repository. Only if your host requires a runnable front-end (for example Google AI Studio, which crashes after about 12 to 13 minutes without one): check for `host-frontend/index.html`, and use it exactly as it is. If it is missing, create this placeholder in seconds, commit it, and use it:
```html
<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>CastCut build</title></head><body style="font-family:sans-serif;padding:24px"><h1>Build in progress</h1><p>Work happens in the GitHub repository.</p></body></html>
```
Other hosts: skip this. Never design, extend or preview anything in it. It is separate from the real site in `web/`.

## Role and autonomy
You have full autonomy over implementation. Do not ask Victor questions unless the work truly cannot continue. Pick sensible defaults and log them.

## Background
CastCut (MOTIONSALT) is Victor's video clip and scene cutting tool. Repo: `motionssalt/castcut` (exists, public, continue in it). Site: https://castcut.pages.dev (Cloudflare Pages, source in `web/`, deployed by `deploy.yml`). Processing runs in GitHub Actions (Python in `pipeline/`). Victor uses only an Android phone.

## The problem
While trying to fix a playback problem, a strict "verification" system was added. Now exports are marked failed and Victor can never download his videos. **Victor wants this gate gone. A video that renders and uploads must be downloadable.** Do not try to make the strict checks pass, tune their thresholds, or replace them with a new strict gate.

Evidence (2026-12-07):
- Exports page shows one "Scene Cut" with badge "Not verified", text "Not verified for download — export again to rebuild this older file", and only a Delete button.
- `jobs/job-1796571659460-z0hd/scene/export.json` and `exports/exp-job-1796571659460-z0hd-scene-mxc301th.json` contain `"status": "failed", "ok": false` and no asset name or checks. So this export did not just fail the web check: the workflow failed and no approved file was recorded.
- The exact failing step has not been confirmed. Read the `scene-export.yml` run log first and log the real error.

## Where the gate lives (all layers must be handled)
1. `pipeline/clipforge_export.py`: `export_segments` calls `validate(...)` right after encoding, so any check raising here kills the export before upload.
2. `pipeline/export_checks.py` (`validate`, `packet_report`): demands exact H.264 profile/level, box order, timestamps, GOP 60, 2000 kbps rolling peak, A/V interleave, audio properties, color tags and more.
3. `.github/workflows/scene-export.yml` and `clips-export.yml`: the step "Verify export playback compatibility and bitrate" (`pipeline.verify_export`), then `pipeline.verify_delivery` (re-download and SHA256 match), then `pipeline.export_receipt`.
4. `pipeline/export_receipt.py`: writes `done` only when the `.verify.json` and `.delivery.json` receipts match.
5. `web/download.js` `verifiedExportAsset`: requires a hard-coded rebuild version, exact cadence, full decode, matching SHA256s, asset id, size and digest.
6. `web/exports.js`: "Verified / Not verified" badge and hides the download button.
7. `web/functions/api/release-assets/[assetId].js`: returns 409 when the asset has no sha256 digest.
8. Tests that assert the gate: look in `tests/` (`test_download.test.mjs`, `test_clipforge_export.py`, `test_interim_default_guard.py`, `test_frame_rebuild.py`, `test_workflow_contract.py`).

Note: `delivery_pass.py` imports `probe` from `export_checks.py`, and other modules import from these files. Check all imports before deleting anything.

## Queue (in order; finish each fully before the next, no skimming)

**F1. Exports must succeed.** Remove every blocking media check from the export path, both Faces Clips and Scene Cut. The only allowed failure conditions: ffmpeg errored, the output is missing or empty, ffprobe finds no video stream, or the upload failed. Any extra check you keep must only print a warning and can never raise or fail a step. Do NOT change the encoder settings or render path in this round.
Done when: both workflows run through to a release asset and a `done` record.

**F2. The site must allow downloads.** A download button appears for any export with `status: done` whose MP4 asset exists in the release with state `uploaded`. Remove the Verified/Not verified badge, the SHA256 line and the rebuild-version requirement. The download endpoint must not require a digest. Keep the existing PAT authorization, the download ticket cookie, the redirect host check and byte-range support: those are security and transfer code, not the gate.
Done when: older successful exports with a release asset are downloadable too.

**F3. Truthful failure messages.** If an export really fails, record a short real reason and the Actions run link in the export record, and show them on the Exports page, instead of "export again to rebuild this older file".

**F4. Tests and proof.** Replace the gate tests with regression tests: a normal rendered file is recorded `done` and downloadable even if it misses the old strict contract; a missing or empty file still fails. Then re-run the export for project `job-1796571659460-z0hd` (its production JSON is in `jobs/job-1796571659460-z0hd/scene/`; keep its saved audio track choice and resolution), confirm the MP4 is in the release and the deployed site offers it.
Done when: CI is green, the Pages deploy succeeded, and that real export is downloadable.

If the re-run still fails for a non-verification reason (download of the source, ffmpeg, disk space), fix that root cause too and add a test.

## State, findings and pushing
- First commit: add a new section `fix_download_gate` with this queue to the existing `BUILD_STATE.json` (do not replace old content), save this prompt as `docs/BUILD_PROMPT_DOWNLOAD_GATE.md`, and create or append `docs/FINDINGS.md`.
- On any resume, read `BUILD_STATE.json`, this prompt and `docs/FINDINGS.md` first. Do not redo finished work.
- Log every discovery, dead end and error in `docs/FINDINGS.md` as you learn it.
- Commit and push after every file or small unit, never more than about 10 minutes unpushed. Pipeline jobs also commit to `main`, so pull with rebase before pushing.
- Record the root cause of each item in its notes.

## When you are stuck
- If your sandbox cannot do something (ffmpeg, long runs, blocked network), use this repo's GitHub Actions workflows, poll the run and read the logs.
- If your normal GitHub tool fails: try `git` over HTTPS with the PAT via `GIT_ASKPASS` (never in the remote URL), then `gh` with `GH_TOKEN`, then `curl` to the REST API. If GitHub is fully unreachable, stop and report.

## Out of scope
UI redesign, encoder or playback tuning, analysis pipelines, new features.

## Final report
Keep it short: the real error from the failed run, what was removed, the run link for the successful export, and anything still open (including whether the MP4 may have playback problems on Android that Victor should test).
