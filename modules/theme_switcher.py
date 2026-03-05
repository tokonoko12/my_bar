import os
import glob
from gi.repository import Gtk, Gdk, GLib

class ThemeSwitcher(Gtk.EventBox):
    def __init__(self, reload_callback):
        super().__init__()
        self.reload_callback = reload_callback
        
        # UI
        self.box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        self.box.get_style_context().add_class("theme-switcher")
        self.box.get_style_context().add_class("modules-left")
        
        self.icon = Gtk.Label(label="")
        self.icon.get_style_context().add_class("control-icon")
        self.box.pack_start(self.icon, False, False, 0)
        
        self.add(self.box)
        
        # Styling and events
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.connect("button-press-event", self.on_click)
        self.connect("enter-notify-event", self.on_enter)
        self.connect("leave-notify-event", self.on_leave)
        
        # Scan themes
        self.themes_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "themes")
        self.style_file = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "style.css")
        
        self.menu = Gtk.Menu()
        self._populate_menu()

    def _populate_menu(self):
        # Clear existing
        for child in self.menu.get_children():
            self.menu.remove(child)
            
        if not os.path.exists(self.themes_dir):
            return
            
        css_files = glob.glob(os.path.join(self.themes_dir, "*.css"))
        themes = [os.path.basename(f) for f in css_files]
        themes.sort()
        
        # Read current theme from style.css
        current_theme = ""
        try:
            with open(self.style_file, "r") as f:
                first_line = f.readline()
                if "@import url(\"themes/" in first_line:
                    current_theme = first_line.split("themes/")[1].split("\");")[0]
        except Exception as e:
            print(f"Error reading style.css: {e}")
            
        for theme in themes:
            mi = Gtk.MenuItem(label=theme.replace(".css", "").replace("_", " ").title())
            if theme == current_theme:
                # Add a checkmark or indicator
                mi.set_label(f"✓ {mi.get_label()}")
                
            mi.connect("activate", self.on_theme_select, theme)
            self.menu.append(mi)
            
        self.menu.show_all()

    def on_theme_select(self, menuitem, theme_filename):
        try:
            # Read style.css and update the first line
            with open(self.style_file, "r") as f:
                lines = f.readlines()
                
            if len(lines) > 0 and lines[0].startswith("@import url"):
                lines[0] = f'@import url("themes/{theme_filename}");\n'
            else:
                lines.insert(0, f'@import url("themes/{theme_filename}");\n')
                
            with open(self.style_file, "w") as f:
                f.writelines(lines)
                
            # Trigger reload callback
            if self.reload_callback:
                self.reload_callback()
                
            # Repopulate menu to update the checkmark
            self._populate_menu()
            
        except Exception as e:
            print(f"Error switching theme: {e}")

    def on_click(self, widget, event):
        if event.button == 1: # Left click
            self.menu.popup_at_widget(
                self, 
                Gdk.Gravity.SOUTH_WEST, 
                Gdk.Gravity.NORTH_WEST, 
                None
            )

    def on_enter(self, widget, event):
        window = widget.get_window()
        if window:
            window.set_cursor(Gdk.Cursor(Gdk.CursorType.HAND2))

    def on_leave(self, widget, event):
        window = widget.get_window()
        if window:
            window.set_cursor(None)
