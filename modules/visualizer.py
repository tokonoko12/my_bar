import os
import threading
import subprocess
from gi.repository import Gtk, GLib

class Visualizer(Gtk.Label):
    def __init__(self, config=None):
        super().__init__()
        self.config = config or {}
        self.chars = ["▂", "▃", "▄", "▅", "▆", "▇", "█"]
        
        # Start cava in thread
        self.thread = threading.Thread(target=self._run_cava, daemon=True)
        self.thread.start()
        
    def _run_cava(self):
        try:
            config_path = self.__set_cava_config__()
            
            process = subprocess.Popen(
                ["cava", "-p", config_path],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                bufsize=1
            )
            
            last_text = None
            for line in process.stdout:
                line = line.strip().replace(';', '')
                if not line: continue
                bar_str = ""
                for char in line:
                    try:
                        val = int(char)
                        if val < 0: val = 0
                        if val >= len(self.chars): val = len(self.chars) - 1
                        bar_str += self.chars[val]
                    except:
                        pass
                
                if bar_str != last_text:
                    last_text = bar_str
                    GLib.idle_add(self.update_label, bar_str)
                
        except Exception as e:
            print(f"Cava error: {e}")

    def __set_cava_config__(self):
        cava_config_path = "/tmp/bar_visualizer_cava_config.conf"
        with open(cava_config_path, "w") as f:
            f.write(self.__cava_config__())
        return cava_config_path

    def __cava_config__(self):
        fps = self.config.get("framerate", 20)
        bars = self.config.get("bars", 8)
        return f"""
        [general]
        framerate = {fps}
        bars = {bars}

        [output]
        method = raw
        raw_target = /dev/stdout
        data_format = ascii
        ascii_max_range = 7
        bit_format = 8bit
        """

    def update_label(self, text):
        if not text or not text.strip():
            if self.get_visible():
                self.hide()
            self.set_text("")
            return False
            
        if not self.get_visible():
            self.show()
            
        self.set_text(text)
        return False
