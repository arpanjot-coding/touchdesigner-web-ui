"""
============================================================================
TouchDesigner Web UI Plugin - Bootstrap Extension (bootstrap_ext.py)
============================================================================
Drop this extension onto a Container COMP to create the "CEO" bootstrapper.
This script scans the /pages/ directory and auto-builds the entire 
TouchDesigner network (master COMP, panel COMPs, and startup script).

REQUIRED CUSTOM PARAMETERS ON THIS COMP:
  - Projectpath  (Str)   : Root path of the WEB Template project folder
  - Build        (Pulse) : Scans and builds the network
  - Rebuild      (Pulse) : Destroys existing COMPs and builds fresh
  - Status       (Str)   : Read-only status message
============================================================================
"""

import os
import td

class WebUIBootstrapExt:

    def __init__(self, ownerComp):
        self.ownerComp = ownerComp
        print("[WebUI Bootstrap] Extension initialized.")

    def _updateStatus(self, msg):
        try:
            if hasattr(self.ownerComp.par, 'Status'):
                self.ownerComp.par.Status = msg
            print(f"[WebUI Bootstrap] {msg}")
        except Exception:
            pass

    def _scanPages(self, project_path):
        """Scans the /pages/ directory and returns a list of valid page folders."""
        pages_dir = os.path.join(project_path, 'pages')
        if not os.path.exists(pages_dir) or not os.path.isdir(pages_dir):
            return []

        page_folders = []
        for f in os.listdir(pages_dir):
            full_path = os.path.join(pages_dir, f)
            if os.path.isdir(full_path):
                if os.path.exists(os.path.join(full_path, 'index.html')):
                    page_folders.append(f)
        return page_folders

    def Build(self):
        """Main entry point: Scans pages and builds the network."""
        if not hasattr(self.ownerComp.par, 'Projectpath'):
            self._updateStatus("Error: Missing 'Projectpath' parameter.")
            return

        project_path = self.ownerComp.par.Projectpath.eval()
        if not project_path:
            self._updateStatus("Error: Projectpath is empty.")
            return

        pages = self._scanPages(project_path)
        if not pages:
            self._updateStatus(f"Error: No pages found in {os.path.join(project_path, 'pages')}")
            return

        self._updateStatus(f"Found {len(pages)} pages. Starting build...")

        # 1. Create Master COMP
        self._createMasterComp(project_path)

        # 2. Create Panel COMPs for each page
        for page in pages:
            self._createPanelComp(project_path, page)

        # 3. Create Startup DAT
        self._createStartupDAT()

        self._updateStatus(f"Success! Built master and {len(pages)} panels.")

    def Rebuild(self):
        """Destroys existing auto-created ops and runs Build()."""
        parent_comp = self.ownerComp.parent()
        
        # Destroy master
        master = parent_comp.op('web_UI')
        if master:
            master.destroy()

        # Destroy panels
        project_path = self.ownerComp.par.Projectpath.eval()
        if project_path:
            pages = self._scanPages(project_path)
            for page in pages:
                panel = parent_comp.op(f'web_{page}')
                if panel:
                    panel.destroy()

        # Destroy startup DAT
        startup = parent_comp.op('execute1')
        if startup:
            startup.destroy()

        # Re-run build
        self.Build()

    def _createMasterComp(self, project_path):
        """Creates the web_UI master COMP if it doesn't exist."""
        parent_comp = self.ownerComp.parent()
        master = parent_comp.op('web_UI')

        if not master:
            master = parent_comp.create(td.containerCOMP, 'web_UI')
            master.nodeX = self.ownerComp.nodeX + 300
            master.nodeY = self.ownerComp.nodeY + 200

            # Set Extension
            master.par.extension1 = "mod.master_ext.WebUIMasterExt(me)"
            master.par.promoteextension1 = True
            
            # Create Projectpath parameter
            page = master.appendCustomPage('Settings')
            p = page.appendStr('Projectpath', label='Projectpath')[0]
            p.val = project_path

            # Init Extension
            master.initExtensions()
            print("[WebUI Bootstrap] Created master COMP: web_UI")
        else:
            print("[WebUI Bootstrap] Master COMP 'web_UI' already exists. Skipping creation.")

    def _createPanelComp(self, project_path, page_name):
        """Creates a panel COMP for the given page if it doesn't exist."""
        parent_comp = self.ownerComp.parent()
        panel_name = f'web_{page_name}'
        panel = parent_comp.op(panel_name)

        if not panel:
            panel = parent_comp.create(td.containerCOMP, panel_name)
            
            # Position them dynamically
            existing_panels = [c for c in parent_comp.children if c.name.startswith('web_') and c.name != 'web_UI']
            panel.nodeX = self.ownerComp.nodeX + 300
            panel.nodeY = self.ownerComp.nodeY - (len(existing_panels) * 200)

            # Create Web Render TOP
            webtop = panel.create(td.webRenderTOP, 'web_page_path')
            # Expression for the URL
            webtop.par.file.expr = 'f"file://{parent().par.Projectpath}/pages/{parent().par.Selectpage}/index.html"'

            # Set Extension
            panel.par.extension1 = "mod.panel_ext.WebUIPanelExt(me)"
            panel.par.promoteextension1 = True

            # Create Custom Parameters
            cpage = panel.appendCustomPage('Settings')
            p1 = cpage.appendStr('Projectpath', label='Projectpath')[0]
            p2 = cpage.appendStr('Selectpage', label='Selectpage')[0]
            p3 = cpage.appendStr('Webrendertop', label='Webrendertop')[0]
            
            p1.val = project_path
            p2.val = page_name
            p3.val = 'web_page_path'

            # Init Extension (this triggers its Setup())
            panel.initExtensions()
            print(f"[WebUI Bootstrap] Created panel COMP: {panel_name}")
        else:
            print(f"[WebUI Bootstrap] Panel COMP '{panel_name}' already exists. Skipping creation.")

    def _createStartupDAT(self):
        """Creates the execute1 startup DAT."""
        parent_comp = self.ownerComp.parent()
        startup = parent_comp.op('execute1')

        if not startup:
            startup = parent_comp.create(td.executeDAT, 'execute1')
            startup.nodeX = self.ownerComp.nodeX + 600
            startup.nodeY = self.ownerComp.nodeY
            
            code = (
                "def onStart():\n"
                "    '''Registers all Web Render TOPs with the master on startup.'''\n"
                "    master = op('web_UI')\n"
                "    if not master or not hasattr(master.ext, 'WebUIMasterExt'):\n"
                "        print('[WebUI Startup] Master extension not ready.')\n"
                "        return\n\n"
                "    master.ext.WebUIMasterExt.BuildParameters()\n\n"
                "    # Find all panels and register them\n"
                "    for comp in parent().findChildren(type=containerCOMP, depth=1):\n"
                "        if comp.name.startswith('web_') and comp.name != 'web_UI':\n"
                "            webtop_name = comp.par.Webrendertop.eval() if hasattr(comp.par, 'Webrendertop') else None\n"
                "            if webtop_name:\n"
                "                webtop = comp.op(webtop_name)\n"
                "                if webtop:\n"
                "                    master.ext.WebUIMasterExt.RegisterWebRenderTop(webtop.path)\n\n"
                "    master.ext.WebUIMasterExt.PushAllToWeb()\n"
                "    print('[WebUI Startup] Initialization complete.')\n"
            )
            startup.text = code
            startup.par.start = True
            print("[WebUI Bootstrap] Created execute1 startup DAT.")
        else:
            print("[WebUI Bootstrap] execute1 DAT already exists. Skipping creation.")
