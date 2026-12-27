"""Run the whole analysis: python run_all.py"""
import subprocess
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent / "src"
for step in sorted(SRC.glob("step*.py")):
    subprocess.run([sys.executable, step.name], cwd=SRC, check=True)
