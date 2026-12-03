#!/usr/bin/env python3
"""Fetch complete user-level rows from AE through ae-cli and run PSM."""

import argparse
import gzip
import hashlib
import json
import math
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

import psm


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", required=True, help="Verified AE host")
    parser.add_argument("--project-id", type=int, required=True)
    parser.add_argument("--query-file", type=Path, required=True, help="Reviewed read-only AE SQL, not a data file")
    parser.add_argument("--id-col", default="user_id")
    parser.add_argument("--treatment-col", default="treatment")
    parser.add_argument("--covariates", required=True)
    parser.add_argument("--outcome-col")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--ratio", type=int, default=1)
    parser.add_argument("--caliper", type=float, default=0.2)
    parser.add_argument("--sensitivity-caliper", action="append", type=float, default=[])
    parser.add_argument("--with-replacement", action="store_true")
    parser.add_argument("--max-iterations", type=int, default=250)
    parser.add_argument("--l2", type=float, default=0.01)
    parser.add_argument("--zone-offset", type=int)
    parser.add_argument("--wait-timeout-seconds", type=int, default=600)
    return parser.parse_args()


def export_ae(args, sql, path):
    request_id = "cli_" + uuid4().hex
    command = [
        "ae-cli", "analysis", "adhoc", "export",
        "--host", args.host, "--project-id", str(args.project_id),
        "--model-type", "sql", "--definition", json.dumps({"sql": sql}),
        "--artifact-format", "jsonl", "--output", str(path),
        "--request-id", request_id, "--format", "json",
        "--wait-timeout-seconds", str(args.wait_timeout_seconds),
    ]
    if args.zone_offset is not None:
        command += ["--zone-offset", str(args.zone_offset)]
    # Leave stderr attached so submission IDs and host compatibility notices survive interrupts.
    process = subprocess.run(command, check=False, stdout=subprocess.PIPE, text=True)
    try:
        envelope = json.loads(process.stdout)
    except json.JSONDecodeError:
        raise ValueError(f"AE CLI did not return a JSON envelope. Request ID: {request_id}") from None
    if not isinstance(envelope, dict):
        raise ValueError(f"Invalid AE CLI envelope. Request ID: {request_id}")
    if process.returncode or envelope.get("ok") is not True:
        print(process.stdout, file=sys.stderr, end="")
        raise ValueError(f"AE export failed. Request ID: {request_id}")
    if envelope.get("_notice"):
        print(json.dumps(envelope["_notice"], ensure_ascii=False), file=sys.stderr)
    data = envelope.get("data")
    meta = envelope.get("meta") or {}
    if not isinstance(data, dict) or not isinstance(meta, dict):
        raise ValueError(f"Invalid AE run descriptor. Request ID: {request_id}")
    artifact = data.get("artifact") or {}
    if not isinstance(artifact, dict):
        raise ValueError(f"Invalid AE artifact descriptor. Request ID: {request_id}")
    if meta.get("partial") or data.get("partial") or data.get("has_more"):
        raise ValueError(f"AE export returned partial results. Request ID: {request_id}")
    run_status = data.get("status") or data.get("run_status")
    artifact_status = data.get("artifact_status") or artifact.get("status")
    if str(run_status).strip().upper() != "SUCCEEDED" or str(artifact_status).strip().upper() != "COMPLETED":
        raise ValueError(f"AE export did not reach terminal success. Request ID: {request_id}")
    if not data.get("run_id") or not data.get("artifact_id"):
        raise ValueError(f"AE export is missing lifecycle IDs. Request ID: {request_id}")
    logical_format = data.get("format") or artifact.get("format")
    if logical_format and str(logical_format).lower() != "jsonl":
        raise ValueError(f"Unexpected AE artifact format {logical_format!r}. Request ID: {request_id}")
    if not path.is_file() or path.stat().st_size <= 0 or data.get("bytes") != path.stat().st_size:
        raise ValueError(f"AE artifact missing or byte count differs. Request ID: {request_id}")
    return {"system": "AE", "host": args.host, "project_id": args.project_id,
            "request_id": request_id, "run_id": data["run_id"], "artifact_id": data["artifact_id"],
            "zone_offset": args.zone_offset, "query_sha256": hashlib.sha256(sql.encode()).hexdigest(),
            "artifact_bytes": data["bytes"]}


def artifact_rows(path):
    with path.open("rb") as stream:
        compressed = stream.read(2) == b"\x1f\x8b"
    open_rows = gzip.open if compressed else open
    expected_total = None
    seen = 0
    with open_rows(path, "rt", encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                raise ValueError(f"Invalid JSONL at AE artifact line {line_number}") from None
            if not isinstance(row, dict):
                raise ValueError(f"Invalid AE artifact record at line {line_number}")
            # A flat SQL row may contain a user-selected column named "type".
            if "psm_total_rows" not in row:
                record_type = row.get("type")
                if record_type in ("meta", "metadata", "schema"):
                    if seen:
                        raise ValueError(f"Unexpected AE artifact header at line {line_number}")
                    if row.get("partial") or row.get("has_more"):
                        raise ValueError(f"AE artifact declares partial results at line {line_number}")
                    continue
                if record_type in ("error", "empty"):
                    raise ValueError(f"AE artifact contains an {record_type} record at line {line_number}")
                if record_type == "row":
                    row = row.get("data")
                    if not isinstance(row, dict):
                        raise ValueError(f"Invalid AE data row at line {line_number}")
            total = row.get("psm_total_rows")
            if isinstance(total, str) and re.fullmatch(r"[1-9][0-9]{0,18}", total):
                total = int(total)
            if type(total) is not int or total < 1:
                raise ValueError("AE SQL must return integer COUNT(*) OVER () AS psm_total_rows")
            if expected_total is None:
                expected_total = total
            if total != expected_total:
                raise ValueError("Inconsistent AE cohort totals in the result")
            seen += 1
            yield row
    if seen == 0:
        raise ValueError("AE returned an empty eligible cohort")
    if seen != expected_total:
        raise ValueError(f"AE result is incomplete: received {seen} of {expected_total} cohort rows")


def main():
    args = parse_args()
    host = urlsplit(args.host)
    if (args.project_id <= 0 or host.scheme not in ("https", "http") or not host.hostname
            or host.username or host.password or host.query or host.fragment):
        raise ValueError("Supply a positive project ID and a verified AE host without credentials")
    if not 1 <= args.wait_timeout_seconds <= 21600:
        raise ValueError("--wait-timeout-seconds must be between 1 and 21600")
    if args.zone_offset is not None and args.zone_offset not in (*range(-12, 15), 99):
        raise ValueError("Invalid AE zone offset")
    if args.output_dir.exists():
        raise ValueError("Choose a new output directory")
    sql = args.query_file.read_text(encoding="utf-8").strip()
    if not re.match(r"(?i)^(SELECT|WITH)\b", sql):
        raise ValueError("Provide a reviewed AE SELECT or WITH query")
    covariates = psm.validate_settings(args)
    if "psm_total_rows" in [args.id_col, args.treatment_col, args.outcome_col, *covariates]:
        raise ValueError("The AE cohort total is reserved for completeness verification")
    for caliper in args.sensitivity_caliper:
        if not math.isfinite(caliper) or caliper <= 0:
            raise ValueError("Sensitivity calipers must be finite and positive")
    if len({args.caliper, *args.sensitivity_caliper}) != 1 + len(args.sensitivity_caliper):
        raise ValueError("Choose distinct calipers")

    started = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="ae-psm-") as scratch:
        path = Path(scratch) / "cohort.jsonl"
        source = export_ae(args, sql, path)
        fetched = time.perf_counter()
        prepared = psm.prepare(artifact_rows(path), args, covariates)
    fitted = time.perf_counter()

    primary = psm.evaluate(prepared, args, args.caliper)
    report = primary[0]
    report["source"] = source
    primary_done = time.perf_counter()
    report["timing_seconds"] = {"ae_export": fetched - started, "load_and_fit": fitted - fetched,
                                "matching_and_diagnostics": primary_done - fitted}
    for caliper in args.sensitivity_caliper:
        try:
            alternative = psm.evaluate(prepared, args, caliper)[0]
        except psm.NoMatches as exc:
            alternative = {"matching": {"caliper_multiplier": caliper}, "quality": {"status": "FAIL"},
                           "effect_status": "WITHHELD_MATCH_QUALITY", "message": str(exc)}
        else:
            # Alternatives share the primary extraction and fit. Keep only summary diagnostics.
            alternative = {key: alternative[key] for key in ("matching", "quality", "effect_status", "effect")
                           if key in alternative}
        report.setdefault("sensitivity", []).append(alternative)
    if args.sensitivity_caliper:
        report["timing_seconds"]["sensitivity_matching"] = time.perf_counter() - primary_done
    args.output_dir.mkdir(parents=True)
    psm.write_results(prepared.rows, primary, args.output_dir)
    print(json.dumps(psm.finite_json(report), ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, ArithmeticError, OSError, EOFError) as exc:
        raise SystemExit(str(exc)) from None
