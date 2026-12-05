"""Rollback for the backup-first update (Rio's item 7). Copies a backup folder back over the program folder,
and takes a snapshot of the current state first, so a rollback is itself undoable.
Nothing here verifies signatures: a rollback restores files this machine already ran."""
import os
import shutil
import time

KEEP = ("fbshare", "tests", "VERSION", "README.md", "CHANGELOG.md", "config.example.json", ".gitignore", "docs")
DATA = ("config.json", "settings.json", "calibration.json", "groups.csv", "fbshare.sqlite", "logs", "anchors")


def list_backups(root):
    base = os.path.join(root, "backups")
    if not os.path.isdir(base):
        return []
    out = []
    for name in sorted(os.listdir(base)):
        p = os.path.join(base, name)
        if not os.path.isdir(p):
            continue
        out.append({"name": name, "path": p, "version": name.rsplit("-v", 1)[-1] if "-v" in name else "",
                    "created": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(os.path.getmtime(p))),
                    "files": sum(len(f) for _r, _d, f in os.walk(p))})
    return out


def snapshot(root, label="pre-rollback"):
    """A copy of what is there now, so the rollback can be undone."""
    stamp = time.strftime("%Y%m%d-%H%M%S")
    dest = os.path.join(root, "backups", "%s-%s" % (stamp, label))
    os.makedirs(dest, exist_ok=True)
    for name in KEEP + DATA:
        src = os.path.join(root, name)
        if not os.path.exists(src):
            continue
        dst = os.path.join(dest, name)
        if os.path.isdir(src):
            shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__"), dirs_exist_ok=True)
        else:
            shutil.copy2(src, dst)
    return dest


def restore(root, backup_dir, dry_run=False):
    """Copy every file of the backup back into the program folder. Returns what was and was not restored."""
    if not os.path.isdir(backup_dir):
        raise FileNotFoundError(backup_dir)
    pre = None if dry_run else snapshot(root)
    done, skipped = [], []
    for dirpath, _dirs, files in os.walk(backup_dir):
        rel_dir = os.path.relpath(dirpath, backup_dir)
        for f in files:
            rel = f if rel_dir == "." else os.path.join(rel_dir, f)
            src = os.path.join(dirpath, f)
            dst = os.path.join(root, rel)
            if os.path.abspath(dst).startswith(os.path.abspath(os.path.join(root, "backups"))):
                skipped.append(rel)
                continue
            if not dry_run:
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst)
            done.append(rel)
    return {"backup": backup_dir, "pre_rollback_snapshot": pre, "restored": done, "skipped": skipped, "dry_run": bool(dry_run)}
