# 4.0.0 (review copy 7)
- bridge: `_spawn` no longer builds a live command line at all; there is no `--live` anywhere in bridge.py.
- The live gate needs a successful dry run (`result='dry_ok'`) for every page in the session, not just any attempt.
- A caption list is refused instead of silently taking its first variant; captions are one string per page.
- `import-key --from <path>`: copies the Gemini key from the existing install into the DPAPI store, never printing it.
- Calibration report fields (profile, window, screen, DPI, zoom, post kind, anchor PNGs) and `calibrate --kind`.
- Reel/normal guard: the observed kind and the calibration kind must match the configured kind.
- `rollback --list/--restore/--dry-run`, with a pre-rollback snapshot.
- docs: guard proof sheet, test list, requests table with Logic Done and Laptop Done, file manifest, laptop sequence.
- No real chat id, group id, caption or personal data in the package.

- Clipboard typing for Arabic and long text; the owner's clipboard is restored.
- Chip has its own calibration item; `calibrate --check` verifies anchors without clicking; the file is saved after
  every control.
- `login` (manual login, never types credentials), `models-check` (read-only, runs before every run), `preflight`,
  `dry-windows`, `screen-test`, `screen-cases`.
- monitor.py: Telegram text/photos with scrubbing and a daily cap; chat id from settings.
- Read-only post-kind detection recorded as evidence.

Clean start. Package fbshare, .py only. Defaults in appsettings.py (hard clamps, dry pinned). Anchors/calibration v2.
Signed single-use live order (orderfile.py). Clean-state audit. Real adapters: capture, winmouse, chrome, gemini.
bridge: no install at boot, no remote live start. 3.4.2 calibration is not reused.
