#!/usr/bin/env python3
"""前置检查：确认 ID 割裂排查的运行环境。"""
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
            "message": "ae-cli is required for AE table discovery and SQL execution",
        },
    ]
    status = "FATAL" if any(item["status"] == "FATAL" for item in checks) else "SUCCESS"
    print(json.dumps({"status": status, "checks": checks}, ensure_ascii=False, indent=2))
    return 1 if status == "FATAL" else 0


if __name__ == "__main__":
    sys.exit(main())
