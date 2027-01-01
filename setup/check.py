"""Runs every offline check, on any OS: python setup/check.py

Set TESTGEN_DIR=<testgen clone>/testgen/template to include the checks that run TestGen's real templates.
Blueprint validation (`make validate`) needs the md-blueprints CLI and is run too when it is on the PATH.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
steps = [
    ["flights/gander-model/build_flight.py", "--check"],
    ["flights/gander-model/tests/run_tests.py"],
    ["flights/gander-metadata-loader/tests/run_tests.py"],
    ["flights/gander-runner/tests/run_tests.py"],
    ["setup/test_gander.py"],
]
failed = []
for step in steps:
    print(f"\n== {' '.join(step)}")
    if subprocess.run([sys.executable, *step], cwd=ROOT).returncode:
        failed.append(step[0])
if shutil.which("md-blueprints"):
    print("\n== md-blueprints validate")
    if subprocess.run(["md-blueprints", "validate"], cwd=ROOT, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}).returncode:
        failed.append("md-blueprints validate")
print("\nFAILED: " + ", ".join(failed) if failed else "\nall checks passed")
sys.exit(1 if failed else 0)
