"""Generate the per-user launchd configuration on the host running Serve."""
from pathlib import Path
import plistlib
import sys

home = Path.home()
base = home / "blog-quick"
owner, host = sys.argv[1:]
label = "uk.rickymoorhouse.blog-quick"
with (home / "Library/LaunchAgents" / (label + ".plist")).open("xb") as output:
    plistlib.dump(dict(Label=label, ProgramArguments=[str(base / "gateway")],
                       EnvironmentVariables=dict(QUICK_HOME=str(base), QUICK_OWNER=owner,
                                                 QUICK_HOST=host, PATH="/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin"),
                       KeepAlive=True, RunAtLoad=True, ThrottleInterval=15,
                       StandardErrorPath=str(home / "Library/Logs" / (label + ".log"))), output)
