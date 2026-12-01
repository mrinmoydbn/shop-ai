"""Run ShopAI's private API and public Streamlit UI in one demo container."""
import os
import signal
import subprocess
import sys
import time
import urllib.request


def main():
    if not os.environ.get("GOOGLE_API_KEY"):
        raise SystemExit("Set GOOGLE_API_KEY in the hosting dashboard.")
    if len(os.environ.get("AUTH_SECRET", "")) < 32:
        raise SystemExit("Set AUTH_SECRET to a random secret of at least 32 characters.")
    os.environ["SHOPAI_API_URL"] = "http://127.0.0.1:8000"
    port = str(int(os.environ.get("PORT", "10000")))
    children = []

    def stop(*_):
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    try:
        api = subprocess.Popen([
            sys.executable, "-m", "uvicorn", "shopping_ai.backend.server:app",
            "--host", "127.0.0.1", "--port", "8000", "--workers", "1",
        ])
        children.append(api)
        deadline = time.monotonic() + 120
        while True:
            if api.poll() is not None:
                raise RuntimeError("Backend stopped during startup; inspect preceding logs.")
            try:
                with urllib.request.urlopen("http://127.0.0.1:8000/api/health", timeout=2) as response:
                    if response.status == 200:
                        break
            except OSError:
                pass
            if time.monotonic() >= deadline:
                raise RuntimeError("Backend did not become healthy within 120 seconds.")
            time.sleep(0.5)
        children.append(subprocess.Popen([
            sys.executable, "-m", "streamlit", "run", "shopping_ai/frontend/app.py",
            "--server.address=0.0.0.0", f"--server.port={port}",
            "--server.headless=true", "--server.maxUploadSize=10",
        ]))
        while all(child.poll() is None for child in children):
            time.sleep(0.5)
        raise RuntimeError("An application process stopped; restarting the container is required.")
    finally:
        for child in children:
            if child.poll() is None:
                child.terminate()
        for child in children:
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()


if __name__ == "__main__":
    main()
