"""
============================================================================
TouchDesigner Web UI Plugin - Bootstrap Extension (bootstrap_ext.py)
============================================================================
Drop this extension onto a Container COMP to create the "CEO" bootstrapper.
This script scans the /pages/ directory and auto-builds the entire 
TouchDesigner network (master COMP, panel COMPs, and startup script).

HOW TO USE:
  1. Create a Container COMP named WebUI_Bootstrap
  2. Go inside it and create a Text DAT named bootstrap_ext
  3. Paste this code into that Text DAT
  4. On the COMP, set Extensions > Ext 1 Object:
        me.op('bootstrap_ext').module.WebUIBootstrapExt(me)
  5. Re-Init Extensions
  6. Add Custom Parameters on the COMP:
        Projectpath  (Str)   : Root path of the WEB Template project folder
        Build        (Pulse) : Scans and builds the network
        Rebuild      (Pulse) : Destroys existing COMPs and builds fresh
        Status       (Str)   : Read-only status message (auto-updated)
============================================================================
"""

import os

class WebUIBootstrapExt:

    def __init__(self, ownerComp):
        self.ownerComp = ownerComp
        print("[WebUI Bootstrap] Extension initialized.")
        run("args[0]._SetupParExec()", self, delayFrames=5, delayRef=ownerComp)
        
        # Initialize status to 0 (Idle)
        self._set_chop_status(0)
        
        # Setup the internal visual UI (runs after a short delay so nodes exist)
        run("args[0]._setup_ui_nodes()", self, delayFrames=10, delayRef=ownerComp)

    # ------------------------------------------------------------------ #
    #   INTERNAL SETUP
    # ------------------------------------------------------------------ #

    def _set_chop_status(self, status_code):
        """
        Updates a Constant CHOP to reflect current build status.
        0 = Idle, 1 = Processing, 2 = Success, 3 = Failure
        """
        try:
            # Create Constant CHOP
            status_chop = self.ownerComp.op('build_status')
            if not status_chop:
                status_chop = self.ownerComp.create(constantCHOP, 'build_status')
                status_chop.nodeX = 0
                status_chop.nodeY = -150
                status_chop.par.name0 = 'status'
                
            # Create Null CHOP to expose the final value
            null_chop = self.ownerComp.op('null_status')
            if not null_chop:
                null_chop = self.ownerComp.create(nullCHOP, 'null_status')
                null_chop.nodeX = 150
                null_chop.nodeY = -150
                null_chop.inputConnectors[0].connect(status_chop)
                
            # Clean up the old out_status node if it exists
            old_out = self.ownerComp.op('out_status')
            if old_out:
                old_out.destroy()
                
            # Set the value
            status_chop.par.value0 = status_code
        except Exception as e:
            print(f"[WebUI Bootstrap] Could not update CHOP status: {e}")

    def _setup_ui_nodes(self):
        """Creates an internal UI to display the build status on the COMP's background, and makes it clickable."""
        comp = self.ownerComp
        startY = -350
        
        states = [
            {'name': 'idle', 'text': 'Idle', 'color': (0.5, 0.5, 0.5)},
            {'name': 'processing', 'text': 'Processing', 'color': (1.0, 1.0, 0.0)},
            {'name': 'success', 'text': 'Success', 'color': (0.0, 1.0, 0.0)},
            {'name': 'failure', 'text': 'Failure', 'color': (1.0, 0.0, 0.0)}
        ]
        
        switch_inputs = []
        try:
            # Create TOPs
            for i, state in enumerate(states):
                const_name = state['name']
                const_top = comp.op(const_name)
                if not const_top:
                    const_top = comp.create(constantTOP, const_name)
                    const_top.nodeX = 0
                    const_top.nodeY = startY - (i * 150)
                    const_top.par.colorr = state['color'][0]
                    const_top.par.colorg = state['color'][1]
                    const_top.par.colorb = state['color'][2]
                    const_top.par.resolutionw = 512
                    const_top.par.resolutionh = 512
                    
                text_name = f"text{i+1}"
                text_top = comp.op(text_name)
                if not text_top:
                    text_top = comp.create(textTOP, text_name)
                    text_top.nodeX = 150
                    text_top.nodeY = startY - (i * 150)
                    text_top.inputConnectors[0].connect(const_top)
                    text_top.par.text = state['text']
                    text_top.par.fontcolorr = 0
                    text_top.par.fontcolorg = 0
                    text_top.par.fontcolorb = 0
                    text_top.par.autosize = 1 # Auto-fit
                
                switch_inputs.append(text_top)
                
            switch_top = comp.op('switch1')
            if not switch_top:
                switch_top = comp.create(switchTOP, 'switch1')
                switch_top.nodeX = 300
                switch_top.nodeY = startY - 200
                for text_top in switch_inputs:
                    switch_top.inputConnectors[len(switch_top.inputConnectors)].connect(text_top)
                switch_top.par.index.expr = "op('null_status')['status']"
                
            status_out = comp.op('status_out')
            if not status_out:
                status_out = comp.create(nullTOP, 'status_out')
                status_out.nodeX = 450
                status_out.nodeY = startY - 200
                status_out.inputConnectors[0].connect(switch_top)
                
            # Set the background TOP
            comp.par.top = './status_out'
            
            # --- CLICK DETECTION ---
            panel_chop = comp.op('panel1')
            if not panel_chop:
                panel_chop = comp.create(panelCHOP, 'panel1')
                panel_chop.nodeX = 0
                panel_chop.nodeY = startY - 650
                
            select_chop = comp.op('select1')
            if not select_chop:
                select_chop = comp.create(selectCHOP, 'select1')
                select_chop.nodeX = 150
                select_chop.nodeY = startY - 650
                select_chop.inputConnectors[0].connect(panel_chop)
                select_chop.par.channames = 'select'
                
            chop_exec = comp.op('chopexec1')
            if not chop_exec:
                chop_exec = comp.create(chopexecuteDAT, 'chopexec1')
                chop_exec.nodeX = 300
                chop_exec.nodeY = startY - 650
                chop_exec.par.chops = 'select1'
                chop_exec.par.offtoon = True
                chop_exec.par.ontooff = False
                chop_exec.par.valuechange = False
                
                code = (
                    "def onOffToOn(channel, sampleIndex, val, prev):\n"
                    "    if hasattr(parent().ext, 'WebUIBootstrapExt'):\n"
                    "        print('[WebUI Bootstrap] UI clicked. Rebuilding...')\n"
                    "        parent().ext.WebUIBootstrapExt.Rebuild()\n"
                    "    return\n"
                )
                chop_exec.text = code
                
        except Exception as e:
            print(f"[WebUI Bootstrap] Could not setup internal UI nodes: {e}")

    def _SetupParExec(self):
        """Auto-creates a Parameter Execute DAT to listen for the Build/Rebuild pulse buttons."""
        found = self.ownerComp.findChildren(type=parameterexecuteDAT, name='parexec1', depth=1)
        par_exec = found[0] if found else None

        if not par_exec:
            try:
                par_exec = self.ownerComp.create(parameterexecuteDAT, 'parexec1')
            except Exception as e:
                print(f"[WebUI Bootstrap] Could not create parexec1: {e}")
                return

        if par_exec:
            _code = (
                "def onPulse(par):\n"
                "    if hasattr(par.owner.ext, 'WebUIBootstrapExt'):\n"
                "        par.owner.ext.WebUIBootstrapExt.onPulse(par)\n"
                "    return\n"
            )
            try:
                if 'WebUIBootstrapExt' not in (par_exec.text or ''):
                    par_exec.text = _code
            except Exception:
                pass

            try:
                par_exec.par.op = self.ownerComp.path
                par_exec.par.pars = 'Build Rebuild'
                par_exec.par.pulse = True
            except Exception:
                pass

    def onPulse(self, par):
        """Routes pulse button clicks to the correct method."""
        if par.name == 'Build':
            self.Build()
        elif par.name == 'Rebuild':
            self.Rebuild()

    def _updateStatus(self, msg):
        try:
            if hasattr(self.ownerComp.par, 'Status'):
                self.ownerComp.par.Status = msg
            print(f"[WebUI Bootstrap] {msg}")
        except Exception:
            pass

    def _readScript(self, project_path, filename):
        """Reads a Python script from the td_python folder and returns its text."""
        script_path = os.path.join(project_path, 'td_python', filename)
        if not os.path.exists(script_path):
            print(f"[WebUI Bootstrap] Warning: Could not find script at {script_path}")
            return None
        try:
            with open(script_path, 'r', encoding='utf-8') as f:
                return f.read()
        except Exception as e:
            print(f"[WebUI Bootstrap] Error reading {filename}: {e}")
            return None

    def _reinitExtensions(self, comp):
        """Safely re-initializes extensions on a COMP."""
        try:
            comp.par.reinitextensions.pulse()
        except Exception:
            pass

    # ------------------------------------------------------------------ #
    #   SCANNING
    # ------------------------------------------------------------------ #

    def _scanPages(self, project_path):
        """Scans the /pages/ directory and returns a list of valid page folder names."""
        pages_dir = os.path.join(project_path, 'pages')
        if not os.path.exists(pages_dir) or not os.path.isdir(pages_dir):
            return []

        page_folders = []
        for f in os.listdir(pages_dir):
            full_path = os.path.join(pages_dir, f)
            if os.path.isdir(full_path):
                if os.path.exists(os.path.join(full_path, 'index.html')):
                    page_folders.append(f)
                    
        # Custom sort: 'start' pages first, 'end' pages last, alphabetical middle
        def sort_key(name):
            n = name.lower()
            if n.startswith('start'): return -1
            if n.startswith('end'): return 1
            return 0
            
        return sorted(page_folders, key=lambda x: (sort_key(x), x))

    # ------------------------------------------------------------------ #
    #   PUBLIC: BUILD / REBUILD
    # ------------------------------------------------------------------ #

    def Build(self):
        """Main entry point: Scans /pages/ and builds the full TD network."""
        self._set_chop_status(1)  # 1 = Processing
        self._updateStatus("Starting build...")

        try:
            if not hasattr(self.ownerComp.par, 'Projectpath'):
                raise Exception("Missing 'Projectpath' parameter.")

            project_path = self.ownerComp.par.Projectpath.eval()
            if not project_path:
                raise Exception("Projectpath is empty.")

            if not os.path.exists(project_path):
                raise Exception(f"Path not found: {project_path}")

            pages = self._scanPages(project_path)
            if not pages:
                raise Exception(f"No pages found in {os.path.join(project_path, 'pages')}")

            self._updateStatus(f"Found {len(pages)} pages: {', '.join(pages)}. Building...")

            # 1. Create Master COMP
            self._createMasterComp(project_path)

            # 2. Create Panel COMPs for each page
            for page in pages:
                self._createPanelComp(project_path, page)

            # 3. Create Startup DAT
            self._createStartupDAT()
            
            # 4. Create Transition COMP (wires TOPs + DATs, owns button logic internally)
            self._createTransitionComp(pages)

            # 5. Create Touch Chain at project1 level (mouse + keyboard)
            self._createTouchChain()

            # 6. Enable viewers on all nodes so contents are visible
            self._enableViewers()

            self._updateStatus(f"Success! Built master + {len(pages)} panels + Transition + Touch.")
            self._set_chop_status(2)  # 2 = Success
            
        except Exception as e:
            self._updateStatus(f"Error: {e}")
            self._set_chop_status(3)  # 3 = Failure

    def Rebuild(self):
        """Destroys all auto-created operators and runs Build() from scratch."""
        self._set_chop_status(1)  # 1 = Processing
        self._updateStatus("Rebuilding...")
        parent_comp = self.ownerComp.parent()

        project_path = self.ownerComp.par.Projectpath.eval()

        # Destroy master
        master = parent_comp.op('web_UI')
        if master:
            master.destroy()
            print("[WebUI Bootstrap] Destroyed web_UI")

        # Destroy panels (scan pages to know what names to look for)
        if project_path:
            pages = self._scanPages(project_path)
            for page in pages:
                panel = parent_comp.op(f'web_{page}')
                if panel:
                    panel.destroy()
                    print(f"[WebUI Bootstrap] Destroyed web_{page}")

        # Destroy startup DAT
        startup = parent_comp.op('execute1')
        if startup:
            startup.destroy()
            print("[WebUI Bootstrap] Destroyed execute1")

        # Destroy switch TOP (legacy)
        switch = parent_comp.op('Web_Output')
        if switch:
            switch.destroy()
            print("[WebUI Bootstrap] Destroyed Web_Output")

        # Destroy transition COMP
        trans = parent_comp.op('transition')
        if trans:
            trans.destroy()
            print("[WebUI Bootstrap] Destroyed transition")

        # Destroy legacy external button nodes if present from old builds
        for name in ('Last_Button_Press', 'Web_Button_Merge', 'button_execute', 'Web_Output'):
            old = parent_comp.op(name)
            if old:
                old.destroy()
                print(f"[WebUI Bootstrap] Destroyed legacy node: {name}")

        # Destroy touch chain nodes (centralised at project1 level)
        for name in ('panel_touch', 'touch_filter', 'out_touch', 'touch_exec',
                      'key_in', 'key_exec'):
            node = parent_comp.op(name)
            if node:
                node.destroy()
                print(f"[WebUI Bootstrap] Destroyed touch node: {name}")

        # Re-run build
        self.Build()

    # ------------------------------------------------------------------ #
    #   TOUCH CHAIN: Mouse + Keyboard at project1 level
    # ------------------------------------------------------------------ #

    def _createTouchChain(self):
        """
        Creates the centralised touch/keyboard chain at the project1 level.
        These nodes capture mouse and keyboard from the outermost container
        and route them to whichever Web Render TOP is currently active.

        Nodes created:
          panel_touch   — Panel CHOP (captures insideu, insidev, lselect)
          touch_filter  — Select CHOP (renames lselect → select)
          out_touch     — Null CHOP (clean named output)
          touch_exec    — CHOP Execute DAT (routes mouse to active Web Render TOP)
          key_in        — Keyboard In DAT (captures keyboard events)
          key_exec      — DAT Execute (routes keyboard to active Web Render TOP)
        """
        parent_comp = self.ownerComp.parent()
        base_x = self.ownerComp.nodeX + 1100
        base_y = self.ownerComp.nodeY

        # ── Panel CHOP: captures mouse UV + click from project1 ──
        panel_touch = parent_comp.op('panel_touch')
        if not panel_touch:
            try:
                panel_touch = parent_comp.create(panelCHOP, 'panel_touch')
                panel_touch.nodeX = base_x
                panel_touch.nodeY = base_y
                # Blank component = monitor the COMP this node lives inside (project1)
                try:
                    panel_touch.par.select = 'insideu insidev lselect'
                except Exception:
                    pass
                print("[WebUI Bootstrap] Created panel_touch (Panel CHOP)")
            except Exception as e:
                print(f"[WebUI Bootstrap] Could not create panel_touch: {e}")

        # ── Select CHOP: rename lselect → select for clean Off-to-On/On-to-Off ──
        touch_filter = parent_comp.op('touch_filter')
        if not touch_filter and panel_touch:
            try:
                touch_filter = parent_comp.create(selectCHOP, 'touch_filter')
                touch_filter.nodeX = base_x + 200
                touch_filter.nodeY = base_y
                touch_filter.inputConnectors[0].connect(panel_touch)
                try:
                    touch_filter.par.channames = 'lselect insideu insidev'
                    touch_filter.par.renameto  = 'select insideu insidev'
                except Exception:
                    pass
                print("[WebUI Bootstrap] Created touch_filter (Select CHOP)")
            except Exception as e:
                print(f"[WebUI Bootstrap] Could not create touch_filter: {e}")

        # ── Null CHOP: clean named output ──
        out_touch = parent_comp.op('out_touch')
        _upstream = touch_filter or panel_touch
        if not out_touch and _upstream:
            try:
                out_touch = parent_comp.create(nullCHOP, 'out_touch')
                out_touch.nodeX = base_x + 400
                out_touch.nodeY = base_y
                out_touch.inputConnectors[0].connect(_upstream)
                print("[WebUI Bootstrap] Created out_touch (Null CHOP)")
            except Exception as e:
                print(f"[WebUI Bootstrap] Could not create out_touch: {e}")

        # ── CHOP Execute DAT: routes mouse to active Web Render TOP ──
        touch_exec = parent_comp.op('touch_exec')
        if not touch_exec:
            try:
                touch_exec = parent_comp.create(chopexecuteDAT, 'touch_exec')
                touch_exec.nodeX = base_x + 600
                touch_exec.nodeY = base_y
                _touch_code = (
                    "# ── Centralised mouse router ──\n"
                    "# Reads transition.par.Currentpage to find the active Web Render TOP\n"
                    "# and forwards mouse events from the project1 Panel CHOP.\n"
                    "\n"
                    "def _get_web_top():\n"
                    "    trans = parent().op('transition')\n"
                    "    if not trans or not hasattr(trans.par, 'Currentpage'):\n"
                    "        return None\n"
                    "    idx = int(trans.par.Currentpage.eval())\n"
                    "    panels = sorted([\n"
                    "        c for c in parent().findChildren(type=containerCOMP, depth=1)\n"
                    "        if c.name.startswith('web_') and c.name != 'web_UI'\n"
                    "    ], key=lambda c: c.name)\n"
                    "    if 0 <= idx < len(panels):\n"
                    "        return panels[idx].op('web_page_path')\n"
                    "    return None\n"
                    "\n"
                    "def onValueChange(channel, sampleIndex, val, prev):\n"
                    "    if channel.name in ('insideu', 'insidev'):\n"
                    "        wt = _get_web_top()\n"
                    "        if wt:\n"
                    "            wt.interactMouse(op('out_touch')['insideu'][0],\n"
                    "                             op('out_touch')['insidev'][0], left=0)\n"
                    "    return\n"
                    "\n"
                    "def onOffToOn(channel, sampleIndex, val, prev):\n"
                    "    if channel.name == 'select':\n"
                    "        wt = _get_web_top()\n"
                    "        if wt:\n"
                    "            wt.interactMouse(op('out_touch')['insideu'][0],\n"
                    "                             op('out_touch')['insidev'][0], left=1)\n"
                    "    return\n"
                    "\n"
                    "def onOnToOff(channel, sampleIndex, val, prev):\n"
                    "    if channel.name == 'select':\n"
                    "        wt = _get_web_top()\n"
                    "        if wt:\n"
                    "            wt.interactMouse(op('out_touch')['insideu'][0],\n"
                    "                             op('out_touch')['insidev'][0], left=0)\n"
                    "    return\n"
                )
                touch_exec.text = _touch_code
                touch_exec.par.chop = 'out_touch'
                for _flag in ('valuechange', 'offtoon', 'ontooff'):
                    try:
                        setattr(touch_exec.par, _flag, True)
                    except Exception:
                        pass
                for _flag in ('whileon', 'whileoff'):
                    try:
                        setattr(touch_exec.par, _flag, False)
                    except Exception:
                        pass
                print("[WebUI Bootstrap] Created touch_exec (CHOP Execute DAT)")
            except Exception as e:
                print(f"[WebUI Bootstrap] Could not create touch_exec: {e}")

        # ── Keyboard In DAT: captures keyboard events ──
        key_in = parent_comp.op('key_in')
        if not key_in:
            try:
                key_in = parent_comp.create(keyboardinDAT, 'key_in')
                key_in.nodeX = base_x
                key_in.nodeY = base_y - 200
                print("[WebUI Bootstrap] Created key_in (Keyboard In DAT)")
            except Exception as e:
                print(f"[WebUI Bootstrap] Could not create key_in: {e}")

        # ── DAT Execute: routes keyboard to active Web Render TOP ──
        key_exec = parent_comp.op('key_exec')
        if not key_exec and key_in:
            try:
                key_exec = parent_comp.create(datexecuteDAT, 'key_exec')
                key_exec.nodeX = base_x + 200
                key_exec.nodeY = base_y - 200
                key_exec.par.dats = key_in.path
                try:
                    key_exec.par.tablechange = True
                except Exception:
                    pass
                _key_code = (
                    "# ── Centralised keyboard router ──\n"
                    "# Reads transition.par.Currentpage to find the active Web Render TOP\n"
                    "# and forwards keyboard events via sendKey().\n"
                    "\n"
                    "def _get_web_top():\n"
                    "    trans = parent().op('transition')\n"
                    "    if not trans or not hasattr(trans.par, 'Currentpage'):\n"
                    "        return None\n"
                    "    idx = int(trans.par.Currentpage.eval())\n"
                    "    panels = sorted([\n"
                    "        c for c in parent().findChildren(type=containerCOMP, depth=1)\n"
                    "        if c.name.startswith('web_') and c.name != 'web_UI'\n"
                    "    ], key=lambda c: c.name)\n"
                    "    if 0 <= idx < len(panels):\n"
                    "        return panels[idx].op('web_page_path')\n"
                    "    return None\n"
                    "\n"
                    "def onTableChange(dat):\n"
                    "    # Forward the most recent key event to the active Web Render TOP\n"
                    "    wt = _get_web_top()\n"
                    "    if not wt or dat.numRows < 2:\n"
                    "        return\n"
                    "    try:\n"
                    "        row = dat.numRows - 1\n"
                    "        key     = dat[row, 'key'].val if dat.cell(row, 'key') else ''\n"
                    "        char    = dat[row, 'character'].val if dat.cell(row, 'character') else ''\n"
                    "        state   = int(dat[row, 'state'].val) if dat.cell(row, 'state') else 0\n"
                    "        shift   = int(dat[row, 'shift'].val) if dat.cell(row, 'shift') else 0\n"
                    "        alt     = int(dat[row, 'alt'].val) if dat.cell(row, 'alt') else 0\n"
                    "        ctrl    = int(dat[row, 'ctrl'].val) if dat.cell(row, 'ctrl') else 0\n"
                    "        if key:\n"
                    "            wt.sendKey(key, char=char, shift=bool(shift),\n"
                    "                       alt=bool(alt), ctrl=bool(ctrl))\n"
                    "    except Exception as e:\n"
                    "        print(f'[Touch] Key forward error: {e}')\n"
                    "    return\n"
                )
                key_exec.text = _key_code
                print("[WebUI Bootstrap] Created key_exec (DAT Execute)")
            except Exception as e:
                print(f"[WebUI Bootstrap] Could not create key_exec: {e}")

        print("[WebUI Bootstrap] Touch chain created (mouse + keyboard).")

    # ------------------------------------------------------------------ #
    #   ENABLE VIEWERS: Make all nodes visible
    # ------------------------------------------------------------------ #

    def _enableViewers(self):
        """
        Enables the viewer flag on all COMPs in the parent network
        so their contents/backgrounds are visible in the network editor.
        """
        parent_comp = self.ownerComp.parent()
        count = 0
        for child in parent_comp.findChildren(depth=2):
            try:
                child.viewer = True
                count += 1
            except Exception:
                pass
        print(f"[WebUI Bootstrap] Enabled viewers on {count} nodes.")

    # ------------------------------------------------------------------ #
    #   INTERNAL: CREATE OPERATORS
    # ------------------------------------------------------------------ #

    def _createMasterComp(self, project_path):
        """Creates the web_UI master COMP if it doesn't exist."""
        parent_comp = self.ownerComp.parent()
        master = parent_comp.op('web_UI')

        if master:
            print("[WebUI Bootstrap] Master COMP 'web_UI' already exists. Skipping.")
            return

        master = parent_comp.create(containerCOMP, 'web_UI')
        master.nodeX = self.ownerComp.nodeX + 350
        master.nodeY = self.ownerComp.nodeY + 200

        # Inject master_ext.py as a Text DAT and sync it to the file on disk
        ext_dat = master.create(textDAT, 'master_ext')
        script_path = os.path.join(project_path, 'td_python', 'master_ext.py')
        if os.path.exists(script_path):
            ext_dat.par.file = script_path
            ext_dat.par.syncfile = True
            ext_dat.par.loadonstart = True
        else:
            # Fallback if file isn't found for some reason
            master_code = self._readScript(project_path, 'master_ext.py')
            if master_code:
                ext_dat.text = master_code
        print("[WebUI Bootstrap] Injected and synced master_ext.py into web_UI.")

        # Set extension to reference the internal Text DAT
        master.par.extension1 = "me.op('master_ext').module.WebUIMasterExt(me)"
        master.par.promoteextension1 = True

        # Create custom Settings page
        cpage = master.appendCustomPage('Settings')
        p = cpage.appendStr('Projectpath', label='Projectpath')[0]
        p.val = project_path

        # Re-init extensions so master_ext initialises
        self._reinitExtensions(master)
        print("[WebUI Bootstrap] Created master COMP: web_UI")

    def _createPanelComp(self, project_path, page_name):
        """Creates a web_{page_name} panel COMP if it doesn't exist."""
        parent_comp = self.ownerComp.parent()
        panel_name = f'web_{page_name}'
        panel = parent_comp.op(panel_name)

        if panel:
            print(f"[WebUI Bootstrap] Panel '{panel_name}' already exists. Skipping.")
            return

        # Count existing panels for positioning
        existing_panels = [
            c for c in parent_comp.findChildren(type=containerCOMP, depth=1)
            if c.name.startswith('web_') and c.name != 'web_UI'
        ]

        panel = parent_comp.create(containerCOMP, panel_name)
        panel.nodeX = self.ownerComp.nodeX + 350
        panel.nodeY = self.ownerComp.nodeY - (len(existing_panels) * 250)

        # Set Layout parameters for responsive UI
        try:
            panel.par.hmode = 1              # Horizontal Mode: Fill
            panel.par.vmode = 1              # Vertical Mode: Fill
            panel.par.sizefromwindow = True  # Size from Window: On
        except Exception as e:
            print(f"[WebUI Bootstrap] Layout param warning: {e}")

        # Inject panel_ext.py as a Text DAT and sync it to the file on disk
        ext_dat = panel.create(textDAT, 'panel_ext')
        script_path = os.path.join(project_path, 'td_python', 'panel_ext.py')
        if os.path.exists(script_path):
            ext_dat.par.file = script_path
            ext_dat.par.syncfile = True
            ext_dat.par.loadonstart = True
        else:
            panel_code = self._readScript(project_path, 'panel_ext.py')
            if panel_code:
                ext_dat.text = panel_code
        print(f"[WebUI Bootstrap] Injected and synced panel_ext.py into {panel_name}.")

        # Create custom Settings page first so expressions don't fail on creation
        cpage = panel.appendCustomPage('Settings')
        p_active = cpage.appendToggle('Active', label='Active')[0]
        p1 = cpage.appendStr('Projectpath', label='Projectpath')[0]
        p2 = cpage.appendStr('Selectpage',  label='Selectpage')[0]
        p3 = cpage.appendStr('Webrendertop', label='Webrendertop')[0]

        p_active.val = True
        p1.val = project_path
        p2.val = page_name
        p3.val = 'web_page_path'

        # Create Web Render TOP with dynamic URL
        webtop = panel.create(webrenderTOP, 'web_page_path')
        webtop.nodeX = 0
        webtop.nodeY = -500
        
        url_str = f"file:///{project_path.replace(chr(92), '/').replace(' ', '%20')}/pages/{page_name}/index.html"
        webtop.par.url = url_str
        webtop.par.active.expr = 'parent().par.Active'

        # Create Out TOP and wire it up
        out_top = panel.create(outTOP, 'web_page_out')
        out_top.nodeX = 150
        out_top.nodeY = -500
        out_top.inputConnectors[0].connect(webtop)
        print(f"[WebUI Bootstrap] Created Out TOP inside {panel_name}")
        
        # Set panel background to the Out TOP using relative ./ syntax
        # The path must be relative to inside the panel container
        panel.par.top = './web_page_out'
        
        # Enable the container viewer so the background TOP is actually displayed
        # This is equivalent to clicking the viewer toggle on the node
        try:
            panel.viewer = True
        except Exception:
            pass

        # Set extension to reference the internal Text DAT
        panel.par.extension1 = "me.op('panel_ext').module.WebUIPanelExt(me)"
        panel.par.promoteextension1 = True

        # Re-init extensions so panel_ext initialises and runs Setup()
        self._reinitExtensions(panel)
        print(f"[WebUI Bootstrap] Created panel COMP: {panel_name}")

    def _createStartupDAT(self):
        """Creates the execute1 startup DAT in the parent network."""
        parent_comp = self.ownerComp.parent()
        startup = parent_comp.op('execute1')

        if startup:
            print("[WebUI Bootstrap] execute1 DAT already exists. Skipping.")
            return

        startup = parent_comp.create(executeDAT, 'execute1')
        startup.nodeX = self.ownerComp.nodeX + 700
        startup.nodeY = self.ownerComp.nodeY

        code = (
            "def onStart():\n"
            "    '''Registers all Web Render TOPs with the master on startup.'''\n"
            "    master = op('web_UI')\n"
            "    if not master or not hasattr(master.ext, 'WebUIMasterExt'):\n"
            "        print('[WebUI Startup] Master extension not ready.')\n"
            "        return\n\n"
            "    master.ext.WebUIMasterExt.BuildParameters()\n\n"
            "    # Auto-register all web_ panels with the master\n"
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

    def _createTransitionComp(self, pages):
        """
        Creates the 'transition' Container COMP.
        Wires ALL page TOP outputs as TOP inputs.
        Wires ALL page out_buttons DATs as DAT inputs.
        The transition COMP owns all button logic internally.
        """
        parent_comp = self.ownerComp.parent()
        trans       = parent_comp.op('transition')

        if trans:
            print("[WebUI Bootstrap] Transition COMP already exists. Skipping.")
            return

        trans = parent_comp.create(containerCOMP, 'transition')
        trans.nodeX = self.ownerComp.nodeX + 700
        trans.nodeY = self.ownerComp.nodeY - 300

        # Set Layout defaults for the COMP
        try:
            trans.par.hmode = 1  # Fill
            trans.par.vmode = 1  # Fill
            trans.par.sizefromwindow = True
        except Exception as e:
            print(f"[WebUI Bootstrap] Could not set layout parameters on transition COMP: {e}")

        # Inject transition_ext.py
        project_path = self.ownerComp.par.Projectpath.eval()
        ext_dat = trans.create(textDAT, 'transition_ext')
        script_path = os.path.join(project_path, 'td_python', 'transition_ext.py')
        if os.path.exists(script_path):
            ext_dat.par.file = script_path
            ext_dat.par.syncfile = True
            ext_dat.par.loadonstart = True
        else:
            code = self._readScript(project_path, 'transition_ext.py')
            if code: ext_dat.text = code

        trans.par.extension1 = "me.op('transition_ext').module.WebUITransitionExt(me)"
        trans.par.promoteextension1 = True

        self._reinitExtensions(trans)

        # Wiring is DEFERRED: the extension's _createInputSlots() must run first
        # to create In TOPs, which creates the input connectors on the COMP.
        # Delay 30 frames, then wire using trans.inputConnectors[i].connect(panel).
        trans_path  = trans.path
        parent_path = parent_comp.path
        pages_repr  = repr(pages)

        wire_code = (
            f"_trans = op('{trans_path}')\n"
            f"_par   = op('{parent_path}')\n"
            f"_pages = {pages_repr}\n"
            f"for i, page in enumerate(_pages):\n"
            f"    panel = _par.op('web_' + page)\n"
            f"    if not panel: continue\n"
            f"    try:\n"
            f"        _trans.inputConnectors[i].connect(panel)\n"
            f"        print('[Bootstrap] TOP wired: ' + panel.name + ' -> slot ' + str(i))\n"
            f"    except Exception as e:\n"
            f"        print('[Bootstrap] TOP wire error (' + page + '): ' + str(e))\n"
            f"    ob = panel.op('out_buttons')\n"
            f"    if ob:\n"
            f"        try:\n"
            f"            _trans.inputConnectors[i].connect(ob)\n"
            f"            print('[Bootstrap] DAT wired: ' + panel.name + '/out_buttons -> slot ' + str(i))\n"
            f"        except Exception as e:\n"
            f"            print('[Bootstrap] DAT wire error (' + page + '): ' + str(e))\n"
        )
        run(wire_code, delayFrames=30, delayRef=trans)

        # Build after wiring is complete
        build_code = (
            f"_t = op('{trans_path}')\n"
            f"if _t and hasattr(_t.ext, 'WebUITransitionExt'): _t.ext.WebUITransitionExt.Build()\n"
        )
        run(build_code, delayFrames=90, delayRef=trans)

        trans.viewer = True
        try: trans.display = True
        except: pass

        print(f"[WebUI Bootstrap] Transition COMP created ({len(pages)} pages). Wiring deferred 30 frames.")

    def _createButtonMerge(self, pages):
        """Creates a central DAT Execute script for handling global button presses."""
        parent_comp = self.ownerComp.parent()
        
        # Create a Table DAT to visually display the last button press for the user
        table_name = 'Last_Button_Press'
        last_btn_table = parent_comp.op(table_name)
        if not last_btn_table:
            last_btn_table = parent_comp.create(tableDAT, table_name)
            last_btn_table.nodeX = self.ownerComp.nodeX + 700
            last_btn_table.nodeY = self.ownerComp.nodeY - 550
            last_btn_table.text = "button_id\taction\ttarget_page\tpage_index\nnone\tnone\tnone\t-1"
            print(f"[WebUI Bootstrap] Created Table DAT: {table_name}")

        # Create a DAT Execute DAT watching all out_buttons directly
        exec_name = 'button_execute'
        btn_exec = parent_comp.op(exec_name)
        if not btn_exec:
            btn_exec = parent_comp.create(datexecuteDAT, exec_name)
            btn_exec.nodeX = self.ownerComp.nodeX + 700
            btn_exec.nodeY = self.ownerComp.nodeY - 450
            
            code = (
                "def onTableChange(dat):\n"
                "    # Fired when any button is pressed across all pages\n"
                "    if dat.numRows > 1:\n"
                "        button_id = dat[1, 'button_id'].val\n"
                "        action = dat[1, 'action'].val\n"
                "        target_page = dat[1, 'target_page'].val\n"
                "        page_index = dat[1, 'page_index'].val\n"
                "        \n"
                "        # Visually update the global table so the user can see the data\n"
                "        tbl = parent().op('Last_Button_Press')\n"
                "        if tbl:\n"
                "            tbl.clear()\n"
                "            tbl.appendRow(['button_id', 'action', 'target_page', 'page_index'])\n"
                "            tbl.appendRow([button_id, action, target_page, page_index])\n"
                "        \n"
                "        print(f'GLOBAL BUTTON PRESS -> id:{button_id} target:{target_page} index:{page_index} (from {dat.parent().name})')\n"
                "        \n"
                "        # page_index will be '-1' if not found. Check if it's a valid digit (0, 1, 2...)\n"
                "        if action == 'page' and page_index.isdigit():\n"
                "            # Route navigation through the transition COMP\n"
                "            trans = parent().op('transition')\n"
                "            if trans and hasattr(trans.ext, 'WebUITransitionExt'):\n"
                "                trans.ext.WebUITransitionExt.GoToPage(int(page_index))\n"
                "    return\n"
            )
            btn_exec.text = code
            
            try:
                btn_exec.par.dats = 'web_*/out_buttons'
                btn_exec.par.tablechange = True
                print(f"[WebUI Bootstrap] Created DAT Execute: {exec_name}")
            except Exception as e:
                print(f"[WebUI Bootstrap] Could not configure DAT Execute: {e}")
