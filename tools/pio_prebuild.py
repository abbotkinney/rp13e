Import("env")  # noqa: F821 — provided by PlatformIO's SCons environment

import subprocess
import sys

subprocess.run(
    [sys.executable, "tools/show_tables.py"],
    check=True,
)
