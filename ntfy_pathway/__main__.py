"""Run the CLI as a module: python -m ntfy_pathway."""
import sys

from ntfy_pathway.cli import main

for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8", errors="replace")

raise SystemExit(main())
