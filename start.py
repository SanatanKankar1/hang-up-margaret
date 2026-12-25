"""Opens everything at once: Ollama, the website and the browser.

On Windows, double-click start.bat. On Mac or Linux, run: python start.py
"""

import os
import socket
import subprocess
import threading
import time
import webbrowser
from pathlib import Path

import requests
import uvicorn

from app.ai_model import AIError, load_model
from app.config import settings


def is_margaret(port):
    """Is our website already running on this port?"""
    try:
        return "moods" in requests.get(f"http://127.0.0.1:{port}/api/options", timeout=2).json()
    except (requests.RequestException, ValueError):
        return False


def is_free(port):
    with socket.socket() as test:
        return test.connect_ex(("127.0.0.1", port)) != 0


def open_ollama():
    """Open the Ollama app on Windows, if it isn't open yet."""
    app = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama app.exe"
    if settings.ai_provider == "ollama" and app.exists():
        try:
            requests.get(settings.ollama_url, timeout=2)
        except requests.RequestException:
            print("Opening Ollama...")
            subprocess.Popen([str(app)])


def open_browser_when_ready(port):
    for _ in range(60):
        if is_margaret(port):
            webbrowser.open(f"http://localhost:{port}")
            break
        time.sleep(0.5)

    # Wake the AI now, so that the first call starts quickly.
    for _ in range(10):
        try:
            load_model(settings).wake_up()
            print("\nThe AI is awake. Margaret is ready!\n")
            return
        except AIError:
            time.sleep(3)  # Ollama may still be opening


def main():
    for port in range(8000, 8010):
        if is_margaret(port):
            print("The website is already running. Opening it in your browser.")
            webbrowser.open(f"http://localhost:{port}")
            return
        if is_free(port):  # another program may be using port 8000
            break
    else:
        raise SystemExit("Ports 8000 to 8009 are all busy. Close some programs and try again.")

    open_ollama()
    print(f"\n  Hang Up, Margaret!  ->  http://localhost:{port}")
    print("  Keep this window open. Close it to stop the website.\n")
    threading.Thread(target=open_browser_when_ready, args=(port,), daemon=True).start()
    uvicorn.run("app.main:app", port=port, log_level="warning")


if __name__ == "__main__":
    main()
