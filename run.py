"""Single-command launcher to initialize DB and start FastAPI backend + Streamlit frontend."""

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent
load_dotenv(ROOT_DIR / ".env")


def wait_for_backend(url: str, timeout: int = 30) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            r = httpx.get(f"{url}/api/health", timeout=2.0)
            if r.status_code == 200:
                return True
        except Exception:
            pass
        time.sleep(0.5)
    return False


def main() -> int:
    backend_host = os.getenv("BACKEND_HOST", "127.0.0.1")
    backend_port = os.getenv("BACKEND_PORT", "8000")
    frontend_port = os.getenv("FRONTEND_PORT", "8501")
    backend_url = f"http://{backend_host}:{backend_port}"

    print(f"[run.py] Initializing database...")
    sys.path.insert(0, str(ROOT_DIR))
    from backend.database.db import init_db

    init_db()

    env = os.environ.copy()
    env["BACKEND_URL"] = backend_url
    env["PYTHONPATH"] = str(ROOT_DIR)

    print(f"[run.py] Starting FastAPI backend on {backend_url} (docs: {backend_url}/docs)")
    backend_proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "backend.main:app",
            "--host",
            backend_host,
            "--port",
            str(backend_port),
        ],
        cwd=str(ROOT_DIR),
        env=env,
    )

    if not wait_for_backend(backend_url, timeout=30):
        print("[run.py] Warning: Backend health check timed out; continuing to launch frontend.")

    print(f"[run.py] Starting Streamlit frontend on http://localhost:{frontend_port}")
    frontend_proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "streamlit",
            "run",
            str(ROOT_DIR / "frontend" / "app.py"),
            "--server.port",
            str(frontend_port),
            "--server.headless",
            "true",
        ],
        cwd=str(ROOT_DIR),
        env=env,
    )

    def _shutdown(*_args):
        print("\n[run.py] Shutting down services...")
        for proc in (frontend_proc, backend_proc):
            if proc.poll() is None:
                proc.terminate()
        sys.exit(0)

    signal.signal(signal.SIGINT, _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)

    try:
        while True:
            if backend_proc.poll() is not None:
                print("[run.py] Backend process exited.")
                break
            if frontend_proc.poll() is not None:
                print("[run.py] Frontend process exited.")
                break
            time.sleep(1)
    finally:
        for proc in (frontend_proc, backend_proc):
            if proc.poll() is None:
                proc.terminate()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
