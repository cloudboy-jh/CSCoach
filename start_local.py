"""Set up and run the development project (Windows x64, Python 3.12: the bundled parser wheel requires it)."""
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import sys
import venv


def main():
    parser = argparse.ArgumentParser(description="Set up and start CS2 Narrative locally")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--test", action="store_true", help="Run the test suite instead of starting the server")
    parser.add_argument("--install", action="store_true", help="Refresh the project's installed dependencies")
    args = parser.parse_args()
    if sys.version_info < (3, 11):
        parser.exit(2, "Python 3.11 or newer is required. Python 3.12 is recommended.\n")
    root = Path(__file__).resolve().parent
    environment = root / ".venv"
    executable = environment / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    marker = environment / ".cs2story-local-setup"
    try:
        if not executable.exists():
            print("Creating the project's Python environment…", flush=True)
            venv.EnvBuilder(with_pip=True).create(environment)
        if not marker.exists() or args.install:
            print("Installing the development project and dependencies…", flush=True)
            subprocess.run([str(executable), "-m", "pip", "install", "--find-links", str(root / "vendor/demoparser2-fixed8"), "-e", ".[test]"], cwd=root, check=True)
            marker.touch()
        if args.test:
            subprocess.run([str(executable), "-m", "pytest", "-q"], cwd=root, check=True)
        else:
            print(f"Open http://127.0.0.1:{args.port} in your browser. Press Ctrl+C to stop.", flush=True)
            subprocess.run([str(executable), "-m", "cs2story.cli", "serve", "--port", str(args.port)], cwd=root, check=True)
    except KeyboardInterrupt:
        pass
    except (OSError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Local setup failed: {exc}\n")


if __name__ == "__main__":
    main()
