#!/usr/bin/env python3

from __future__ import annotations

import argparse
import contextlib
from datetime import datetime
import importlib
import io
import json
import os
from pathlib import Path
import random
import time
import traceback


ROOT = Path(__file__).resolve().parent
DEFAULT_INSTRUCTION_PATH = ROOT / "experiment_result" / "chip" / "instr_dir" / "myfile_sent1.txt"
DEFAULT_OUTPUT_ROOT = ROOT / "experiment_result" / "chip"
RUNTIME_MODULES = ["openai", "gurobipy", "matplotlib"]

MODE_CONFIGS = {
    "without-check": {
        "syntactic_correct_loop": False,
        "semantic_correct_loop": False,
    },
    "with-syntactic": {
        "syntactic_correct_loop": True,
        "semantic_correct_loop": False,
    },
    "with-syntactic-semantic": {
        "syntactic_correct_loop": True,
        "semantic_correct_loop": True,
    },
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run a chip-only AutoTAMP diagnostic pass with structured logs."
    )
    parser.add_argument(
        "--mode",
        choices=["all", *MODE_CONFIGS.keys()],
        default="all",
        help="Which checker configuration to run.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Only run the first N non-empty instructions.",
    )
    parser.add_argument(
        "--model-name",
        default="gpt-5.4",
        help="Model name forwarded to the legacy AutoTAMP code.",
    )
    parser.add_argument(
        "--environment",
        default="env2",
        choices=["env1", "env2", "env3"],
        help="Chip environment variant.",
    )
    parser.add_argument(
        "--instruction-path",
        default=str(DEFAULT_INSTRUCTION_PATH),
        help="Path to the chip instruction file.",
    )
    parser.add_argument(
        "--output-root",
        default=str(DEFAULT_OUTPUT_ROOT),
        help="Root directory where diagnostic runs will be written.",
    )
    parser.add_argument(
        "--sleep-between-instructions",
        type=float,
        default=0.0,
        help="Sleep seconds inserted between instructions.",
    )
    parser.add_argument(
        "--sleep-between-modes",
        type=float,
        default=0.0,
        help="Sleep seconds inserted between modes.",
    )
    return parser.parse_args()


def ensure_runtime_ready() -> None:
    missing = []
    for module_name in RUNTIME_MODULES:
        try:
            importlib.import_module(module_name)
        except Exception as exc:
            missing.append((module_name, str(exc)))

    if missing:
        detail = "; ".join(f"{name}: {error}" for name, error in missing)
        raise SystemExit(
            "Missing runtime dependencies for AutoTAMP diagnostic run: " + detail
        )

    from openai_func import openai_api_base_url, openai_api_key_name

    if not openai_api_key_name:
        raise SystemExit("No API key configured in local_api_config.py or environment.")

    if not openai_api_base_url:
        raise SystemExit("No API base URL configured in local_api_config.py or environment.")


def load_instructions(instruction_path: Path, limit: int | None) -> list[str]:
    raw_items = instruction_path.read_text(encoding="utf-8").split("\n\n")
    instructions = [item.strip() for item in raw_items if len(item.strip()) > 5]
    if limit is not None:
        instructions = instructions[:limit]
    return instructions


def chip_positions(instruction_index: int, mode_offset: int) -> tuple[int, list[float], list[float]]:
    seed = 20260422 + instruction_index * 97 + mode_offset * 1009
    rng = random.Random(seed)
    start_position = [
        4.5 + rng.uniform(-0.1, 0.1),
        2.0 + rng.uniform(-0.1, 0.1),
    ]
    end_position = [
        1.15 + rng.uniform(-0.1, 0.1),
        1.15 + rng.uniform(-0.1, 0.1),
    ]
    return seed, start_position, end_position


def write_jsonl(path: Path, record: dict) -> None:
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def classify_outcome(record: dict, saving_path: Path) -> tuple[str, int]:
    if record.get("status") == "error":
        exception_type = record.get("exception_type", "")
        if exception_type == "RateLimitError":
            return "rate_limit", 0
        if exception_type == "ServiceUnavailableError":
            return "service_unavailable", 0
        return "api_error", 0

    if record.get("mark_syntactic") != 1:
        return "syntax_invalid", 0

    trajectory_path = saving_path / f"myfile{record['instruction_index']}.txt"
    if not trajectory_path.exists():
        return "missing_output", 0

    lines = [line for line in trajectory_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if len(lines) > 3:
        return "planner_solved", len(lines)
    return "planner_infeasible", len(lines)


def run_mode(
    mode_name: str,
    instructions: list[str],
    model_name: str,
    environment: str,
    output_root: Path,
    sleep_between_instructions: float,
) -> Path:
    from env_and_optimize_single_agent import NL2action

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    mode_dir = output_root / f"diagnostic_{timestamp}_{mode_name}"
    saving_path = mode_dir / "sent0"
    stdout_dir = mode_dir / "stdout_logs"
    saving_path.mkdir(parents=True, exist_ok=True)
    stdout_dir.mkdir(parents=True, exist_ok=True)

    summary_path = mode_dir / "summary.jsonl"
    config = MODE_CONFIGS[mode_name]
    mode_offset = list(MODE_CONFIGS).index(mode_name)

    for instruction_index, instruction in enumerate(instructions):
        seed, start_position, end_position = chip_positions(instruction_index, mode_offset)
        stdout_buffer = io.StringIO()
        stdout_path = stdout_dir / f"instruction_{instruction_index:03d}.log"

        record = {
            "mode": mode_name,
            "instruction_index": instruction_index,
            "instruction": instruction,
            "model_name": model_name,
            "environment": environment,
            "seed": seed,
            "start_position": start_position,
            "end_position": end_position,
        }

        try:
            with contextlib.redirect_stdout(stdout_buffer):
                output_stl, tl_list, mark_syntactic, time_total, time_syntactic, time_semantic = NL2action(
                    instruction_index,
                    str(saving_path),
                    instruction,
                    start_position=start_position,
                    end_position=end_position,
                    syntactic_correct_loop=config["syntactic_correct_loop"],
                    semantic_correct_loop=config["semantic_correct_loop"],
                    model_name=model_name,
                    environment=environment,
                    domain="chip",
                )

            record.update(
                {
                    "status": "ok",
                    "mark_syntactic": mark_syntactic,
                    "final_stl": output_stl,
                    "lifted_tl": tl_list,
                    "time_total": time_total,
                    "time_syntactic": time_syntactic,
                    "time_semantic": time_semantic,
                }
            )
        except Exception as exc:
            record.update(
                {
                    "status": "error",
                    "exception_type": type(exc).__name__,
                    "exception_message": str(exc),
                    "traceback": traceback.format_exc(),
                }
            )

        stdout_text = stdout_buffer.getvalue()
        stdout_path.write_text(stdout_text, encoding="utf-8")
        record["stdout_log"] = str(stdout_path)
        outcome_category, trajectory_points = classify_outcome(record, saving_path)
        record["outcome_category"] = outcome_category
        record["trajectory_points"] = trajectory_points
        write_jsonl(summary_path, record)
        print(f"[{mode_name}] instruction {instruction_index}: {record['status']} / {outcome_category}")

        if sleep_between_instructions > 0 and instruction_index != len(instructions) - 1:
            time.sleep(sleep_between_instructions)

    return mode_dir


def main() -> int:
    args = parse_args()
    ensure_runtime_ready()

    instruction_path = Path(args.instruction_path).resolve()
    output_root = Path(args.output_root).resolve()
    instructions = load_instructions(instruction_path, args.limit)
    if not instructions:
        raise SystemExit(f"No usable instructions found in {instruction_path}")

    if args.mode == "all":
        modes = list(MODE_CONFIGS)
    else:
        modes = [args.mode]

    created_dirs = []
    for mode_name in modes:
        created_dirs.append(
            run_mode(
                mode_name=mode_name,
                instructions=instructions,
                model_name=args.model_name,
                environment=args.environment,
                output_root=output_root,
                sleep_between_instructions=args.sleep_between_instructions,
            )
        )
        if args.sleep_between_modes > 0 and mode_name != modes[-1]:
            time.sleep(args.sleep_between_modes)

    print("Diagnostic run directories:")
    for path in created_dirs:
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
