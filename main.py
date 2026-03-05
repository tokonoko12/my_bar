#!/usr/bin/env python3

import os
import json
import time

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GtkLayerShell", "0.1")

from gi.repository import GLib, Gdk, Gtk, GtkLayerShell

from utils.hyprland import hypr_request
from utils.mango import get_monitors as mango_get_monitors
from utils.sway import get_monitors as sway_get_monitors

# Import modules
from modules.workspaces import Workspaces
from modules.windows import Windows
from modules.layout import LayoutIndicator
from modules.mpris import MPRIS
from modules.visualizer import Visualizer
from modules.connectivity import Connectivity
from modules.volume import Volume
from modules.theme_switcher import ThemeSwitcher
from modules.separator import Separator
from modules.spacer import Spacer
from setproctitle import setproctitle

from config import load_config

setproctitle("mybar")

# ============================================================
# Bar Window
# ============================================================

# Detect WM
xdg_desktop = os.environ.get("XDG_CURRENT_DESKTOP", "").lower()
IS_MANGO = "mango" in xdg_desktop
IS_SWAY = "sway" in xdg_desktop or "SWAYSOCK" in os.environ


class Bar(Gtk.Window):
    def __init__(self, monitor_name, gdk_monitor):
        super().__init__()
        self.set_name("bar")

        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_monitor(self, gdk_monitor)
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.TOP)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.TOP, True)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.LEFT, True)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.RIGHT, True)
        GtkLayerShell.auto_exclusive_zone_enable(self)

        # self.set_default_size(1920, 24)

        main = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        main.set_margin_start(0)
        main.set_margin_end(0)
        main.set_margin_top(0)
        main.set_margin_bottom(0)

        full_config = load_config()
        bar_config = full_config.get("bar", {"left": ["workspaces"], "center": ["windows"], "right": ["mpris", "visualizer", "connectivity", "volume", "clock"]})
        widgets_config = full_config.get("widgets", {})

        # Instantiate all possible modules
        self.windows = Windows(monitor_name, config=widgets_config.get("windows", {}))
        self.windows.get_style_context().add_class("modules-center")
        self.windows.set_halign(Gtk.Align.FILL)
        
        self.theme_switcher = ThemeSwitcher(load_css)

        self.workspaces = Workspaces(self.windows.set_workspace, monitor_name, config=widgets_config.get("workspaces", {}))
        self.workspaces.get_style_context().add_class("modules-left")
        self.workspaces.get_style_context().add_class("workspaces")

        self.mpris = MPRIS(config=widgets_config.get("mpris", {}))
        self.mpris.get_style_context().add_class("mpris-module")

        self.visualizer = Visualizer(config=widgets_config.get("visualizer", {}))
        self.visualizer.get_style_context().add_class("visualizer-module")

        self.connectivity = Connectivity(config=widgets_config.get("connectivity", {}))
        self.connectivity.get_style_context().add_class("connectivity-module")

        self.volume = Volume(config=widgets_config.get("volume", {}))
        self.volume.lbl.get_style_context().add_class("volume-module")

        self.clock = Gtk.Label(xalign=1)
        self.clock_config = widgets_config.get("clock", {})
        self.clock.get_style_context().add_class("clock-module")
        GLib.timeout_add_seconds(1, self.update_clock)
        self.update_clock()

        self.layout_indicator = LayoutIndicator(monitor_name, config=widgets_config.get("layout_indicator", {}))

        widgets_map = {
            "workspaces": self.workspaces,
            "windows": self.windows,
            "theme_switcher": self.theme_switcher,
            "mpris": self.mpris,
            "visualizer": self.visualizer,
            "connectivity": self.connectivity,
            "volume": self.volume,
            "clock": self.clock,
            "layout_indicator": self.layout_indicator
        }

        # Build layout boxes
        box_left = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        box_center = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        box_right = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        
        box_left.get_style_context().add_class("taskbar-group")

        def pack_widgets(box, mod_names, expand_center=False):
            for i, mod in enumerate(mod_names):
                if mod == "separator":
                    w = Separator(config=widgets_config.get("separator", {}))
                    box.pack_start(w, False, False, 0)
                    continue

                if mod == "spacer":
                    w = Spacer(config=widgets_config.get("spacer", {}))
                    box.pack_start(w, False, False, 0)
                    continue

                if mod in widgets_map:
                    w = widgets_map[mod]
                    if expand_center and mod == "windows":
                        box.pack_start(w, True, True, 0)
                    else:
                        box.pack_start(w, False, False, 0)
                else:
                    print(f"Unknown module in config: {mod}")

        pack_widgets(box_left, bar_config.get("left", []))
        pack_widgets(box_center, bar_config.get("center", []), expand_center=True)
        pack_widgets(box_right, bar_config.get("right", []))

        wrap_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        wrap_box.pack_start(box_left, False, False, 0)
        wrap_box.pack_start(box_center, True, True, 0)

        main.pack_start(wrap_box, True, True, 0)
        main.pack_end(box_right, False, False, 0)

        self.add(main)
        self.show_all()

    def update_clock(self):
        fmt = self.clock_config.get("format", "%d/%m/%Y (%a) | %H:%M")
        self.clock.set_text(time.strftime(fmt))
        return True


# ============================================================
# CSS
# ============================================================

css_provider = None

def load_css():
    global css_provider
    css_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "style.css")
    
    if css_provider is None:
        css_provider = Gtk.CssProvider()
        screen = Gdk.Screen.get_default()
        Gtk.StyleContext.add_provider_for_screen(
            screen, css_provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

    try:
        css_provider.load_from_path(css_path)
    except Exception as e:
        print(f"Failed to load CSS: {e}")


# ============================================================
# Run
# ============================================================

if __name__ == "__main__":
    try:
        load_css()
        
        # Improve font rendering
        settings = Gtk.Settings.get_default()
        settings.set_property("gtk-xft-antialias", 1)
        settings.set_property("gtk-xft-hinting", 1)
        settings.set_property("gtk-xft-hintstyle", "hintslight")
        settings.set_property("gtk-xft-rgba", "rgb")
        
        wm_monitors = []
        if IS_MANGO:
            wm_monitors = mango_get_monitors()
        elif IS_SWAY:
            wm_monitors = sway_get_monitors()
        else:
            try:
                wm_monitors = json.loads(hypr_request("j/monitors"))
            except Exception as e:
                print(f"Could not connect to Hyprland: {e}")
                wm_monitors = []
            
        display = Gdk.Display.get_default()
        n_monitors = display.get_n_monitors()

        spawned = 0
        for i in range(n_monitors):
            gdk_monitor = display.get_monitor(i)
            geom = gdk_monitor.get_geometry()
            scale = gdk_monitor.get_scale_factor()
            
            # Match Gdk monitor to WM monitor by position (x, y)
            matched_name = None
            for hm in wm_monitors:
                # Fuzzy match because different WMs/compositors might report slightly diff coords
                # or GDK might report physical vs logical differently.
                dx = abs(hm["x"] - geom.x)
                dy = abs(hm["y"] - geom.y)
                
                if dx < 100 and dy < 100: # allow 100px tolerance
                    matched_name = hm["name"]
                    break
            
            # If we fall back to not matching, just use the first one or similar?
            # Or assume 1-1 mapping if counts match.
            # For now, stick to logic.
            
            if matched_name:
                Bar(matched_name, gdk_monitor)
                spawned += 1
            else:
                print(f"Could not match Gdk monitor at {geom.x},{geom.y} to WM monitor")
                # Fallback: if single monitor, valid.
                if n_monitors == 1 and len(wm_monitors) == 1:
                     Bar(wm_monitors[0]["name"], gdk_monitor)
                     spawned += 1
        
        if spawned > 0:
            Gtk.main()
        else:
            print("No bars spawned.")

    except Exception as e:
        print(f"Critical error starting bar: {e}")
