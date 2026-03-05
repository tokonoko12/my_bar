import time
from pywayland.client import Display
from utils.protocols.wayland import WlOutput
# Import generated protocol
from utils.protocols.wlr_foreign_toplevel_management_unstable_v1 import ZwlrForeignToplevelManagerV1

class WindowCollector:
    def __init__(self):
        self.display = Display()
        self.display.connect()
        self.registry = self.display.get_registry()
        self.registry.dispatcher["global"] = self.registry_global
        
        self.manager = None
        self.outputs = {} # id -> {obj: WlOutput, name: str}
        self.windows = {} # handle -> dict
        
        # Initial roundtrip to get globals
        self.display.roundtrip()
        
        # Roundtrip to bind handles
        self.display.roundtrip()

    def registry_global(self, registry, id, interface, version):
        if interface == "wl_output":
            # Bind version 2 for name event support
            out = registry.bind(id, WlOutput, min(version, 4))
            out.dispatcher["name"] = self.output_name
            self.outputs[id] = {"obj": out, "name": f"Output-{id}"}
        elif interface == "zwlr_foreign_toplevel_manager_v1":
             self.manager = registry.bind(id, ZwlrForeignToplevelManagerV1, 1) # Force version 1
             self.manager.dispatcher["toplevel"] = self.handle_toplevel

    def output_name(self, output, name):
         found = False
         for data in self.outputs.values():
              if data["obj"] == output:
                   data["name"] = name
                   found = True
                   break
         if not found:
             pass # Removed debug print

    def handle_toplevel(self, manager, handle):
         win_data = {"title": "", "class": "", "active": False, "outputs": set()}
         self.windows[handle] = win_data
         
         handle.dispatcher["title"] = self.handle_title
         handle.dispatcher["app_id"] = self.handle_appid
         handle.dispatcher["state"] = self.handle_state
         handle.dispatcher["output_enter"] = self.handle_enter
         handle.dispatcher["output_leave"] = self.handle_leave
         handle.dispatcher["closed"] = self.handle_closed

    def handle_title(self, handle, title):
        if handle in self.windows:
            self.windows[handle]["title"] = title

    def handle_appid(self, handle, app_id):
        if handle in self.windows:
            self.windows[handle]["class"] = app_id

    def handle_state(self, handle, state):
        # Handle state...
        from utils.protocols.wlr_foreign_toplevel_management_unstable_v1 import ZwlrForeignToplevelHandleV1
        # state is iterator of int in new pywayland? Or list.
        # Check carefully. checking presence.
        try:
             # Just iterate and check values
             vals = list(state)
             # activated value is 2 (from typical protocol XML, checking header/source ideally)
             # But lets use the enum value if possible
             act_val = ZwlrForeignToplevelHandleV1.state.activated
             is_active = act_val in vals
             
             if handle in self.windows:
                 self.windows[handle]["active"] = is_active
        except:
             pass

    def handle_enter(self, handle, output):
        if handle in self.windows:
            self.windows[handle]["outputs"].add(output)

    def handle_leave(self, handle, output):
        if handle in self.windows and output in self.windows[handle]["outputs"]:
            self.windows[handle]["outputs"].remove(output)

    def handle_closed(self, handle):
        if handle in self.windows:
            del self.windows[handle]

    def get_windows(self):
        # Process events to populate data
        # We need at least 2 roundtrips usually
        self.display.roundtrip()
        self.display.roundtrip()
        
        results = []
        for w in self.windows.values():
             w_outputs = []
             for out_obj in w["outputs"]:
                  found = False
                  for data in self.outputs.values():
                       if data["obj"] == out_obj:
                            w_outputs.append(data["name"])
                            found = True
                            break
                  if not found:
                      w_outputs.append("UNKNOWN_OUTPUT")
             
             results.append({
                 "title": w["title"],
                 "class": w["class"],
                 "active": w["active"],
                 "outputs": w_outputs
             })
        self.display.disconnect()
        return results

def get_windows_for_monitor(monitor_name):
    try:
        collector = WindowCollector()
        all_windows = collector.get_windows()
        # Filter
        filtered = [w for w in all_windows if monitor_name in w["outputs"]]
        return filtered
    except Exception as e:
        print(f"Wayland client error: {e}")
        return []

if __name__ == "__main__":
    # print("Fetching windows for all monitors...")
    # Modified to print all for debug
    try:
        collector = WindowCollector()
        wins = collector.get_windows()
        # print(f"Found {len(wins)} windows:")
        for w in wins:
            print(f"- {w['title']} ({w['class']}) on {w['outputs']} [Active: {w['active']}]")
    except Exception as e:
        print(f"Test failed: {e}")
