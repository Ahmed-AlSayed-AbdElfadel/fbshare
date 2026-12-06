# 4.0.0 (review copy 12b)
- `post_urls` accepts exactly two forms: a reel (`/reel/<reel id>`) and a normal post (`/<page>/posts/<post id>`).
  A `share/r/<code>` link is refused (`post_url_not_a_post`); it is the share copy, not the post's address.
- The host comes from `parts.hostname` (no `netloc.split(":")`), userinfo is refused and a port other than 443 is
  refused as `post_url_bad_port`.
- docs/laptop_sequence.md step 13, config.example.json and the README note state the two forms.

# 4.0.0 (review copy 12)
- The run starts on the page's own post: `post_urls` in config.json (page -> post link), opened for every group, and the
  post-kind read runs on it. 4.0.0 had no post URL at all and opened the group page instead.
- No code path navigates to a `/groups/` URL any more; the browser refuses one outright.
- A session refuses up front, before any window is touched, when a page has no usable post link
  (`REFUSED: post_url_missing:<page>`), instead of failing on the first group.
- `calibrate --check`: geometry first, then each control on its own screen (OK / MISMATCH / NOT_ON_SCREEN), because the
  anchor check does not search and the six controls live on three different screens.

# 4.0.0 (review copy 11)
- Groups that share a normalized name: the first planned one runs, the later ones are skipped and logged
  `duplicate_name` with the count in the summary. The name cannot tell two groups apart and the id is not on screen,
  so keeping all would post twice into the same group.
- The row path has its own reason (`row_region_unknown`); a row read never reports itself as a chip read.
- `confirm_group` says honestly whether a chip was checked: `name_matches` is None when no chip exists on the UI.
- The screen table: the chip case is replaced by four row cases (match, two mismatches, unreadable), required for
  the full 20/20 before any signed release.

# 4.0.0 (review copy 10)
- calibration prints one short Arabic line per control, English name on the same line, so the terminal itself says
  what to point at; the two optional controls say they are optional and how to skip.
- docs: the post kind is chosen per post, calibrate on the exact post link pasted in, the two-screen arrangement,
  and the virtual-desktop screen-size warning.
- req 152 moves to the group row: two independent reads of the first result row, from two fresh screenshots, must
  both equal the planned group before the row is clicked (`target_unreadable` / `target_mismatch`, no click).
- `chip` and `next_button` are optional controls: a UI without them logs `chip not_calibrated` once and never
  refuses a group, and a calibrated chip stays an extra guard.
- `py -m fbshare.main import-342`: the 3.4.2 accepted_groups.csv in, every page imported, one line per page and a
  total, nothing imported when a row is bad. No manual splitting and no URL column to fill.
- `docs/audit_public.py`: the public-tree audit, and the gate before any push. It refuses key material in every form
  we know, real group ids, captions and Telegram links, and every file that belongs only on the laptop (logs,
  databases, config.json, calibration, Chrome profile, group lists, screenshots, private keys, runtime state).
  `--list-rules` prints the exact patterns; a hit exits non-zero.
- docs/key_import.md: the Gemini key chain for review (who runs `import-key`, what it reads, what it stores
  encrypted, what it prints), with a test that the printed line holds no run of the key.
- docs/manifest.md carries a tree hash over its own rows, recomputed by docs/selfcheck.py.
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
