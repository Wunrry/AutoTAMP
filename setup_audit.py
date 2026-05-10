#!/usr/bin/env python3

from __future__ import annotations

import importlib
import os
from pathlib import Path
import shutil
import sys


ROOT = Path(__file__).resolve().parent


def status(level: str, label: str, detail: str = "") -> None:
    line = f"[{level}] {label}"
    if detail:
        line += f": {detail}"
    print(line)


def import_check(module_name: str) -> None:
    try:
        module = importlib.import_module(module_name)
    except Exception as exc:
        status("MISSING", f"Python module `{module_name}`", str(exc))
        return

    version = getattr(module, "__version__", None)
    if version:
        status("OK", f"Python module `{module_name}`", f"version {version}")
    else:
        status("OK", f"Python module `{module_name}`")


def optional_import_check(module_name: str, purpose: str) -> None:
    try:
        module = importlib.import_module(module_name)
    except Exception as exc:
        status("WARN", f"Optional Python module `{module_name}`", f"{purpose}; current status: {exc}")
        return

    version = getattr(module, "__version__", None)
    if version:
        status("OK", f"Optional Python module `{module_name}`", f"version {version}")
    else:
        status("OK", f"Optional Python module `{module_name}`")


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        status("MISSING", f"File `{path.name}`")
        return ""


def file_check(path: Path) -> None:
    if path.exists():
        status("OK", f"File `{path.name}`")
    else:
        status("MISSING", f"File `{path.name}`")


def env_check(name: str) -> None:
    value = os.environ.get(name)
    if value:
        status("OK", f"Environment variable `{name}`", "set")
    else:
        status("WARN", f"Environment variable `{name}`", "not set")


def main() -> int:
    print("AutoTAMP setup audit")
    print(f"Workspace: {ROOT}")
    print(f"Python: {sys.executable}")
    print(f"Version: {sys.version.split()[0]}")
    print()

    for file_name in [
        "README.md",
        "autotamp_single_agent.py",
        "env_and_optimize_single_agent.py",
        "openai_func.py",
        "local_api_config.py",
        "llm_task_plan.py",
        "run_chip_diagnostic.py",
        "PWLPlan.py",
        "vis.py",
    ]:
        file_check(ROOT / file_name)

    print()

    for module_name in ["numpy", "matplotlib", "openai", "gurobipy"]:
        import_check(module_name)

    optional_import_check("pypoman", "needed only for visualization via `vis.py`")

    print()

    if shutil.which("gurobi_cl"):
        status("OK", "Executable `gurobi_cl`", shutil.which("gurobi_cl") or "")
    else:
        status("WARN", "Executable `gurobi_cl`", "not found in PATH")

    env_check("OPENAI_API_KEY")
    env_check("GRB_LICENSE_FILE")

    print()

    openai_func_text = read_text(ROOT / "openai_func.py")
    local_api_config_text = read_text(ROOT / "local_api_config.py")
    if openai_func_text:
        if "local_api_config" in openai_func_text:
            status("OK", "OpenAI key configuration", "local config fallback is enabled")
        else:
            status("WARN", "OpenAI key configuration", "local config fallback not detected")

        if "ChatCompletion.create" in openai_func_text:
            status("WARN", "OpenAI SDK usage", "legacy ChatCompletion API detected")
        else:
            status("OK", "OpenAI SDK usage", "legacy ChatCompletion API not detected")

    if local_api_config_text:
        if "API_BASE_URL" in local_api_config_text:
            status("OK", "Local API base URL", "configured in `local_api_config.py`")
        else:
            status("WARN", "Local API base URL", "not found in `local_api_config.py`")

        if "API_KEY" in local_api_config_text:
            status("OK", "Local API key", "configured in `local_api_config.py`")
        else:
            status("WARN", "Local API key", "not found in `local_api_config.py`")

        if "gpt-5.4" in read_text(ROOT / "autotamp_single_agent.py") or "gpt-5.4" in read_text(ROOT / "llm_task_plan.py"):
            status("OK", "Default chat model", "configured for `gpt-5.4`")
        else:
            status("WARN", "Default chat model", "`gpt-5.4` not detected in driver defaults")

    autotamp_driver_text = read_text(ROOT / "autotamp_single_agent.py")
    if autotamp_driver_text and "path-to-the-code-directory/experiment_result" in autotamp_driver_text:
        status("WARN", "`autotamp_single_agent.py` config", "placeholder result directory still present")
    elif autotamp_driver_text:
        status("OK", "`autotamp_single_agent.py` config", "result directory placeholder not found")

    llm_task_plan_text = read_text(ROOT / "llm_task_plan.py")
    if llm_task_plan_text and "path-to-submission_code/experiment_result" in llm_task_plan_text:
        status("WARN", "`llm_task_plan.py` config", "placeholder result directory still present")
    elif llm_task_plan_text:
        status("OK", "`llm_task_plan.py` config", "result directory placeholder not found")

    print()

    instruction_file = ROOT / "experiment_result" / "chip" / "instr_dir" / "myfile_sent1.txt"
    if instruction_file.exists():
        status("OK", "Sample instruction file", str(instruction_file.relative_to(ROOT)))
    else:
        status("WARN", "Sample instruction file", "missing `experiment_result/chip/instr_dir/myfile_sent1.txt`")

    example_dir = ROOT / "Example_results"
    if example_dir.exists():
        status("OK", "Example results directory", str(example_dir.relative_to(ROOT)))
    else:
        status("WARN", "Example results directory", "missing `Example_results`")

    print()
    print("Audit finished. Resolve WARN/MISSING items before running AutoTAMP experiments.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
