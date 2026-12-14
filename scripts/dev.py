"""Jalankan dan hentikan proses development milik checkout ini."""

import fcntl
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / ".dev"
ENDPOINT = STATE / "stop.sock"


def stop() -> int:
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(20)
        try:
            client.connect(str(ENDPOINT))
        except (FileNotFoundError, ConnectionRefusedError):
            print("Tidak ada sesi make dev yang aktif.")
            return 0
        # Server menutup koneksi setelah proses anak berhenti.
        client.recv(1)
    print("FastAPI dan Vite sudah dihentikan.")
    return 0


def terminate(processes) -> None:
    for process in processes:
        if process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
    for process in processes:
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()


def run() -> int:
    STATE.mkdir(mode=0o700, exist_ok=True)
    with (STATE / "lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("make dev sudah aktif. Gunakan make dev-stop.", file=sys.stderr)
            return 1

        stopping = False

        def request_stop(signum, frame):
            nonlocal stopping
            stopping = True

        signal.signal(signal.SIGINT, request_stop)
        signal.signal(signal.SIGTERM, request_stop)
        ENDPOINT.unlink(missing_ok=True)
        with socket.socket(socket.AF_UNIX) as server:
            server.bind(str(ENDPOINT))
            server.listen(1)
            server.settimeout(0.2)
            connection = None
            processes = []
            try:
                setup = subprocess.Popen(["make", "setup"], cwd=ROOT, start_new_session=True)
                processes.append(setup)
                while not stopping:
                    try:
                        connection, _ = server.accept()
                        break
                    except socket.timeout:
                        pass

                    result = setup.poll()
                    if result is None:
                        continue
                    if result != 0:
                        return result
                    if len(processes) == 1:
                        processes.append(subprocess.Popen(
                            [str(ROOT / ".venv/bin/python"), "-m", "uvicorn",
                             "app.main:app", "--reload", "--port", "8000"],
                            cwd=ROOT / "backend", start_new_session=True,
                        ))
                        processes.append(subprocess.Popen(
                            ["node", "node_modules/vite/bin/vite.js"],
                            cwd=ROOT / "frontend", start_new_session=True,
                        ))
                    for process in processes[1:]:
                        result = process.poll()
                        if result is not None:
                            return result
                return 0
            finally:
                terminate(processes)
                ENDPOINT.unlink(missing_ok=True)
                if connection is not None:
                    connection.close()


if __name__ == "__main__":
    sys.exit(stop() if sys.argv[1:] == ["stop"] else run())
