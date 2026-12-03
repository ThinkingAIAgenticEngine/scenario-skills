#!/usr/bin/env python3
"""Step 0 prerequisites check: ae-cli login + project accessible + event table resolvable.

Usage: python check_prerequisites.py --project-id <pid>
Exit code: 0 = PASS, 1 = FATAL
Output: JSON to stdout
"""
import argparse
import json
import shutil
import sys

import run_governance as governance


def finish(checks):
    fatal = any(check["status"] == "FATAL" for check in checks)
    result = {"status": "FATAL" if fatal else "SUCCESS", "checks": checks}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if fatal else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--project-id', required=True, type=int)
    ap.add_argument('--host', help='target AE host, defaults to the ae-cli active host')
    ap.add_argument('--event-table', help='exact sql_reference of an authorized event table')
    args = ap.parse_args()

    if not shutil.which('ae-cli'):
        return finish([{"check": "ae_cli_exists", "status": "FATAL",
                        "message": "ae-cli not on PATH. Install and configure ae-cli for the project host."}])

    checks = [{"check": "ae_cli_exists", "status": "PASS", "message": "ae-cli found"}]
    governance.HOST = args.host
    try:
        result = governance.cli(['project', 'info', 'get', '--project-id', str(args.project_id)])
        if result.get('ok') is not True:
            raise RuntimeError(f"Cannot access project {args.project_id}. Verify the project and ae-cli session.")
    except RuntimeError as exc:
        checks.append({"check": "project_access", "status": "FATAL", "message": str(exc)})
        return finish(checks)

    checks.append({"check": "project_access", "status": "PASS", "message": f"project {args.project_id} accessible"})
    try:
        event_table = governance.get_event_table(args.project_id, selected_ref=args.event_table)
    except RuntimeError as exc:
        checks.append({"check": "event_table", "status": "FATAL", "message": str(exc)})
    else:
        checks.append({"check": "event_table", "status": "PASS", "message": f"event table: {event_table}"})
    return finish(checks)


if __name__ == '__main__':
    sys.exit(main())
