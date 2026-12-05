# remove-startup: the exact before/after checks

Nothing in 4.0.0 installs a startup entry. The command exists only to delete what 3.4.2 left behind.

Files it removes, if present, from `%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup`:
- `fbshare_bridge.cmd`
- `fbshare_run.cmd`

Before (expected on a laptop coming from 3.4.2):
```
py -m fbshare.main audit
FAIL no_startup_entry     C:\Users\<you>\AppData\Roaming\Microsoft\Windows\Start Menu\Programs\Startup\fbshare_run.cmd
```
Then:
```
py -m fbshare.main remove-startup
removed: ...\Startup\fbshare_bridge.cmd, ...\Startup\fbshare_run.cmd
```
After:
```
py -m fbshare.main audit
OK   no_startup_entry     no startup entry
OK   no_autostart_flag    autostart_live.flag absent
```
On a machine that never had 3.4.2, `remove-startup` prints `removed: nothing found` and both audit lines are OK already.
The audit also fails if `autostart_live.flag` exists in the program folder; nothing in 4.0.0 creates that file.
