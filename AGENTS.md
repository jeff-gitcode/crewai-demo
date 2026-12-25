End-to-end tests use e2e; read .agents/skills/e2e/SKILL.md before writing or running one.

## Code intelligence indexes

- GitNexus storage is per repository/worktree and OS. Before graph queries or `detect-changes`, confirm the index is `owned` for the current worktree; if it reports `foreign` or is missing, run `gitnexus analyze --force --index-only` in the worktree (or report the limitation). Never treat `foreign`, empty, or `UNKNOWN` results as clean.
- CodeGraph indexes are per worktree; run `codegraph init` in the worktree before `codegraph explore` there.

## Reports and media

- Allure reports use Allure 3 (`allure` package), not `allure-commandline`. Delete stale `allure-results/` before a fresh recording; `allure generate --clean` only clears the output directory.
- E2E video records the browser, not CLI/headless work. For CLI-only phases, set `video: 'off'` and use `app.startRecording()` after `app.open()` or show a read-only live dashboard of real state; keep retry attempts out of recorded `test.step` beats.
- `mov_text` subtitles are invisible in HTML5/Allure previews; burn ASS subtitles for visible captions. Verify media with ffmpeg frame extraction and `volumedetect`.
- README video embeds use a GIF preview plus MP4/VTT links; relative `<video>` tags do not render reliably.

## Commits

- Stage explicit paths; do not sweep unrelated untracked directories.
- Never commit `.env` or real credentials; `.env.example` templates are allowed (`!.env.example`).
- Do not commit generated `.e2e/`, `allure-results/`, or `allure-report/`; curated `docs/media/` assets are allowed.
