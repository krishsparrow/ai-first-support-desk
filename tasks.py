"""Cross-platform task runner, for machines without `make` (e.g. Windows).

uv run python tasks.py dev | test | lint | eval | demo
"""

import subprocess
import sys

TASKS = {
    "dev": [sys.executable, "-m", "uvicorn", "app.web:create_app", "--factory", "--port", "8000", "--reload"],
    "test": [sys.executable, "-m", "pytest", "-q"],
    "lint": [sys.executable, "-m", "ruff", "check", "."],
    "eval": [sys.executable, "-m", "evals.run"],
    "demo": [sys.executable, "-m", "scripts.seed"],
}

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in TASKS:
        print("usage: python tasks.py " + " | ".join(TASKS))
        sys.exit(2)
    sys.exit(subprocess.call(TASKS[sys.argv[1]] + sys.argv[2:]))
