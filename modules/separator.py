from gi.repository import Gtk

class Separator(Gtk.Label):
    def __init__(self, config=None):
        super().__init__()
        self.config = config or {}
        text = self.config.get("text", " | ")
        self.set_label(text)
        self.get_style_context().add_class("separator")
