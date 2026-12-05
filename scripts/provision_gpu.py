#!/usr/bin/env python3
"""Headless Google Colab GPU provisioner with VRAM guard and peak-hour retry loop.

Requires google-colab-cli (`uv tool install google-colab-cli`).
Supports macOS, Linux, and Windows WSL2 (auto-detects ADC auth & isolated CLOUDSDK_CONFIG).

Examples:
    python3 scripts/provision_gpu.py                       # Strict G4 (96 GB Blackwell)
    python3 scripts/provision_gpu.py --fallback            # G4 -> H100 -> A100 (--high-mem)
    python3 scripts/provision_gpu.py --fallback --wait     # Keep retrying every 5-15 min if busy
"""
import argparse
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time

COLAB_GCLOUD_DIR = os.path.expanduser("~/.config/gcloud-colab")


def find_colab_bin() -> str:
    for cand in (shutil.which("colab"), os.path.expanduser("~/.local/bin/colab")):
        if cand and os.path.exists(cand):
            return cand
    raise FileNotFoundError("google-colab-cli ('colab') not found. Install with: uv tool install google-colab-cli")


def cloudsdk_env() -> dict[str, str]:
    env = os.environ.copy()
    if os.path.exists(os.path.join(COLAB_GCLOUD_DIR, "application_default_credentials.json")):
        env["CLOUDSDK_CONFIG"] = COLAB_GCLOUD_DIR
    return env


def detect_auth_args() -> list[str]:
    isolated = os.path.join(COLAB_GCLOUD_DIR, "application_default_credentials.json")
    default = os.path.expanduser("~/.config/gcloud/application_default_credentials.json")
    return ["--auth=adc"] if (os.path.exists(isolated) or os.path.exists(default)) else []


def run_colab(base: list[str], args: list[str], timeout: int = 30) -> subprocess.CompletedProcess:
    return subprocess.run(
        base + args,
        text=True,
        capture_output=True,
        env=cloudsdk_env(),
        timeout=timeout,
    )


def stop_session(base: list[str], session: str) -> None:
    try:
        run_colab(base, ["stop", "-s", session], timeout=25)
    except Exception:
        pass


def check_vram(base: list[str], session: str) -> tuple[str, float]:
    code = (
        "import torch\n"
        "if torch.cuda.is_available():\n"
        "    name = torch.cuda.get_device_name(0)\n"
        "    vram = torch.cuda.get_device_properties(0).total_memory / (1024**3)\n"
        "    print(f'GPU_CHECK:{name}|{vram:.1f}')\n"
        "else:\n"
        "    print('GPU_CHECK:NONE|0.0')\n"
    )
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as tf:
        tf.write(code)
        probe_path = tf.name
    try:
        res = run_colab(base, ["exec", "-s", session, "-f", probe_path], timeout=45)
        out = (res.stdout + "\n" + res.stderr).strip()
        m = re.search(r"GPU_CHECK:([^|\n]+)\|([0-9.]+)", out)
        if not m:
            return ("UNKNOWN", 0.0)
        return (m.group(1).strip(), float(m.group(2)))
    finally:
        try:
            os.unlink(probe_path)
        except OSError:
            pass


def try_once(base: list[str], session: str, gpu_order: list[str], min_vram: float, timeout_sec: int) -> bool:
    for gpu in gpu_order:
        print(f"=== Requesting --gpu {gpu} (session: {session}) ===", flush=True)
        stop_session(base, session)
        cmd = ["new", "-s", session, "--gpu", gpu]
        # Only A100 accepts --high-mem (to get 80 GB instead of 40 GB); G4/H100 reject it.
        if gpu == "A100":
            cmd.append("--high-mem")
        try:
            res = run_colab(base, cmd, timeout=timeout_sec)
            if res.stdout.strip():
                print(res.stdout.strip(), flush=True)
            if res.returncode != 0:
                if res.stderr.strip():
                    print(res.stderr.strip(), flush=True)
                stop_session(base, session)
                continue
        except subprocess.TimeoutExpired:
            print(f"Timed out after {timeout_sec}s waiting for {gpu}; cleaning up...", flush=True)
            stop_session(base, session)
            continue

        name, vram = check_vram(base, session)
        if vram >= min_vram:
            print(f"SUCCESS: {name} ({vram:.1f} GB VRAM) ready on session '{session}'", flush=True)
            return True

        print(f"VRAM guard triggered ({name}, {vram:.1f} GB < {min_vram:.0f} GB) -> stopping immediately (0 CCUs wasted).", flush=True)
        stop_session(base, session)

    return False


def main() -> int:
    parser = argparse.ArgumentParser(description="Provision a high-VRAM Google Colab GPU with VRAM guard.")
    parser.add_argument("--session", default="llm-host", help="Colab session name (default: llm-host)")
    parser.add_argument("--fallback", action="store_true", help="Fall back from G4 (96 GB) to H100 / A100-80GB")
    parser.add_argument("--min-vram", type=float, default=None, help="Minimum required VRAM in GB")
    parser.add_argument("--wait", action="store_true", help="Retry every 5-15 minutes if all target GPUs are busy")
    parser.add_argument("--timeout", type=int, default=90, help="Per-GPU allocation timeout in seconds (default: 90)")
    args = parser.parse_args()

    base = [find_colab_bin(), *detect_auth_args()]
    gpu_order = ["G4", "H100", "A100"] if args.fallback else ["G4"]
    min_vram = args.min_vram if args.min_vram is not None else (75.0 if args.fallback else 90.0)

    attempt = 1
    while True:
        if try_once(base, args.session, gpu_order, min_vram, args.timeout):
            return 0
        if not args.wait:
            print(f"ALL_BUSY: {'/'.join(gpu_order)} unavailable right now. Re-run with --wait to auto-retry.", flush=True)
            return 2
        delay = random.randint(300, 900)
        print(f"[attempt {attempt}] Target pools busy; retrying in {delay // 60}m {delay % 60}s...", flush=True)
        attempt += 1
        time.sleep(delay)


if __name__ == "__main__":
    sys.exit(main())
