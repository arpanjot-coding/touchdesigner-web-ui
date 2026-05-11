import json
import os

class WebUIPanelExt:
    """
    WebUI_Panel Extension
    This extension sits on the Container COMP housing the Web Render TOP.
    It reads content.json for a specific page and dynamically updates it.
    """
    def __init__(self, ownerComp):
        self.ownerComp = ownerComp
        print("WebUI_Panel Initialized")

    def GetPageJsonPath(self):
        """Returns the path to the current page's content.json"""
        # Assumes the Master COMP is linked via a parameter or parent hierarchy
        # and this COMP has a 'Selectpage' dropdown parameter
        master_comp = op(self.ownerComp.par.Mastercomp) # e.g. pointing to WebUI_Master
        if not master_comp:
            return None
            
        project_path = master_comp.par.Projectpath.eval()
        current_page = self.ownerComp.par.Selectpage.eval()
        
        return os.path.join(project_path, 'pages', current_page, 'content.json')

    def UpdateContent(self, dict_key, new_value):
        """
        Call this when a TouchDesigner Custom Parameter changes.
        dict_key could be 'main_title' or 'spinSpeed'.
        """
        json_path = self.GetPageJsonPath()
        if not json_path or not os.path.exists(json_path):
            return

        # 1. Read existing data
        with open(json_path, 'r') as f:
            data = json.load(f)

        # 2. Find the key and update it
        if dict_key in data.get("content", {}):
            data["content"][dict_key] = new_value
            # Real-time Web Update
            js_command = f"window.TDUI.setContent({{'{dict_key}': '{new_value}'}})"
            op('webrender1').executeJavaScript(js_command)
            
        elif dict_key in data.get("animations", {}):
            data["animations"][dict_key] = new_value
            # Real-time Web Update
            js_command = f"window.TDUI.setAnimations({{'{dict_key}': '{new_value}'}})"
            op('webrender1').executeJavaScript(js_command)

        # 3. Write persistence back to disk
        with open(json_path, 'w') as f:
            json.dump(data, f, indent=4)

    def OnCefQuery(self, request):
        """
        Handles callbacks from the Web Render TOP's Web Client DAT.
        """
        if request.startswith("schema:"):
            schema_json = request.split("schema:")[1]
            schema_dict = json.loads(schema_json)
            print(f"Received Schema from Web: {schema_dict}")
            # You can use this dictionary to dynamically create Custom Parameters!
            
        elif request.startswith("navigating:"):
            target_page_url = request.split("navigating:")[1]
            print(f"User clicked to navigate to: {target_page_url}")
            # Extract folder name and update the Selectpage parameter so TD stays in sync!
