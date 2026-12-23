"""Smoke test a built NeonBreaker.exe with SDL's dummy video and audio drivers.

Usage:
    python packaging\\smoke_exe.py dist\\NeonBreaker.exe
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

STARTUP_SECONDS = 3.0


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 1:
        print("Usage: python packaging/smoke_exe.py <path-to-NeonBreaker.exe>")
        return 2

    exe = Path(args[0]).resolve()
    if not exe.is_file():
        print(f"Executable not found: {exe}")
        return 2

    env = os.environ.copy()
    env["SDL_VIDEODRIVER"] = "dummy"
    env["SDL_AUDIODRIVER"] = "dummy"
    env["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
    proc = subprocess.Popen([str(exe)], cwd=str(exe.parent), env=env)
    try:
        time.sleep(STARTUP_SECONDS)
        if proc.poll() is not None:
            print(f"{exe.name} exited early with code {proc.returncode}")
            return 1
        print(f"{exe.name} stayed alive for {STARTUP_SECONDS:.0f} seconds")
        return 0
    finally:
        if proc.poll() is None:
            if sys.platform == "win32":
                subprocess.run(
                    ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                    capture_output=True,
                    check=False,
                )
            else:
                proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=10)


if __name__ == "__main__":
    raise SystemExit(main())
