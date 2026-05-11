import json
import os

class WebUIMasterExt:
    """
    WebUI_Master Extension
    This extension sits on the Master COMP and manages the core/master.json file.
    """
    def __init__(self, ownerComp):
        self.ownerComp = ownerComp
        print("WebUI_Master Initialized")

    def GetMasterJsonPath(self):
        """Returns the absolute path to core/master.json based on the Project Path parameter."""
        project_path = self.ownerComp.par.Projectpath.eval()
        if not project_path:
            return None
        return os.path.join(project_path, 'core', 'master.json')

    def UpdateGlobalSettings(self):
        """
        Reads Custom Parameters from this COMP, updates master.json, 
        and optionally sends an executeJavaScript command to all linked Web Render TOPs.
        """
        master_path = self.GetMasterJsonPath()
        if not master_path or not os.path.exists(master_path):
            print("Warning: master.json not found.")
            return

        # 1. Read existing data so we don't overwrite the theme colors
        try:
            with open(master_path, 'r') as f:
                data = json.load(f)
        except Exception as e:
            print(f"Error reading master.json: {e}")
            return

        # 2. Update with TouchDesigner Parameters
        # Assuming you created Custom Parameters like 'Showcursor' and 'Cursorcolor'
        if hasattr(self.ownerComp.par, 'Showcursor'):
            data.setdefault("cursor", {})["enabled"] = self.ownerComp.par.Showcursor.eval()
            
        if hasattr(self.ownerComp.par, 'Showscrollbar'):
            data.setdefault("scrollbar", {})["enabled"] = self.ownerComp.par.Showscrollbar.eval()

        # 3. Write back to disk
        try:
            with open(master_path, 'w') as f:
                json.dump(data, f, indent=4)
            print("Successfully updated master.json")
        except Exception as e:
            print(f"Error writing master.json: {e}")

        # 4. (Optional) Real-time update
        # If you have a Web Render TOP inside a panel COMP connected to this, 
        # you can loop through them and send the JSON via Javascript:
        # json_string = json.dumps(data)
        # op('my_web_render').executeJavaScript(f"window.TDUI.applyGlobalSettings({json_string})")
