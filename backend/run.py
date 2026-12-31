"""Development server runner for the Money-Smart Banking Tutor backend."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

try:
    import uvicorn
except ModuleNotFoundError:
    backend_dir = Path(__file__).resolve().parent
    candidates = (
        backend_dir / "venv" / "Scripts" / "python.exe",
        backend_dir / ".venv" / "Scripts" / "python.exe",
        backend_dir / "venv" / "bin" / "python",
        backend_dir / ".venv" / "bin" / "python",
    )
    venv_python = next((p for p in candidates if p.is_file()), None)
    if venv_python is not None and os.environ.get("_MSBT_REEXEC") != "1":
        env = {**os.environ, "_MSBT_REEXEC": "1"}
        raise SystemExit(
            subprocess.call([str(venv_python), str(Path(__file__).resolve()), *sys.argv[1:]], env=env)
        )
    raise

if __name__ == "__main__":
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run("main:app", host=host, port=port, reload=True)
