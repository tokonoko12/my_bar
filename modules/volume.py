import subprocess
from gi.repository import Gtk, Gdk, GLib

class Volume(Gtk.EventBox):
    def __init__(self, config=None):
        super().__init__()
        self.config = config or {}
        self.lbl = Gtk.Label()
        self.lbl.get_style_context().add_class("volume-module")
        self.add(self.lbl)
        
        self.connect("scroll-event", self.on_scroll)
        self.connect("button-press-event", self.on_click)
        self.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK | Gdk.EventMask.SCROLL_MASK | Gdk.EventMask.BUTTON_PRESS_MASK)
        
        # Add pointer cursor
        self.connect("enter-notify-event", self.on_enter)
        self.connect("leave-notify-event", self.on_leave)
        
        self.refresh()
        GLib.timeout_add_seconds(5, self.refresh)

    def refresh(self):
        try:
            # cmd = "wpctl get-volume @DEFAULT_AUDIO_SINK@"
            # output = "Volume: 0.30"
            res = subprocess.check_output(
                ["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"]
            ).decode().strip()
            
            # Parse "Volume: 0.xx" or "Volume: 0.xx [MUTED]"
            # We want "VOL XX%"
            if "Volume:" in res:
                parts = res.split("Volume:")[1].strip().split()
                val = float(parts[0])
                pct = int(val * 100)
                if "[MUTED]" in res:
                    txt = f" {pct}%"
                else:
                    if pct >= 50:
                        icon = " "
                    elif pct >= 20:
                        icon = " "
                    else:
                        icon = " "
                    txt = f"{icon} {pct}%"
                
                self.lbl.set_text(txt)
            else:
                self.lbl.set_text(" ?")

        except Exception as e:
            # print(f"Error getting volume: {e}")
            self.lbl.set_text(" ?")
        
        return True

    def on_click(self, widget, event):
        if event.button == 1: # Left click
            subprocess.run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"])
            self.refresh()
        elif event.button == 3: # Right click
            self.show_sink_menu(widget, event)

    def get_sinks(self):
        try:
            # Get list of sinks: id name driver source-spec status
            output = subprocess.check_output(["pactl", "list", "short", "sinks"]).decode()
            sinks = []
            for line in output.strip().split('\n'):
                if not line: continue
                parts = line.split('\t')
                if len(parts) >= 2:
                    name = parts[1]
                    sinks.append(name)
            return sinks
        except Exception as e:
            print(f"Error getting sinks: {e}")
            return []

    def get_default_sink(self):
        try:
            return subprocess.check_output(["pactl", "get-default-sink"]).decode().strip()
        except:
            return ""

    def set_sink(self, widget, sink_name):
        try:
            subprocess.run(["pactl", "set-default-sink", sink_name])
            self.refresh()
        except Exception as e:
            print(f"Error setting sink: {e}")

    def show_sink_menu(self, widget, event):
        sinks = self.get_sinks()
        if not sinks:
            return

        default_sink = self.get_default_sink()
        menu = Gtk.Menu()
        
        for sink in sinks:
            item = Gtk.CheckMenuItem(label=sink)
            if sink == default_sink:
                item.set_active(True)
            else:
                item.set_active(False)
                
            item.set_draw_as_radio(True) # Make them look like radio buttons since only one can be active
            item.connect("activate", self.set_sink, sink)
            menu.append(item)
        
        menu.show_all()
        # Popup below the widget
        menu.popup_at_widget(widget, Gdk.Gravity.SOUTH, Gdk.Gravity.NORTH, None)

    def on_scroll(self, widget, event):
        direction = event.direction
        step = self.config.get("step_size", 5)
        if direction == Gdk.ScrollDirection.UP:
             subprocess.run(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{step}%+"])
        elif direction == Gdk.ScrollDirection.DOWN:
             subprocess.run(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{step}%-"])
        self.refresh()

    def on_enter(self, widget, event):
        window = widget.get_window()
        if window:
            window.set_cursor(Gdk.Cursor(Gdk.CursorType.HAND2))

    def on_leave(self, widget, event):
        window = widget.get_window()
        if window:
            window.set_cursor(None)
