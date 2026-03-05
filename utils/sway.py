import os
import json
import time
import threading
import subprocess
from gi.repository import GLib

def sway_request(cmd_type, raw=True):
    try:
        args = ["swaymsg", "-t", cmd_type]
        if raw:
            args.append("--raw")
        result = subprocess.run(args, capture_output=True, text=True)
        if result.returncode == 0:
            return result.stdout.strip()
        else:
            return ""
    except Exception as e:
        print(f"Sway request error: {e}")
        return ""

def sway_command(cmd_str):
    try:
        subprocess.run(["swaymsg"] + cmd_str.split(), capture_output=True)
    except Exception as e:
        print(f"Sway command error: {e}")

def listen_events(callback):
    def run():
        while True:
            try:
                # Subscribe to workspace, window, and mode events
                process = subprocess.Popen(
                    ["swaymsg", "-t", "subscribe", "-m", '["workspace", "window", "mode"]'],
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
                print(f"Error in sway event listener: {e}")
                time.sleep(1)

    threading.Thread(target=run, daemon=True).start()

def get_active_workspace(monitor_name=None):
    try:
        workspaces = json.loads(sway_request("get_workspaces"))
        for w in workspaces:
            if w.get("focused"):
                return str(w.get("name"))
        
        if monitor_name:
            for w in workspaces:
                if w.get("output") == monitor_name and w.get("visible"):
                    return str(w.get("name"))
        return "1"
    except Exception as e:
        print(f"Error getting active workspace: {e}")
        return "1"

def get_monitors():
    try:
        outputs = json.loads(sway_request("get_outputs"))
        monitors = []
        for out in outputs:
            if out.get("active"):
                rect = out.get("rect", {})
                monitors.append({
                    "name": out.get("name"),
                    "x": rect.get("x", 0),
                    "y": rect.get("y", 0),
                    "width": rect.get("width", 0),
                    "height": rect.get("height", 0)
                })
        return monitors
    except Exception as e:
        print(f"Error getting sway monitors: {e}")
        return []

def _run_async(target, callback, *args):
    def worker():
        try:
            result = target(*args)
            if callback:
                GLib.idle_add(callback, result)
        except Exception as e:
            print(f"Async error in {target.__name__}: {e}")

    threading.Thread(target=worker, daemon=True).start()

def fetch_state_async(monitor_name, callback):
    """
    Fetches sway state asynchronously.
    """
    def task(mon):
        try:
            workspaces = json.loads(sway_request("get_workspaces"))
            tree_str = sway_request("get_tree")
            tree = json.loads(tree_str) if tree_str else {}
            
            active_ws = None
            monitor_workspaces = []
            
            for w in workspaces:
                if w.get("output") == mon:
                    monitor_workspaces.append(w)
                    if w.get("visible"):
                        active_ws = str(w.get("name"))
                        
            windows = []
            
            def extract_windows(node, target_ws_name, current_ws_name=None):
                node_type = node.get("type")
                if node_type == "workspace":
                    current_ws_name = node.get("name")
                    
                if node_type in ["con", "floating_con"] and (node.get("app_id") is not None or node.get("window") is not None):
                    if current_ws_name == target_ws_name:
                        title = node.get("name", "")
                        if "picture-in-picture" not in title.lower():
                            # sway uses app_id for wayland native apps, window_properties.class for xwayland
                            app_class = node.get("app_id") or (node.get("window_properties", {}).get("class") if node.get("window_properties") else "")
                            windows.append({
                                "id": node.get("id"),
                                "title": title,
                                "class": app_class,
                                "active": node.get("focused", False)
                            })
                
                for child in node.get("nodes", []) + node.get("floating_nodes", []):
                    extract_windows(child, target_ws_name, current_ws_name)
            
            if active_ws and tree:
                extract_windows(tree, active_ws)
                
            return {
                "workspaces": monitor_workspaces,
                "active_workspace": active_ws,
                "windows": windows,
                "tree": tree
            }
        except Exception as e:
            print(f"Error fetching sway state: {e}")
            return {
                "workspaces": [],
                "active_workspace": "1",
                "windows": [],
                "tree": {}
            }
            
    _run_async(task, callback, monitor_name)
