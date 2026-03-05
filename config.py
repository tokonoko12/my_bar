import os
import yaml

DEFAULT_CONFIG_PATH = os.path.expanduser("~/.config/mybar/config.yml")
LOCAL_CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.yml")

DEFAULT_LAYOUT = {
    "left": ["workspaces"],
    "center": ["windows"],
    "right": ["mpris", "visualizer", "connectivity", "volume", "clock"]
}

def load_config():
    config_path = DEFAULT_CONFIG_PATH
    if not os.path.exists(config_path):
        if os.path.exists(LOCAL_CONFIG_PATH):
            config_path = LOCAL_CONFIG_PATH
        else:
            return {"bar": DEFAULT_LAYOUT, "widgets": {}}

    try:
        with open(config_path, "r") as f:
            config = yaml.safe_load(f)
            return config if config else {"bar": DEFAULT_LAYOUT, "widgets": {}}
    except Exception as e:
        print(f"Error loading config at {config_path}: {e}")
        return {"bar": DEFAULT_LAYOUT, "widgets": {}}
