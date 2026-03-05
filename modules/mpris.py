import subprocess
import threading
import gi
gi.require_version('Playerctl', '2.0')
from gi.repository import Gtk, Gdk, GLib, Playerctl
class MPRIS(Gtk.Overlay):
    def __init__(self, config=None):
        super().__init__()
        self.config = config or {}
        self.selected_player = None
        self.default_icon = self.config.get("default_icon", "multimedia-player")
        self.current_meta = ""
        self.marquee_idx = 0
        self.max_width = self.config.get("max_width", 30)
        self.scroll_separator = self.config.get("scroll_separator", "   |   ")
        
        self.main_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.main_box.set_margin_start(4)
        self.main_box.set_margin_end(4)
        self.add(self.main_box)
        
        # Container for player icons
        self.icons_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        self.icons_box.get_style_context().add_class("player-icons-container")
        self.main_box.pack_start(self.icons_box, False, False, 0)

        # Meta Label (Clickable)
        self.detail_btn = Gtk.EventBox()
        self.detail_btn.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.detail_btn.connect("button-press-event", self.on_title_click)
        self.detail_btn.connect("enter-notify-event", self.on_enter)
        self.detail_btn.connect("leave-notify-event", self.on_leave)
        
        self.detail_lbl = Gtk.Label()
        self.detail_lbl.set_valign(Gtk.Align.CENTER)
        self.detail_lbl.set_margin_start(2)
        self.detail_lbl.set_margin_end(2)
        self.detail_btn.add(self.detail_lbl)
        self.main_box.pack_start(self.detail_btn, False, False, 0)

        # Controls Container
        self.controls_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.main_box.pack_start(self.controls_box, False, False, 0)

        # 1. Previous Button
        self.btn_prev = Gtk.EventBox()
        self.lbl_prev = Gtk.Label(label="")
        self.lbl_prev.get_style_context().add_class("control-icon")
        self.btn_prev.add(self.lbl_prev)
        self.btn_prev.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.btn_prev.connect("button-press-event", self.on_prev)
        self.setup_hover(self.btn_prev)
        self.controls_box.pack_start(self.btn_prev, False, False, 0)

        # 2. Play/Pause Button
        self.btn_play = Gtk.EventBox()
        self.lbl_play = Gtk.Label(label="")
        self.lbl_play.get_style_context().add_class("control-icon")
        self.lbl_play.get_style_context().add_class("status-icon") # Keep status color
        self.btn_play.add(self.lbl_play)
        self.btn_play.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.btn_play.connect("button-press-event", self.on_play_pause)
        self.setup_hover(self.btn_play)
        self.controls_box.pack_start(self.btn_play, False, False, 0)

        # 3. Next Button
        self.btn_next = Gtk.EventBox()
        self.lbl_next = Gtk.Label(label="")
        self.lbl_next.get_style_context().add_class("control-icon")
        self.btn_next.add(self.lbl_next)
        self.btn_next.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.btn_next.connect("button-press-event", self.on_next)
        self.setup_hover(self.btn_next)
        self.controls_box.pack_start(self.btn_next, False, False, 0)

        # Playerctl setup
        self.manager = Playerctl.PlayerManager()
        self.players = {}
        
        self.manager.connect("name-appeared", self.on_name_appeared)
        self.manager.connect("name-vanished", self.on_name_vanished)

        for name in self.manager.props.player_names:
            self.init_player(name)

        if not self.selected_player and self.players:
            self.selected_player = list(self.players.keys())[0]

        self.update_ui_state()
        GLib.timeout_add(1000, self.update_marquee)

    def setup_hover(self, ebox):
        ebox.connect("enter-notify-event", self.on_enter)
        ebox.connect("leave-notify-event", self.on_leave)

    def init_player(self, name):
        pname = name.name
        player = Playerctl.Player.new_from_name(name)
        player.connect("playback-status", self.on_playback_status)
        player.connect("metadata", self.on_metadata)
        self.manager.manage_player(player)
        self.players[pname] = player

        if not self.selected_player:
            self.selected_player = pname
        self.update_ui_state()

    def on_name_appeared(self, manager, name):
        self.init_player(name)

    def on_name_vanished(self, manager, name):
        pname = name.name
        if pname in self.players:
            del self.players[pname]
            
        if self.selected_player == pname:
            if self.players:
                self.selected_player = list(self.players.keys())[0]
            else:
                self.selected_player = None
                
        self.update_ui_state()

    def on_playback_status(self, player, status):
        self.update_ui_state()

    def on_metadata(self, player, metadata):
        self.update_ui_state()

    def update_ui_state(self):
        GLib.idle_add(self._update_ui_internal)

    def _update_ui_internal(self):
        try:
            # Clear existing icons
            for child in self.icons_box.get_children():
                self.icons_box.remove(child)
            
            player_names = list(self.players.keys())
            if not player_names:
                if self.get_visible(): self.hide()
                self.selected_player = None
                return
            
            if not self.get_visible(): self.show()

            if not self.selected_player or self.selected_player not in player_names:
                self.selected_player = player_names[0]

            # Render icons
            icon_theme = Gtk.IconTheme.get_default()
            
            for p in player_names:
                p_clean = p.split('.')[0].lower()
                
                icon_name = p_clean
                if not icon_theme.has_icon(icon_name):
                    if "chrome" in p_clean: icon_name = "google-chrome"
                    elif "mpv" in p_clean: icon_name = "mpv"
                    else: icon_name = self.default_icon
                
                if not icon_theme.has_icon(icon_name):
                    icon_name = self.default_icon

                img = Gtk.Image.new_from_icon_name(icon_name, Gtk.IconSize.MENU)
                img.set_pixel_size(15)
                
                eb = Gtk.EventBox()
                eb.add(img)
                eb.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
                eb.connect("button-press-event", self.on_select_player, p)
                eb.connect("enter-notify-event", self.on_enter)
                eb.connect("leave-notify-event", self.on_leave)
                
                ctx = eb.get_style_context()
                ctx.add_class("player-icon")
                if p == self.selected_player:
                    ctx.add_class("active-player")
                else:
                    ctx.add_class("inactive-player")
                
                self.icons_box.pack_start(eb, False, False, 0)

            self.icons_box.show_all()

            if self.selected_player:
                player = self.players[self.selected_player]
                artist = player.get_artist() or ""
                title = player.get_title() or ""
                meta = f"{artist} - {title}" if artist and title else title or ""
                
                if meta != self.current_meta:
                     self.current_meta = meta
                     self.marquee_idx = 0
                
                status = player.props.playback_status
                state_icon = "" if status == Playerctl.PlaybackStatus.PLAYING else ""
                self.lbl_play.set_text(state_icon)
            else:
                self.lbl_play.set_text("")
                self.current_meta = ""
                self.detail_lbl.set_text("")
                
        except Exception as e:
             pass

    def update_marquee(self):
        if not self.current_meta:
            self.detail_lbl.set_text("")
            return True

        if len(self.current_meta) <= self.max_width:
            self.detail_lbl.set_text(self.current_meta)
            self.marquee_idx = 0
            return True

        # Marquee logic
        display_text = f"{self.current_meta}{self.scroll_separator}{self.current_meta}"
        end_idx = self.marquee_idx + self.max_width
        
        # Determine the slice
        if end_idx <= len(display_text):
            current_slice = display_text[self.marquee_idx : end_idx]
        else:
            # Should not happen if we reset correctly, but fail-safe
            current_slice = display_text[0:self.max_width]
            self.marquee_idx = 0
            
        self.detail_lbl.set_text(current_slice)
        
        self.marquee_idx += 1
        
        # Reset when we've scrolled past the first instance + separator
        # use len(self.current_meta) + len(self.scroll_separator)
        if self.marquee_idx >= len(self.current_meta) + len(self.scroll_separator):
             self.marquee_idx = 0
             
        return True

    def on_select_player(self, widget, event, player):
        self.selected_player = player
        self.update_ui_state()
        
    def on_prev(self, widget, event):
        if self.selected_player and self.selected_player in self.players:
            self.players[self.selected_player].previous()

    def on_play_pause(self, widget, event):
        if self.selected_player and self.selected_player in self.players:
            self.players[self.selected_player].play_pause()

    def on_next(self, widget, event):
        if self.selected_player and self.selected_player in self.players:
            self.players[self.selected_player].next()
    
    def on_enter(self, widget, event):
        # print("DEBUG: Enter event on overlay container")
        window = widget.get_window()
        if window:
            window.set_cursor(Gdk.Cursor(Gdk.CursorType.HAND2))

    def on_leave(self, widget, event):
        window = widget.get_window()
        if window:
            window.set_cursor(None)

    # Sink selection logic (Per-App)
    def on_title_click(self, widget, event):
        if event.button == 3: # Right click
            if self.selected_player:
                self.show_player_sink_menu(widget, event, self.selected_player)

    def get_sinks(self):
        try:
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
            return []

    def get_sink_input_for_player(self, player_name):
        # returns (sink_input_id, sink_index_it_is_on)
        try:
            output = subprocess.check_output(["pactl", "list", "sink-inputs"]).decode()
            
            blocks = output.split("Sink Input #")
            player_clean = player_name.split('.')[0].lower() # e.g. firefox
            
            for block in blocks:
                if not block.strip(): continue
                
                lines = block.split('\n')
                input_id = lines[0].strip()
                
                sink_idx = None
                content = block.lower()
                
                for line in lines:
                    if line.strip().startswith("Sink:"):
                        sink_idx = line.split(":")[1].strip()
                        break

                is_match = False
                if player_clean in content:
                    is_match = True

                # Specific overrides/fixes
                if "firefox" in player_clean and "zen" in content: is_match = True
                if "zen" in player_clean and "zen" in content: is_match = True
                if "chrome" in player_clean and ("chrome" in content or "chromium" in content): is_match = True
                
                if is_match and sink_idx:
                    return (input_id, sink_idx)
                    
            return (None, None)

        except Exception as e:
            return (None, None)

    def get_sink_name_by_idx(self, idx):
        try:
             output = subprocess.check_output(["pactl", "list", "short", "sinks"]).decode()
             for line in output.strip().split('\n'):
                parts = line.split('\t')
                if parts[0] == str(idx):
                    return parts[1]
        except:
            return None
        return None

    def move_player_sink(self, widget, sink_name, input_id):
        try:
            subprocess.run(["pactl", "move-sink-input", str(input_id), sink_name])
        except Exception as e:
            pass

    def show_player_sink_menu(self, widget, event, player_name):
        sinks = self.get_sinks()
        if not sinks:
            return

        input_id, current_sink_idx = self.get_sink_input_for_player(player_name)
        if not input_id:
            return

        current_sink_name = self.get_sink_name_by_idx(current_sink_idx)

        menu = Gtk.Menu()
        
        for sink in sinks:
            item = Gtk.CheckMenuItem(label=sink)
            item.set_active(sink == current_sink_name)
            item.set_draw_as_radio(True)
            item.connect("activate", self.move_player_sink, sink, input_id)
            menu.append(item)
        
        menu.show_all()
        menu.popup_at_widget(widget, Gdk.Gravity.SOUTH, Gdk.Gravity.NORTH, None)

