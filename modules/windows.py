import gi
import json
import os
import subprocess
from gi.repository import Gtk, Gdk, GLib
from utils.hyprland import hypr_request, listen_events as hypr_listen_events
from utils.mango import fetch_state_async as mango_fetch_state_async, listen_events as mango_listen_events
from utils.sway import fetch_state_async as sway_fetch_state_async, listen_events as sway_listen_events, sway_command

# Detect WM
xdg_desktop = os.environ.get("XDG_CURRENT_DESKTOP", "").lower()
IS_MANGO = "mango" in xdg_desktop
IS_SWAY = "sway" in xdg_desktop or "SWAYSOCK" in os.environ

class Windows(Gtk.Box):
    def __init__(self, monitor_name=None, config=None):
        super().__init__(spacing=0)
        self.workspace = None
        self.monitor_name = monitor_name
        self.config = config or {}
        self._refresh_timer_id = None
        
        if IS_MANGO and not self.monitor_name:
            print("Warning: Windows module initialized without monitor_name in Mango mode") 
        
        # Existing logic attached listener globally, but for Mango active window depends on monitor.
        # We'll update `set_monitor` or similar? 
        # Actually `Bar` calls `set_workspace`.
        
        if IS_MANGO:
            mango_listen_events(self.on_mango_event)
        elif IS_SWAY:
            sway_listen_events(self.on_sway_event)
        else:
            hypr_listen_events(self.on_hypr_event)

    def set_monitor(self, monitor_name):
        self.monitor_name = monitor_name

    def set_workspace(self, wid):
        self.workspace = wid
        self._queue_refresh()

    def _queue_refresh(self):
        if self._refresh_timer_id is not None:
            GLib.source_remove(self._refresh_timer_id)
        self._refresh_timer_id = GLib.timeout_add(100, self._do_refresh)

    def _do_refresh(self):
        self._refresh_timer_id = None
        self.refresh()
        return False

    def refresh(self):
        if not IS_MANGO and not IS_SWAY and self.workspace is None:
            return
            
        if IS_MANGO:
            self._refresh_mango()
        elif IS_SWAY:
            self._refresh_sway()
        else:
            # Clear existing children for synchronous Hyprland
            for child in self.get_children():
                self.remove(child)
            self._refresh_hyprland()
            
    def _refresh_mango(self):
        # For Mango, we show the active window on this monitor
        if not hasattr(self, 'monitor_name'):
             return

        mango_fetch_state_async(self.monitor_name, self._on_mango_data)

    def _refresh_sway(self):
        if not hasattr(self, 'monitor_name'):
            return
        sway_fetch_state_async(self.monitor_name, self._on_sway_data)

    def _on_sway_data(self, data):
        self.foreach(self.remove)
        windows = data.get("windows", [])
        for win in windows:
            self._create_window_item(win, active=win.get("active", False))

    def _on_mango_data(self, data):
        # Callback on main thread
        self.foreach(self.remove)
        
        # Use new windows list from lswt
        raw_windows = data.get("windows", [])
        
        # Filter windows based on config
        ignore_titles = self.config.get("ignore_titles", ["picture-in-picture"])
        windows = [w for w in raw_windows if not any(ig.lower() in w.get("title", "").lower() for ig in ignore_titles)]
        
        # If no windows found, fallback to active_client (though lswt should find it)
        if not windows:
            client = data.get("active_client", {})
            if client.get("title") and not any(ig.lower() in client["title"].lower() for ig in ignore_titles):
                windows = [ { "title": client["title"], "class": client["class"], "active": True } ]
        
        for win in windows:
            self._create_window_item(win, active=win.get("active", False))

    def _refresh_hyprland(self):
        try:
            clients = json.loads(hypr_request("j/clients"))
        except Exception as e:
            print(f"Error fetching clients: {e}")
            return

        try:
            active_addr = ""
            try:
                active_data = json.loads(hypr_request("j/activewindow"))
                active_addr = active_data.get("address", "")
            except:
                pass

            client_list = []
            for client in clients:
                if str(client["workspace"]["id"]) == str(self.workspace):
                    title = client["title"]
                    if not title:
                        continue
                    
                    ignore_titles = self.config.get("ignore_titles", ["picture-in-picture"])
                    if any(ig.lower() in title.lower() for ig in ignore_titles):
                        continue

                    client_list.append(client)

            for client in client_list:
                is_active = (client["address"] == active_addr)
                self._create_window_item(client, active=is_active)

            self.show_all()

        except Exception as e:
            print(f"Error in Windows refresh: {e}")

    def _get_icon(self, icon_name):
        theme = Gtk.IconTheme.get_default()
        if not icon_name:
            icon_name = "application-x-executable"
            
        icon_name = icon_name.lower()

        # Try list
        try_icons = [icon_name]

        # Hardcoded overrides and fallbacks for common mismatches
        icon_map = {
            "zen": ["zen-browser", "browser", "web-browser"],
            "code-oss": ["visual-studio-code", "vscode", "code", "text-editor"],
            "code": ["visual-studio-code", "vscode", "code", "text-editor"],
            "antigravity": ["cursor", "visual-studio-code", "code", "accessories-text-editor", "text-editor", "system-run"]
        }
        
        if icon_name in icon_map:
            try_icons.extend(icon_map[icon_name])
            
        try_icons.extend([
            icon_name.split('-')[0],
            f"{icon_name}-browser",
            f"{icon_name}-desktop",
            "application-x-executable"
        ])
        
        for ic in try_icons:
            if ic and theme.has_icon(ic):
                return Gtk.Image.new_from_icon_name(ic, Gtk.IconSize.MENU)

        return Gtk.Image.new_from_icon_name("application-x-executable", Gtk.IconSize.MENU)

    def _create_window_item(self, client, active, last=False):
        title = client["title"]
        app_class = client.get("class", "")
        
        ebox = Gtk.EventBox()
        content_box = Gtk.Box(spacing=4)
        ebox.add(content_box)
        
        # Icon
        icon = self._get_icon(app_class)
        icon.set_pixel_size(16)
        icon.set_margin_start(4)
        content_box.pack_start(icon, False, False, 0)
        
        # Truncate
        lbl = Gtk.Label(label=title)
        content_box.pack_start(lbl, False, False, 0)
        
        # Styling
        ebox.get_style_context().add_class("window-item")
        
        if active:
            ebox.get_style_context().add_class("active-window")
        else:
            ebox.get_style_context().add_class("inactive-window")
        
        if IS_SWAY:
            ebox.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
            ebox.connect("button-press-event", self.on_sway_click, client.get("id"))
        elif not IS_MANGO:
            # Click event (only for Hyprland for now, unless we can focus by title/id in Mango)
            ebox.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
            ebox.connect("button-press-event", self.on_click, client.get("address"))
        
        # Pointer cursor
        ebox.connect("enter-notify-event", self.on_enter)
        ebox.connect("leave-notify-event", self.on_leave)
        
        self.pack_start(ebox, True, True, 0)

        self.show_all()

    def on_click(self, widget, event, addr):
        try:
            if event.button == 1: # Left click - Focus
                pos_raw = hypr_request("cursorpos").strip()
                hypr_request(f"dispatch focuswindow address:{addr}")
                if "," in pos_raw:
                    x, y = pos_raw.split(",")
                    hypr_request(f"dispatch movecursor {x.strip()} {y.strip()}")
            elif event.button == 3: # Right click - Close
                hypr_request(f"dispatch closewindow address:{addr}")
        except Exception as e:
            print(f"Error handling window click: {e}")

    def on_sway_click(self, widget, event, con_id):
        try:
            if event.button == 1:
                sway_command(f'[con_id="{con_id}"] focus')
            elif event.button == 3:
                sway_command(f'[con_id="{con_id}"] kill')
        except Exception as e:
            print(f"Error handling sway window click: {e}")

    def on_enter(self, widget, event):
        window = widget.get_window()
        if window:
            window.set_cursor(Gdk.Cursor(Gdk.CursorType.HAND2))

    def on_leave(self, widget, event):
        window = widget.get_window()
        if window:
            window.set_cursor(None)

    def on_hypr_event(self, evt):
        if evt.startswith(
            ("openwindow>>", "closewindow>>", "movewindow>>", "activewindow>>")
        ):
            GLib.idle_add(self._queue_refresh)

    def on_mango_event(self, evt):
        GLib.idle_add(self._queue_refresh)

    def on_sway_event(self, evt):
        GLib.idle_add(self._queue_refresh)

