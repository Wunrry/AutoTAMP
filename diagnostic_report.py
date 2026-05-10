#!/usr/bin/env python3

from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Summarize AutoTAMP diagnostic run directories."
    )
    parser.add_argument(
        "run_dirs",
        nargs="+",
        help="One or more diagnostic run directories produced by run_chip_diagnostic.py",
    )
    return parser.parse_args()


def load_records(run_dir: Path) -> list[dict]:
    summary_path = run_dir / "summary.jsonl"
    return [
        json.loads(line)
        for line in summary_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def infer_planner_status(run_dir: Path, record: dict) -> str:
    if record.get("status") != "ok":
        return "not_run"
    if record.get("mark_syntactic") != 1:
        return "not_attempted"

    myfile = run_dir / "sent0" / f"myfile{record['instruction_index']}.txt"
    if not myfile.exists():
        return "missing_output"

    lines = [line for line in myfile.read_text(encoding="utf-8").splitlines() if line.strip()]
    if len(lines) > 3:
        return "solved"
    return "unsolved"


def summarize_run(run_dir: Path) -> dict:
    records = load_records(run_dir)
    total = len(records)
    status_ok = [r for r in records if r.get("status") == "ok"]
    status_error = [r for r in records if r.get("status") == "error"]
    syntactic_valid = [r for r in status_ok if r.get("mark_syntactic") == 1]

    planner_counter = Counter(infer_planner_status(run_dir, r) for r in records)
    outcome_counter = Counter(r.get("outcome_category", "<missing>") for r in records)
    error_types = Counter(r.get("exception_type", "<unknown>") for r in status_error)

    avg_total = sum(r.get("time_total", 0.0) for r in status_ok) / len(status_ok) if status_ok else 0.0
    avg_syn = sum(r.get("time_syntactic", 0.0) for r in status_ok) / len(status_ok) if status_ok else 0.0
    avg_sem = sum(r.get("time_semantic", 0.0) for r in status_ok) / len(status_ok) if status_ok else 0.0

    return {
        "run_dir": str(run_dir),
        "mode": records[0].get("mode") if records else "<empty>",
        "total": total,
        "status_ok": len(status_ok),
        "status_error": len(status_error),
        "syntactic_valid": len(syntactic_valid),
        "planner_solved": planner_counter.get("solved", 0),
        "planner_unsolved": planner_counter.get("unsolved", 0),
        "planner_not_attempted": planner_counter.get("not_attempted", 0),
        "outcome_categories": dict(outcome_counter),
        "error_types": dict(error_types),
        "avg_time_total": avg_total,
        "avg_time_syntactic": avg_syn,
        "avg_time_semantic": avg_sem,
    }


def format_summary(summary: dict) -> str:
    lines = []
    lines.append(f"Mode: {summary['mode']}")
    lines.append(f"Run dir: {summary['run_dir']}")
    lines.append(f"Total instructions: {summary['total']}")
    lines.append(f"Completed calls: {summary['status_ok']}")
    lines.append(f"Failed calls: {summary['status_error']}")
    lines.append(f"Syntactically valid STL: {summary['syntactic_valid']}")
    lines.append(f"Planner solved: {summary['planner_solved']}")
    lines.append(f"Planner unsolved: {summary['planner_unsolved']}")
    lines.append(f"Planner not attempted: {summary['planner_not_attempted']}")
    lines.append(f"Outcome categories: {summary['outcome_categories']}")
    lines.append(f"Average total time: {summary['avg_time_total']:.3f}s")
    lines.append(f"Average syntactic time: {summary['avg_time_syntactic']:.3f}s")
    lines.append(f"Average semantic time: {summary['avg_time_semantic']:.3f}s")
    lines.append(f"Error types: {summary['error_types']}")
    return "\n".join(lines)


def main() -> int:
    args = parse_args()
    for raw_dir in args.run_dirs:
        run_dir = Path(raw_dir).resolve()
        summary = summarize_run(run_dir)
        print(format_summary(summary))
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
