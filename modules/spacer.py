from gi.repository import Gtk

class Spacer(Gtk.Box):
    def __init__(self, config=None):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL)
        self.config = config or {}
        width = self.config.get("width", 10)
        self.set_size_request(width, -1)
        self.get_style_context().add_class("spacer")
