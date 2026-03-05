import subprocess
import threading
import time
import os
import json
from gi.repository import GLib

def mango_request(cmd_args):
    try:
        # mmsg command args should be passed as a list
        cmd = ["mmsg"] + cmd_args
        result = subprocess.run(cmd, capture_output=True, text=True)
        return result.stdout.strip()
    except Exception as e:
        print(f"Mango request error: {e}")
        return ""

def mango_dispatch(cmd_str):
    """
    Executes a mango command.
    """
    # Simply run it as args?
    pass

def listen_events(callback):
    def run():
        # mmsg -w watches for events
        cmd = ["mmsg", "-w"]
        while True:
            try:
                process = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    bufsize=1
                )
                
                for line in process.stdout:
                    if line:
                        callback(line.strip())
                
                process.wait()
                time.sleep(1) # Wait before restarting if it crashes
            except Exception as e:
                print(f"Error in mango event listener: {e}")
                time.sleep(1)

    threading.Thread(target=run, daemon=True).start()

def fetch_status_lines():
    """
    Synchronously fetches `mmsg -g` output.
    """
    output = mango_request(["-g"])
    return output.split("\n") if output else []

def get_mango_status():
    """
    Returns the output of `mmsg -g` as a list of lines.
    """
    return fetch_status_lines()

# Parsing functions (Pure)

def parse_workspaces(lines, monitor_name=None):
    workspaces = []
    for line in lines:
        parts = line.split()
        if len(parts) >= 6 and parts[1] == "tag":
            mon_name = parts[0]
            if monitor_name and mon_name != monitor_name:
                continue
                
            try:
                tag_id = parts[2]
                is_active = parts[3] == "1"
                is_occupied = parts[4] != "0" 
                
                workspaces.append({
                    "id": tag_id,
                    "name": tag_id,
                    "monitor": mon_name,
                    "windows": 1 if is_occupied else 0,
                    "active": is_active
                })
            except ValueError:
                continue
    return workspaces

def parse_monitors(lines):
    monitors_data = {}
    for line in lines:
        parts = line.split()
        if len(parts) >= 3:
            name = parts[0]
            prop = parts[1]
            val = parts[2]
            
            if name not in monitors_data:
                monitors_data[name] = {"name": name}
            
            if prop == "x":
                try: monitors_data[name]["x"] = int(val)
                except: pass
            elif prop == "y":
                try: monitors_data[name]["y"] = int(val)
                except: pass
                
    monitors = []
    for m in monitors_data.values():
        if "x" in m and "y" in m:
            monitors.append(m)
    return monitors

def parse_active_client(lines, monitor_name):
    client = {"title": "", "class": ""}
    for line in lines:
        parts = line.split(" ", 2)
        if len(parts) >= 3 and parts[0] == monitor_name:
            key = parts[1]
            val = parts[2]
            
            if key == "title":
                client["title"] = val
            elif key == "appid":
                client["class"] = val
    return client

def parse_active_workspace(lines, monitor_name):
    workspaces = parse_workspaces(lines, monitor_name)
    for w in workspaces:
        if w["active"]:
            return w["id"]
    return "1"

# Legacy Synchronous Wrappers (for compatibility/initial load)

def get_workspaces(monitor_name):
    lines = fetch_status_lines()
    return parse_workspaces(lines, monitor_name)

def get_monitors():
    lines = fetch_status_lines()
    return parse_monitors(lines)

def get_active_client(monitor_name):
    lines = fetch_status_lines()
    return parse_active_client(lines, monitor_name)

def get_active_workspace(monitor_name):
    lines = fetch_status_lines()
    return parse_active_workspace(lines, monitor_name)


# Async Functions

# Async Functions

def _run_async(target, callback, *args):
    def worker():
        try:
            result = target(*args)
            if callback:
                GLib.idle_add(callback, result)
        except Exception as e:
            print(f"Async error in {target.__name__}: {e}")

    threading.Thread(target=worker, daemon=True).start()

# Imported helper
from utils.wayland_client import get_windows_for_monitor

def fetch_state_async(monitor_name, callback):
    """
    Fetches all state for a monitor asynchronously and returns a dict:
    {
        'workspaces': [],
        'active_workspace': str,
        'active_client': {}, # Legacy/Fallback
        'windows': [] # New full list filtered by monitor
    }
    """
    def task(mon):
        # Fetch generic mango status (sync)
        lines = fetch_status_lines()
        
        # Fetch windows via direct wayland client
        windows = get_windows_for_monitor(mon)
        
        return {
            "workspaces": parse_workspaces(lines, mon),
            "active_workspace": parse_active_workspace(lines, mon),
            "active_client": parse_active_client(lines, mon),
            "windows": windows
        }
    
    _run_async(task, callback, monitor_name)
