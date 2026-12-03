#!/usr/bin/env python3
"""Check for a local ae-cli binary without running it or reading credentials.

Exit 0 after a completed check. Use the JSON status to choose the workflow.
Exit 2 if the check itself fails.
"""

import json
import os
from pathlib import Path
import shutil
import sys


def main():
    binary = shutil.which("ae-cli")
    if binary is None:
        fallback = Path.home() / ".local" / "bin" / "ae-cli"
        if fallback.is_file() and os.access(fallback, os.X_OK):
            binary = str(fallback)
    available = binary is not None
    checks = [{
        "id": "ae-cli-present",
        "ok": available,
        "detail": binary or "No executable ae-cli on PATH or in ~/.local/bin.",
        "hint": "" if available else "See references/setup-guide.md.",
    }]
    if available:
        checks.append({"id": "ae-cli-executable", "ok": True, "detail": "Executable."})
    report = {
        "status": "ready" if available else "needs_setup",
        "missing_required": [],
        "checks": checks,
        "skipped_checks": [{
            "id": "ae-cli-version",
            "reason": "A noninteractive version check can hang or initiate an update.",
            "how_to_check": "Run ae-cli --version in an interactive terminal.",
        }],
        "manual_checks": ["Verify access to the target project and query cluster."],
        "degradation": (
            "Continue with project and permission checks." if available else
            "Draft SQL from confirmed metadata. If metadata is missing, request it."
        ),
    }
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        print(json.dumps({"status": "error", "detail": str(error)}))
        sys.exit(2)
