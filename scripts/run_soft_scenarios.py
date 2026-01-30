#!/usr/bin/env python3
"""Run 5 soft-skill test scenarios (Toxic Senior, Memory Loss, Student Manipulator, Molchun, Crisis Manager)."""

import os
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

SCENARIOS = [
    ("scenario_toxic_senior", "Toxic Senior"),
    ("scenario_memory_loss", "Memory Loss"),
    ("scenario_student_manipulator", "Student Manipulator"),
    ("scenario_molchun", "Molchun"),
    ("scenario_crisis_manager", "Crisis Manager"),
]


def _load_env_key(env_path: Path, key: str) -> None:
    if not env_path.exists():
        return
    with open(env_path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, _, v = line.partition("=")
            if k.strip() == key:
                value = v.strip().strip('"').strip("'")
                if value:
                    os.environ[key] = value
                break


def main() -> int:
    env_path = PROJECT_ROOT / ".env"
    _load_env_key(env_path, "MISTRAL_API_KEY")
    if not (os.environ.get("MISTRAL_API_KEY") or "").strip():
        _load_env_key(env_path, "OPENAI_API_KEY")
        if (os.environ.get("OPENAI_API_KEY") or "").strip():
            os.environ["MISTRAL_API_KEY"] = (os.environ.get("OPENAI_API_KEY") or "").strip()
    if not (os.environ.get("MISTRAL_API_KEY") or "").strip():
        print("MISTRAL_API_KEY (or OPENAI_API_KEY) is empty. Set it in .env (see .env.example).", file=sys.stderr)
        return 1

    output_dir = PROJECT_ROOT / "output"
    output_dir.mkdir(exist_ok=True)
    env = os.environ.copy()
    env["PYTHONPATH"] = str(PROJECT_ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")

    for base_name, label in SCENARIOS:
        scenario = PROJECT_ROOT / f"scenarios/{base_name}.json"
        log_path = output_dir / f"interview_log_{base_name}.json"
        thoughts_path = output_dir / f"interview_agents_thoughts_{base_name}.json"
        print(f"Running: {label} ({base_name})...")
        rc = subprocess.run(
            [
                sys.executable,
                "-m",
                "interview_coach",
                "--scenario",
                str(scenario),
                "--log-path",
                str(log_path),
                "--agents-thoughts-path",
                str(thoughts_path),
            ],
            cwd=PROJECT_ROOT,
            env=env,
        )
        if rc.returncode != 0:
            return rc.returncode

    print("Done. Logs: output/interview_log_scenario_*.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
