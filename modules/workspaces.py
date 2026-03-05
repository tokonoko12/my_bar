import gi
import json
import os
import subprocess
from gi.repository import Gtk, Gdk, GLib

# Import both utility modules
from utils.hyprland import hypr_request, listen_events as hypr_listen_events, get_active_workspace as hypr_get_active_workspace
from utils.mango import mango_dispatch, listen_events as mango_listen_events, fetch_state_async as mango_fetch_state_async
from utils.sway import sway_command, listen_events as sway_listen_events, fetch_state_async as sway_fetch_state_async

# Detect WM
xdg_desktop = os.environ.get("XDG_CURRENT_DESKTOP", "").lower()
IS_MANGO = "mango" in xdg_desktop
IS_SWAY = "sway" in xdg_desktop or "SWAYSOCK" in os.environ

class Workspaces(Gtk.Box):
    def __init__(self, on_select, monitor_name, config=None):
        super().__init__(spacing=0)
        self.on_select = on_select
        self.monitor_name = monitor_name
        self.config = config or {}
        self.workspace_widgets = {}
        self.static_workspaces = self.config.get("monitors", {}).get(self.monitor_name, {}).copy()
        self.known_workspaces = self.static_workspaces.copy()
        self.active = None
        self._refresh_timer_id = None

        self.refresh()
        
        # Determine which event listener to start
        if IS_MANGO:
            mango_listen_events(self.on_mango_event)
        elif IS_SWAY:
            sway_listen_events(self.on_sway_event)
        else:
            hypr_listen_events(self.on_hypr_event)

    def refresh(self):
        if IS_MANGO:
            self._refresh_mango()
        elif IS_SWAY:
            self._refresh_sway()
        else:
            # Sync hyprland refresh still does clear -> rebuild
            self.foreach(self.remove)
            self.workspace_widgets.clear()
            self._refresh_hyprland()
            self.show_all()
            if self.active:
                self.on_select(self.active)

    def _refresh_mango(self):
        mango_fetch_state_async(self.monitor_name, self._on_mango_data)

    def _refresh_sway(self):
        sway_fetch_state_async(self.monitor_name, self._on_sway_data)

    def _on_sway_data(self, data):
        self.foreach(self.remove)
        self.workspace_widgets.clear()

        workspaces = data.get("workspaces", [])
        active_w = data.get("active_workspace", "1")
        self.active = str(active_w) if active_w is not None else None
        
        for w in workspaces:
            wid = str(w["name"])
            if wid not in self.static_workspaces:
                self.known_workspaces[wid] = wid

        to_render = []
        for wid, name in self.known_workspaces.items():
            wm_w = next((w for w in workspaces if str(w["name"]) == wid), None)
            is_occupied = wm_w is not None
            to_render.append((wid, name, is_occupied))
            
        def sort_key(item):
            wid = item[0]
            try: return (0, int(wid))
            except: return (1, str(wid))
            
        to_render.sort(key=sort_key)

        for wid, name, is_occ in to_render:
            self._create_workspace_widget(wid, name, is_occ)
            
        self.show_all()
        if self.active:
            self.on_select(self.active)

    def _on_mango_data(self, data):
        # Callback on main thread
        self.foreach(self.remove)
        self.workspace_widgets.clear()

        workspaces = data.get("workspaces", [])
        active_w = data.get("active_workspace", "1")
        self.active = str(active_w) if active_w is not None else None
        
        for w in workspaces:
            wid = str(w["id"])
            if wid not in self.static_workspaces:
                self.known_workspaces[wid] = wid

        to_render = []
        for wid, name in self.known_workspaces.items():
            wm_w = next((w for w in workspaces if str(w["id"]) == wid), None)
            is_occupied = (wm_w is not None and wm_w.get("windows", 0) > 0)
            to_render.append((wid, name, is_occupied))
            
        to_render.sort(key=lambda item: int(item[0]) if str(item[0]).isdigit() else 0)

        for wid, name, is_occ in to_render:
            self._create_workspace_widget(wid, name, is_occ)
            
        self.show_all()
        if self.active:
            self.on_select(self.active)

    def _refresh_hyprland(self):
        try:
            workspaces = json.loads(hypr_request("j/workspaces"))
        except Exception as e:
            print(f"Error fetching data: {e}")
            workspaces = []

        active_w = hypr_get_active_workspace(self.monitor_name)
        self.active = str(active_w) if active_w is not None else None
        
        # update known workspaces
        for w in workspaces:
            wid = str(w["id"])
            name = w.get("name", wid)
            # Filter special workspaces
            if name.startswith("special:") or (isinstance(w["id"], int) and w["id"] < 0):
                continue
            
            # If it's on this monitor, update its name in known_workspaces
            if w.get("monitor") == self.monitor_name:
                if wid in self.static_workspaces:
                    self.known_workspaces[wid] = self.static_workspaces[wid]
                else:
                    self.known_workspaces[wid] = name

        to_render = []
        for wid, name in self.known_workspaces.items():
            wm_w = next((w for w in workspaces if str(w["id"]) == wid), None)
            
            if wm_w and wm_w.get("monitor") != self.monitor_name:
                continue
                
            is_occupied = wm_w.get("windows", 0) > 0 if wm_w else False
            to_render.append((wid, name, is_occupied))

        def sort_key(item):
            wid = item[0]
            try: return (0, int(wid))
            except: return (1, str(wid))

        to_render.sort(key=sort_key)

        for wid, name, is_occ in to_render:
            self._create_workspace_widget(wid, name, is_occ)

    def _create_workspace_widget(self, wid, name, is_occupied):
        # Main content box
        content_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        content_box.set_valign(Gtk.Align.CENTER)
        content_box.get_style_context().add_class("workspace-content")
        context = content_box.get_style_context()

        # Let CSS handle the occupied vs inactive state styles without shifting layout
        label_text = name
            
        lbl = Gtk.Label(label=label_text)
        
        # Set active state
        if wid == self.active:
            context.add_class("active")
        else:
            context.add_class("inactive")

        # Set occupied state
        if is_occupied:
            context.add_class("occupied")
        
        content_box.pack_start(lbl, False, False, 0)

        eb = Gtk.EventBox()
        eb.add(content_box)
        eb.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        eb.connect("button-press-event", self.clicked, wid)
        
        # Add pointer cursor
        def on_enter(widget, event):
            window = widget.get_window()
            if window:
                window.set_cursor(Gdk.Cursor(Gdk.CursorType.HAND2))
        
        def on_leave(widget, event):
            window = widget.get_window()
            if window:
                window.set_cursor(None)
                
        eb.connect("enter-notify-event", on_enter)
        eb.connect("leave-notify-event", on_leave)

        self.pack_start(eb, False, False, 0)
        self.workspace_widgets[wid] = content_box

    def clicked(self, _, __, wid):
        if IS_MANGO:
            # For Mango, use mmsg -t <id> to switch tag
            subprocess.run(["mmsg", "-t", wid])
        elif IS_SWAY:
            sway_command(f"workspace {wid}")
        else:
            hypr_request(f"dispatch workspace {wid}")
            
        self.on_select(wid)

    def on_hypr_event(self, evt):
        if (evt.startswith("workspace>>") or 
            evt.startswith("focusedmon>>") or
            evt.startswith("openwindow>>") or
            evt.startswith("closewindow>>") or
            evt.startswith("movewindow>>")):
            
            if "window" in evt:
                 GLib.idle_add(self.refresh)
            else:
                wid = hypr_get_active_workspace(self.monitor_name)
                GLib.idle_add(self.set_active, wid)

    def _queue_refresh(self):
        """Debounced refresh: collapses rapid-fire events into one refresh."""
        if self._refresh_timer_id is not None:
            GLib.source_remove(self._refresh_timer_id)
        self._refresh_timer_id = GLib.timeout_add(80, self._do_refresh)

    def _do_refresh(self):
        self._refresh_timer_id = None
        self.refresh()
        return False

    def on_mango_event(self, evt):
        GLib.idle_add(self._queue_refresh)

    def on_sway_event(self, evt):
        GLib.idle_add(self._queue_refresh)

    def set_active(self, wid):
        wid_str = str(wid) if wid is not None else None
        self.active = wid_str
        for w, box in self.workspace_widgets.items():
            context = box.get_style_context()
            if w == wid_str:
                context.remove_class("inactive")
                context.add_class("active")
            else:
                context.remove_class("active")
                context.add_class("inactive")
        self.on_select(wid_str)
