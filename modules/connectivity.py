from gi.repository import Gtk, Gdk, GLib
import subprocess
import threading
import dbus
class Connectivity(Gtk.Box):
    def __init__(self, config=None):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.config = config or {}
        self.updating = False
        self.devices = []
        
        # Network Label
        self.net_lbl = Gtk.Label()
        self.net_lbl.get_style_context().add_class("connectivity-module")
        self.pack_start(self.net_lbl, False, False, 0)
        
        # Bluetooth Container
        self.bt_event = Gtk.EventBox()
        self.bt_event.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.bt_event.connect("button-press-event", self.on_bt_click)
        self.bt_event.connect("enter-notify-event", self.on_enter)
        self.bt_event.connect("leave-notify-event", self.on_leave)
        self.bt_event.set_above_child(True)
        
        self.bt_lbl = Gtk.Label()
        self.bt_lbl.get_style_context().add_class("connectivity-module")
        self.bt_event.add(self.bt_lbl)
        self.pack_start(self.bt_event, False, False, 0)

        self.refresh()
        GLib.timeout_add_seconds(15, self.refresh)

    def on_enter(self, widget, event):
        window = widget.get_window()
        if window:
            window.set_cursor(Gdk.Cursor(Gdk.CursorType.HAND2))

    def on_leave(self, widget, event):
        window = widget.get_window()
        if window:
            window.set_cursor(None)

    def refresh(self):
        if not self.updating:
            self.updating = True
            threading.Thread(target=self.fetch_info, daemon=True).start()
        return True

    def fetch_info(self):
        # 1. Network
        net_icon = self.config.get("disconnected_icon", " ")
        try:
            res = subprocess.check_output(
                ["nmcli", "-t", "-f", "TYPE,NAME", "connection", "show", "--active"],
                stderr=subprocess.DEVNULL
            ).decode().strip()
            
            if res:
                lines = res.split('\n')
                for line in lines:
                    if ":" not in line: continue
                    ntype, name = line.split(":", 1)
                    if "wireless" in ntype:
                        net_icon = self.config.get("wifi_icon", " ")
                        break
                    elif "ethernet" in ntype:
                        net_icon = self.config.get("ethernet_icon", " ")
                        break
        except:
            net_icon = self.config.get("disconnected_icon", " ")
        
        # 2. Bluetooth
        bt_icon = ""
        devices = []
        is_powered = False
        has_connected = False
        try:
            bus = dbus.SystemBus()
            manager = dbus.Interface(bus.get_object("org.bluez", "/"), "org.freedesktop.DBus.ObjectManager")
            objects = manager.GetManagedObjects()

            adapters = {}
            for path, interfaces in objects.items():
                if "org.bluez.Adapter1" in interfaces:
                    adapters[path] = interfaces["org.bluez.Adapter1"]
                if "org.bluez.Device1" in interfaces:
                    props = interfaces["org.bluez.Device1"]
                    if bool(props.get("Paired")):
                        is_device_connected = bool(props.get("Connected", False))
                        if is_device_connected:
                            has_connected = True
                        devices.append({
                            "mac": str(props.get("Address", "")),
                            "name": str(props.get("Name", "")),
                            "connected": is_device_connected
                        })

            is_powered = any(bool(props.get("Powered")) for props in adapters.values())

            if is_powered:
                bt_configured_icon = self.config.get("bt_icon", "")
                bt_icon = bt_configured_icon
        except Exception as e:
            pass

        GLib.idle_add(self.update_ui, net_icon, bt_icon, devices)

    def update_ui(self, net_icon, bt_icon, devices):
        self.net_lbl.set_text(net_icon)
        self.devices = devices
        
        if bt_icon:
            self.bt_lbl.set_text(bt_icon)
            self.bt_lbl.show()
            self.bt_event.show()
        else:
            self.bt_lbl.hide()
            self.bt_event.hide()
            
        self.updating = False

    def _get_paired_devices_blocking(self):
        # Implementation is now merged tightly inside fetch_info via dbus.
        # Keeping function just in case it was referenced elsewhere, but returning empty.
        # Actually it's unused outside fetch_info.
        return []

    def toggle_device(self, widget, mac, is_connected):
        action = "disconnect" if is_connected else "connect"
        
        def run_toggle():
            try:
                subprocess.run(["bluetoothctl", action, mac])
            except:
                pass
            # Give it a second then refresh icon
            GLib.idle_add(lambda: GLib.timeout_add(1000, lambda: self.refresh() and False))
            
        threading.Thread(target=run_toggle, daemon=True).start()

    def on_bt_click(self, widget, event):
        if event.button == 1: # Left click
            try:
                subprocess.Popen(["blueman-manager"])
            except:
                pass
        elif event.button == 3: # Right click
            self.show_device_menu(widget)

    def show_device_menu(self, widget):
        devices = self.devices
        if not devices:
            return

        menu = Gtk.Menu()
        
        for dev in devices:
            name = dev["name"]
            is_conn = dev["connected"]
            
            # Show active status via checkmark
            item = Gtk.CheckMenuItem(label=name)
            item.set_active(is_conn)
            item.connect("activate", self.toggle_device, dev["mac"], is_conn)
            menu.append(item)
        
        menu.show_all()
        menu.popup_at_widget(widget, Gdk.Gravity.SOUTH, Gdk.Gravity.NORTH, None)
