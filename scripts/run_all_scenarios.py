#!/usr/bin/env python3
"""Run all 5 test scenarios; load MISTRAL_API_KEY from .env (handles non-ASCII). Logs to output/."""

import os
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _load_env_key(env_path: Path, key: str) -> None:
    if not env_path.exists():
        return
    with open(env_path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" not in line:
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
        for fallback in ("OPENAI_API_KEY",):
            _load_env_key(env_path, fallback)
            val = (os.environ.get(fallback) or "").strip()
            if val:
                os.environ["MISTRAL_API_KEY"] = val
                break
    if not (os.environ.get("MISTRAL_API_KEY") or "").strip():
        print("MISTRAL_API_KEY (or OPENAI_API_KEY) is empty in .env and env. Set it in .env (see .env.example).", file=sys.stderr)
        return 1

    output_dir = PROJECT_ROOT / "output"
    output_dir.mkdir(exist_ok=True)
    env = os.environ.copy()
    env["PYTHONPATH"] = str(PROJECT_ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")

    for n in range(1, 6):
        scenario = PROJECT_ROOT / f"scenarios/scenario_{n}.json"
        log_path = output_dir / f"interview_log_{n}.json"
        thoughts_path = output_dir / f"interview_agents_thoughts_{n}.json"
        print(f"Running scenario {n}...")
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

    print("Done. Logs: output/interview_log_1.json ... output/interview_log_5.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
