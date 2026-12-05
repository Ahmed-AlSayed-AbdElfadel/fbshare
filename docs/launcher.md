# Backup-first launcher (fbshare_update_to_4.cmd)

The updater installs only `fbshare/*.py`, `tests/*.py`, `VERSION`, `README.md`, `config.example.json` and `.gitignore`.
It never ships a `.cmd`, so this file is placed by hand.

Who places it: Ahmed, by hand, in the program folder, after Rio approves the release and Main hands him the file.
Nobody else writes into that folder, and the program never downloads a `.cmd`.

How its version is checked before it is used:
1. The file name carries the target major version: `fbshare_update_to_4.cmd`.
2. Hash it and compare with this line: `certutil -hashfile fbshare_update_to_4.cmd SHA256` must print
   `fedbed87eae81c9aca013b474e70c979f666f41009aa899342ad02166b84f015`.
3. It prints the old `VERSION` it read and the backup folder it created, and it stops before the update if the
   backup copy is missing `fbshare\main.py`.
4. After it finishes, `py -m fbshare.main version` must print `fbshare 4.0.0`.

What it does, in order:
1. `backups\<stamp>-v<old VERSION>\` - a full copy of `fbshare\`, `tests\`, `VERSION`, `README.md`,
   `config.example.json`, `.gitignore`, and, when present, `config.json`, `calibration.json`, `fbshare.sqlite`.
   `logs\` is not copied and not overwritten: it is append-only history.
2. If the copy is missing `fbshare\main.py`, it stops and the update does not start.
3. `py -m fbshare.main update` - the signed in-place update.
4. `py -m fbshare.main remove-startup` - deletes the old 3.x startup scripts.
5. `py -m fbshare.main audit` - the clean-state audit.

Signature before any overwrite: `updater.maybe_update` calls `signing.check_release` and returns `refused` before the
first file is written. `test_copy6.py::TUpdateGate::test_tampered_release_is_refused_before_any_overwrite` proves it: a
zip whose `fbshare/main.py` was changed after signing is refused and the installed file keeps its old bytes. The good
path is `test_good_release_installs_and_backs_up_the_replaced_file`, which also shows the replaced file landing in
`.update_backup\<old version>\`.

Rollback: `py -m fbshare.main rollback --list`, then `py -m fbshare.main rollback --restore backups\<name> --dry-run`,
then without `--dry-run`. A rollback first snapshots the current state to `backups\<stamp>-pre-rollback`, so it can be
undone. Simulator proof: `test_copy6.py::TRollback::test_rollback_restores_and_snapshots_first` and
`test_list_backups_and_dry_run`.
