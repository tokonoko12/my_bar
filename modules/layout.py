import os
import json
import threading
from gi.repository import Gtk, Gdk, GLib

from utils.hyprland import hypr_request, listen_events as hypr_listen_events
from utils.mango import listen_events as mango_listen_events, fetch_status_lines
from utils.sway import listen_events as sway_listen_events, sway_request

xdg_desktop = os.environ.get("XDG_CURRENT_DESKTOP", "").lower()
IS_MANGO = "mango" in xdg_desktop
IS_SWAY = "sway" in xdg_desktop or "SWAYSOCK" in os.environ

class LayoutIndicator(Gtk.EventBox):
    def __init__(self, monitor_name, config=None):
        super().__init__()
        
        self.lbl = Gtk.Label(label="UNK")
        self.lbl.get_style_context().add_class("layout-indicator")
        self.add(self.lbl)
        
        self.monitor_name = monitor_name
        self.config = config or {}
        self.current_layout = ""

        # Setup click handlers
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.connect("button-press-event", self.on_click)
        self.connect("enter-notify-event", self.on_enter)
        self.connect("leave-notify-event", self.on_leave)

        GLib.idle_add(self.update_layout)

        if IS_MANGO:
            mango_listen_events(self.on_mango_event)
        elif IS_SWAY:
            sway_listen_events(self.on_sway_event)
        else:
            hypr_listen_events(self.on_hypr_event)

    def update_layout(self):
        """Dispatch layout fetch to a background thread to avoid blocking GTK main loop."""
        if IS_MANGO:
            # Mango fetch_status_lines is synchronous but fast enough to stay inline
            try:
                lines = fetch_status_lines()
                for line in lines:
                    parts = line.split()
                    if len(parts) >= 2 and parts[0] == "layout":
                        self.current_layout = parts[1]
                        self.lbl.set_text(self.current_layout.upper())
                        return
                self.lbl.set_text("UNK")
            except Exception:
                self.lbl.set_text("UNK")
        elif IS_SWAY:
            threading.Thread(target=self._fetch_sway_layout, daemon=True).start()
        else:
            threading.Thread(target=self._fetch_hypr_layout, daemon=True).start()

    def _fetch_sway_layout(self):
        """Run in background thread: fetch sway tree and compute layout string."""
        try:
            raw = sway_request("get_tree")
            tree = json.loads(raw)

            focused_node = None
            parent_node = None

            def find_focused(node, parent=None):
                nonlocal focused_node, parent_node
                if node.get("focused"):
                    focused_node = node
                    parent_node = parent
                    return True
                for child in node.get("nodes", []) + node.get("floating_nodes", []):
                    if find_focused(child, node):
                        return True
                return False

            find_focused(tree)

            if focused_node and parent_node:
                mode = parent_node.get("layout", "splith")
                is_floating = focused_node.get("type") == "floating_con"
                indicators = [mode]
                if is_floating:
                    indicators.append(self.config.get("float_indicator", "float"))
                text = " • ".join(indicators).upper()
            else:
                text = "UNK"
        except Exception as e:
            print(f"Error updating sway layout: {e}")
            text = "UNK"
        GLib.idle_add(self.lbl.set_text, text)

    def _fetch_hypr_layout(self):
        """Run in background thread: fetch hyprland layout and window state."""
        try:
            res_layout = hypr_request("j/getoption general:layout")
            data_layout = json.loads(res_layout)
            mode = data_layout.get("str", "dwindle")

            res_window = hypr_request("j/activewindow")
            if res_window.strip():
                data_window = json.loads(res_window)
                is_floating = data_window.get("floating", False)
                is_grouped = bool(data_window.get("grouped", []))
                indicators = [mode]
                if is_floating:
                    indicators.append(self.config.get("float_indicator", "float"))
                if is_grouped:
                    indicators.append(self.config.get("group_indicator", "group"))
                text = " • ".join(indicators).upper()
            else:
                text = mode.upper()
        except Exception as e:
            print(f"Error updating layout: {e}")
            text = "UNK"
        GLib.idle_add(self.lbl.set_text, text)

    def on_hypr_event(self, evt):
        if evt.startswith(("activewindow>>", "workspace>>", "focusedmon>>",
                           "changefloatingmode>>", "movewindow>>", "activewindowv2>>")):
            GLib.idle_add(self.update_layout)

    def on_mango_event(self, evt):
        GLib.idle_add(self.update_layout)

    def on_sway_event(self, evt):
        # Only update for events relevant to layout/focus changes
        GLib.idle_add(self.update_layout)

    def on_click(self, widget, event):
        if IS_SWAY:
            if event.button == 1: # Left click
                os.system("swaymsg layout toggle split")
            elif event.button == 3: # Right click
                os.system("swaymsg layout toggle tabbed stacking")
        elif not IS_MANGO: # Hyprland
            if event.button == 1: # Left click
                hypr_request("dispatch togglefloating")
            elif event.button == 3: # Right click
                hypr_request("dispatch togglesplit")
                
    def on_enter(self, widget, event):
        window = widget.get_window()
        if window:
            window.set_cursor(Gdk.Cursor(Gdk.CursorType.HAND2))

    def on_leave(self, widget, event):
        window = widget.get_window()
        if window:
            window.set_cursor(None)
