import os
import socket
import json
import time
import threading

# ============================================================
# Hyprland IPC
# ============================================================

RUNTIME = os.environ.get("XDG_RUNTIME_DIR", "/run/user/1000")
SIG = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE", "")
BASE = f"{RUNTIME}/hypr/{SIG}"

REQ_SOCK = f"{BASE}/.socket.sock"
EVT_SOCK = f"{BASE}/.socket2.sock"


def hypr_request(cmd: str) -> str:
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.connect(REQ_SOCK)
            s.sendall(cmd.encode())
            return s.recv(65536).decode()
    except Exception as e:
        print(f"Hyprland request error: {e}")
        return ""


def listen_events(callback):
    def run():
        while True:
            try:
                with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
                    s.connect(EVT_SOCK)
                    buffer = ""
                    while True:
                        data = s.recv(4096).decode("utf-8", errors="replace")
                        if not data:
                            break
                        buffer += data
                        while "\n" in buffer:
                            line, buffer = buffer.split("\n", 1)
                            if line:
                                callback(line)
            except Exception as e:
                print(f"Error in event listener: {e}")
                time.sleep(1)

    threading.Thread(target=run, daemon=True).start()


def get_active_workspace(monitor_name) -> str:
    try:
        monitors = json.loads(hypr_request("j/monitors"))
        for m in monitors:
            if m["name"] == monitor_name:
                return str(m["activeWorkspace"]["id"])
        return "1"
    except Exception as e:
        print(f"Error getting active workspace for {monitor_name}: {e}")
        return "1"
