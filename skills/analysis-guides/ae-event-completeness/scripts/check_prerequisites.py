#!/usr/bin/env python3
"""前置检查：确认运行环境和必要工具。"""
import json
import shutil
import sys


def main():
    checks = [
        {
            "check": "python_version",
            "status": "SUCCESS" if sys.version_info >= (3, 9) else "FATAL",
            "message": f"Python {sys.version.split()[0]}",
        },
        {
            "check": "ae_cli_available",
            "status": "SUCCESS" if shutil.which("ae-cli") else "FATAL",
            "message": "ae-cli is required for AE metadata and query access",
        },
    ]
    result = {
        "status": "FATAL" if any(c["status"] == "FATAL" for c in checks) else "SUCCESS",
        "checks": checks,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if result["status"] == "FATAL" else 0


if __name__ == "__main__":
    sys.exit(main())
