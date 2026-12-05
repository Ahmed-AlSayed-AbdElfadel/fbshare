# Backup-first launcher (fbshare_update_to_4.cmd)

The updater installs only `fbshare/*.py`, `tests/*.py`, `VERSION`, `README.md`, `config.example.json` and `.gitignore`.
It never ships a `.cmd`, so this file is placed in the folder by hand.

What it does, in order:
1. `backups\<stamp>-v<old VERSION>\` - a full copy of `fbshare\`, `tests\`, `VERSION`, `README.md`,
   `config.example.json`, `.gitignore`, and, when present, `config.json`, `calibration.json`, `fbshare.sqlite`.
   The `logs\` folder is left where it is: it is append-only history and is never overwritten by an update.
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
