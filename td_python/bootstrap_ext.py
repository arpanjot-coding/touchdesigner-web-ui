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
import json

class WebUIBootstrapExt:

    def __init__(self, ownerComp):
        self.ownerComp = ownerComp
        print("[WebUI Bootstrap] Extension initialized.")
        run("args[0]._ensureBootstrapPars()", self, delayFrames=3, delayRef=ownerComp)
        run("args[0]._SetupParExec()", self, delayFrames=5, delayRef=ownerComp)

        # Initialize status to 0 (Idle)
        self._set_chop_status(0)

    def _ensureBootstrapPars(self):
        """Ensures the 'Settings' tab exists and has all required parameters."""
        comp = self.ownerComp

        # ── Destroy old 'Custom' page if it exists ──
        for page in list(comp.customPages):
            if page.name == 'Custom':
                page.destroy()

        # Get or create 'Settings' page
        settings_page = None
        for page in comp.customPages:
            if page.name == 'Settings':
                settings_page = page
                break
        
        if not settings_page:
            settings_page = comp.appendCustomPage('Settings')

        # Safely append missing parameters
        if not hasattr(comp.par, 'Projectpath'):
            settings_page.appendStr('Projectpath', label='Project Path')
        
        if not hasattr(comp.par, 'Build'):
            b = settings_page.appendPulse('Build', label='Build')
            if b: b[0].startSection = True
            
        if not hasattr(comp.par, 'Rebuild'):
            settings_page.appendPulse('Rebuild', label='Rebuild')
            
        if not hasattr(comp.par, 'Scanpages'):
            settings_page.appendPulse('Scanpages', label='Scan Pages')
            
        if not hasattr(comp.par, 'Savelayout'):
            settings_page.appendPulse('Savelayout', label='Save Layout')

        if not hasattr(comp.par, 'Status'):
            st = settings_page.appendStr('Status', label='Status')[0]
            st.readOnly = True
            st.val = 'Ready'
            st.startSection = True

        print("[WebUI Bootstrap] Settings tab verified.")

    # ------------------------------------------------------------------ #
    #   INTERNAL SETUP
    # ------------------------------------------------------------------ #

    def _set_chop_status(self, status_code):
        """
        Updates the build_status Constant CHOP if it exists (user-created).
        0 = Idle, 1 = Processing, 2 = Success, 3 = Failure
        Does NOT create any nodes — the bootstrap is set up manually.
        """
        try:
            status_chop = self.ownerComp.op('build_status')
            if status_chop:
                status_chop.par.value0 = status_code
        except Exception as e:
            print(f"[WebUI Bootstrap] Could not update CHOP status: {e}")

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
                par_exec.par.pars = 'Build Rebuild Scanpages Savelayout'
                par_exec.par.pulse = True
            except Exception:
                pass

    def onPulse(self, par):
        """Routes pulse button clicks to the correct method."""
        if par.name == 'Build':
            self.Build()
        elif par.name == 'Rebuild':
            self.Rebuild()
        elif par.name == 'Scanpages':
            self.ScanPages()
        elif par.name == 'Savelayout':
            self.SaveLayout()
        elif par.name == 'Pmoveup':
            self._onMoveUp()
        elif par.name == 'Pmovedown':
            self._onMoveDown()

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
    #   PUBLIC: SCAN / BUILD / REBUILD
    # ------------------------------------------------------------------ #

    def ScanPages(self):
        """Scans /pages/ and populates the page_config table + Page Manager pars.
        Does NOT build — lets the user configure order/enabled first."""
        try:
            project_path = self.ownerComp.par.Projectpath.eval()
            if not project_path or not os.path.exists(project_path):
                self._updateStatus("Error: Invalid Projectpath.")
                return

            raw_pages = self._scanPages(project_path)
            if not raw_pages:
                self._updateStatus("No pages found in /pages/.")
                return

            # Update page_config table (backing store)
            pc = self._ensurePageConfig()
            pc.clear()
            pc.appendRow(['page_name', 'enabled', 'order'])
            for i, name in enumerate(raw_pages):
                pc.appendRow([name, '1', str(i)])

            # Build visible Page Manager parameters
            self._buildPageManagerPars()

            self._updateStatus(
                f"Scanned {len(raw_pages)} pages. "
                f"Configure in 'Page Manager' tab, then click Build."
            )
        except Exception as e:
            self._updateStatus(f"Scan error: {e}")

    def _buildPageManagerPars(self):
        """Creates a professional 'Pages' tab with sectioned layout:
        
        ── Navigation Order ──────────────
           Page Order    start_page → page_one → end_page
           
        ── Pages ─────────────────────────
           start_page    [On]
           page_one      [On]
           end_page      [Off]
           
        ── Reorder ───────────────────────
           Select Page   [▼ dropdown ▼]
           ▲ Move Up     [Pulse]
           ▼ Move Down   [Pulse]
        """
        comp = self.ownerComp
        pc = self.ownerComp.op('page_config')
        if not pc or pc.numRows < 2:
            return

        # Remove old pages (check both old and new names)
        for page in list(comp.customPages):
            if page.name in ('Pagemanager', 'Pages'):
                page.destroy()

        pm = comp.appendCustomPage('Pages')

        # Read pages in order from page_config
        rows = []
        for row in range(1, pc.numRows):
            name = pc[row, 'page_name'].val
            enabled = pc[row, 'enabled'].val
            order = pc[row, 'order'].val
            try:
                order_int = int(order)
            except ValueError:
                order_int = 999
            rows.append((order_int, name, enabled))
        rows.sort(key=lambda x: x[0])

        # ── Section: Navigation Order ──
        order_str = ' \u2192 '.join(name for _, name, en in rows if en == '1')
        po = pm.appendStr('Pageorder', label='Navigation Order')[0]
        po.val = order_str or '(none enabled)'
        po.readOnly = True

        # ── Section: Pages (enabled/disabled) ──
        for i, (_, name, enabled) in enumerate(rows):
            pe = pm.appendToggle(f'Penabled{i}', label=name)[0]
            pe.val = (enabled == '1')
            if i == 0:
                pe.startSection = True

        # ── Section: Reorder ──
        page_names = [name for _, name, _ in rows]
        sel = pm.appendMenu('Selectpage', label='Select Page')[0]
        sel.menuNames = page_names
        sel.menuLabels = [f'{i}: {n}' for i, n in enumerate(page_names)]
        if page_names:
            sel.val = page_names[0]
        sel.startSection = True

        up = pm.appendPulse('Pmoveup', label='\u25b2 Move Up')
        dn = pm.appendPulse('Pmovedown', label='\u25bc Move Down')

        # Make sure parexec watches everything
        self._updateParExecWatch()

        print(f"[WebUI Bootstrap] Page Manager: {len(rows)} pages ready.")

    def _updateParExecWatch(self):
        """Updates the parexec1 DAT to watch all parameters."""
        par_exec = self.ownerComp.op('parexec1')
        if not par_exec:
            return
        try:
            par_exec.par.pars = '*'
            par_exec.par.pulse = True
            par_exec.par.valuechange = True
        except Exception:
            pass
        # Ensure the callbacks include onValueChange for toggles
        code = (
            "def onPulse(par):\n"
            "    if hasattr(par.owner.ext, 'WebUIBootstrapExt'):\n"
            "        par.owner.ext.WebUIBootstrapExt.onPulse(par)\n"
            "    return\n"
            "\n"
            "def onValueChange(par, prev):\n"
            "    if hasattr(par.owner.ext, 'WebUIBootstrapExt'):\n"
            "        par.owner.ext.WebUIBootstrapExt.onParValueChange(par, prev)\n"
            "    return\n"
        )
        par_exec.text = code

    def _onMoveUp(self):
        """Moves the selected page up one position."""
        self._syncPageConfigFromPars()
        pc = self.ownerComp.op('page_config')
        if not pc or not hasattr(self.ownerComp.par, 'Selectpage'):
            return

        selected = self.ownerComp.par.Selectpage.eval()
        rows = self._getOrderedRows(pc)
        idx = next((i for i, r in enumerate(rows) if r[0] == selected), -1)

        if idx > 0:
            rows[idx], rows[idx-1] = rows[idx-1], rows[idx]
            self._writeRows(pc, rows)
            self._buildPageManagerPars()
            # Re-select the moved page
            try: self.ownerComp.par.Selectpage = selected
            except: pass

    def _onMoveDown(self):
        """Moves the selected page down one position."""
        self._syncPageConfigFromPars()
        pc = self.ownerComp.op('page_config')
        if not pc or not hasattr(self.ownerComp.par, 'Selectpage'):
            return

        selected = self.ownerComp.par.Selectpage.eval()
        rows = self._getOrderedRows(pc)
        idx = next((i for i, r in enumerate(rows) if r[0] == selected), -1)

        if 0 <= idx < len(rows) - 1:
            rows[idx], rows[idx+1] = rows[idx+1], rows[idx]
            self._writeRows(pc, rows)
            self._buildPageManagerPars()
            try: self.ownerComp.par.Selectpage = selected
            except: pass

    def _getOrderedRows(self, pc):
        """Returns [[name, enabled, order], ...] sorted by order."""
        rows = []
        for row in range(1, pc.numRows):
            rows.append([
                pc[row, 'page_name'].val,
                pc[row, 'enabled'].val,
                int(pc[row, 'order'].val)
            ])
        rows.sort(key=lambda x: x[2])
        return rows

    def _writeRows(self, pc, rows):
        """Writes rows back to page_config with sequential order values."""
        pc.clear()
        pc.appendRow(['page_name', 'enabled', 'order'])
        for i, r in enumerate(rows):
            pc.appendRow([r[0], r[1], str(i)])

    def _syncPageConfigFromPars(self):
        """Syncs enabled toggles from Page Manager pars back to page_config."""
        pc = self.ownerComp.op('page_config')
        if not pc or pc.numRows < 2:
            return

        rows = self._getOrderedRows(pc)

        # Update enabled from toggle pars
        for i, r in enumerate(rows):
            par_name = f'Penabled{i}'
            if hasattr(self.ownerComp.par, par_name):
                val = getattr(self.ownerComp.par, par_name).eval()
                r[1] = '1' if val else '0'

        self._writeRows(pc, rows)

    def onParValueChange(self, par, prev):
        """Called when a Page Manager toggle changes — updates the order display."""
        if par.name.startswith('Penabled'):
            self._syncPageConfigFromPars()
            # Update the order display
            pc = self.ownerComp.op('page_config')
            if pc:
                rows = self._getOrderedRows(pc)
                order_str = ' \u2192 '.join(r[0] for r in rows if r[1] == '1')
                try: self.ownerComp.par.Pageorder = order_str or '(none enabled)'
                except: pass

    def _ensurePageConfig(self):
        """Creates the page_config Table DAT inside the bootstrap if missing."""
        pc = self.ownerComp.op('page_config')
        if not pc:
            pc = self.ownerComp.create(tableDAT, 'page_config')
            pc.nodeX = 0
            pc.nodeY = -500
            pc.clear()
            pc.appendRow(['page_name', 'enabled', 'order'])
            print("[WebUI Bootstrap] Created page_config Table DAT.")
        return pc

    def _getEnabledPages(self):
        """Reads page_config and returns enabled pages sorted by order."""
        pc = self.ownerComp.op('page_config')
        if not pc or pc.numRows < 2:
            return []

        pages = []
        for row in range(1, pc.numRows):
            name    = pc[row, 'page_name'].val
            enabled = pc[row, 'enabled'].val
            order   = pc[row, 'order'].val
            if enabled == '1':
                try:
                    pages.append((int(order), name))
                except ValueError:
                    pages.append((999, name))

        pages.sort(key=lambda x: x[0])
        return [name for _, name in pages]

    def Build(self):
        """Builds the TD network using enabled pages from page_config."""
        self._set_chop_status(1)  # 1 = Processing
        self._updateStatus("Starting build...")

        # Sync enabled toggles from Page Manager pars → page_config
        self._syncPageConfigFromPars()

        try:
            if not hasattr(self.ownerComp.par, 'Projectpath'):
                raise Exception("Missing 'Projectpath' parameter.")

            project_path = self.ownerComp.par.Projectpath.eval()
            if not project_path:
                raise Exception("Projectpath is empty.")

            if not os.path.exists(project_path):
                raise Exception(f"Path not found: {project_path}")

            # If page_config doesn't exist yet, auto-scan first
            pc = self.ownerComp.op('page_config')
            if not pc or pc.numRows < 2:
                self.ScanPages()

            pages = self._getEnabledPages()
            if not pages:
                raise Exception("No enabled pages in page_config. Click 'Scan Pages' first.")

            self._updateStatus(f"Building {len(pages)} pages: {', '.join(pages)}...")

            # 1. Create Master COMP
            self._createMasterComp(project_path)

            # 1.5. Create Background Effects container (preserved on Rebuild)
            self._createBgEffectsComp(project_path)

            # 1.6. Create Transition Effects container (preserved on Rebuild)
            self._createTransitionEffectsComp(project_path)

            # 2. Create Panel COMPs for each enabled page (in order)
            for page in pages:
                self._createPanelComp(project_path, page)

            # 3. Create Startup DAT
            self._createStartupDAT()

            # 4. Create Transition COMP (single, auto-wired)
            self._createTransitionChain(pages)

            # 5. Create Touch Chain at project1 level (mouse + keyboard)
            self._createTouchChain()

            # 6. Create Analytics COMP (session tracking, CSV export)
            self._createAnalyticsComp(project_path)

            # 7. Enable viewers on all nodes so contents are visible
            self._enableViewers()

            # 8. Restore saved layout positions (if any)
            self._restoreLayout()

            # 9. Configure plugin container + project-level background
            self._configurePluginContainer()

            self._updateStatus(
                f"Success! {len(pages)} pages built in order: {' → '.join(pages)}"
            )
            self._set_chop_status(2)  # 2 = Success

        except Exception as e:
            self._updateStatus(f"Error: {e}")
            self._set_chop_status(3)  # 3 = Failure

    def Rebuild(self):
        """Destroys all auto-created operators, re-scans pages, and builds from scratch."""
        self._set_chop_status(1)  # 1 = Processing
        self._updateStatus("Rebuilding...")
        parent_comp = self.ownerComp.parent()

        project_path = self.ownerComp.par.Projectpath.eval()

        # Destroy master
        master = parent_comp.op('web_UI')
        if master:
            master.destroy()
            print("[WebUI Bootstrap] Destroyed web_UI")

        # Destroy panels — check both page_config and disk scan
        panels_to_destroy = set()
        if project_path:
            panels_to_destroy.update(self._scanPages(project_path))
        pc = self.ownerComp.op('page_config')
        if pc:
            for row in range(1, pc.numRows):
                panels_to_destroy.add(pc[row, 'page_name'].val)
        for page in panels_to_destroy:
            panel = parent_comp.op(f'web_{page}')
            if panel:
                panel.destroy()
                print(f"[WebUI Bootstrap] Destroyed web_{page}")

        # Destroy startup DAT
        startup = parent_comp.op('execute1')
        if startup:
            startup.destroy()
            print("[WebUI Bootstrap] Destroyed execute1")

        # Destroy all transition COMPs and legacy nodes
        # NOTE: transition_effects is intentionally NOT destroyed — it contains
        # user-created transition effects that must be preserved across rebuilds.
        for child in list(parent_comp.children):
            if (child.name in ('transitions', 'transitions_out', 'custom_effect_transition')
                    or (child.name.startswith('transition_') and child.name != 'transition_effects')):
                child.destroy()
                print(f"[WebUI Bootstrap] Destroyed {child.name}")
        # Destroy transition switch (legacy)
        ts = parent_comp.op('transition_switch')
        if ts:
            ts.destroy()
            print("[WebUI Bootstrap] Destroyed transition_switch")

        # Destroy legacy nodes and analytics
        # NOTE: bg_effects is intentionally NOT destroyed — it contains
        # user-created background effects that must be preserved across rebuilds.
        for name in ('Last_Button_Press', 'Web_Button_Merge', 'button_execute',
                      'Web_Output', 'panel_touch', 'touch_filter', 'out_touch',
                      'touch_exec', 'key_in', 'key_exec', 'web_output',
                      'analytics'):
            node = parent_comp.op(name)
            if node:
                node.destroy()
                print(f"[WebUI Bootstrap] Destroyed: {name}")

        # Re-scan pages (resets page_config to defaults from disk)
        self.ScanPages()

        # Build with the fresh config
        self.Build()

    # ------------------------------------------------------------------ #
    #   PLUGIN CONTAINER: Fill + project-level background
    # ------------------------------------------------------------------ #

    def _configurePluginContainer(self):
        """Configures the plugin container (the bootstrap's parent) as a
        full-screen interactive panel, and sets the project-level
        container's Background TOP to display it.

        Display chain:
          project1.par.top = './web_plugIn'
            └─ web_plugIn.par.top = './transitions_out'  (set by bootstrap)
                └─ transitions_out (Null TOP) ← transitions (baseCOMP output)
                    └─ transitions/out1 = blended page output
        """
        parent_comp = self.ownerComp.parent()        # e.g. web_plugIn
        grandparent = parent_comp.parent()            # e.g. project1

        if not grandparent:
            # Bootstrap is at root level — no grandparent to configure
            return

        # ── Set plugin container to Fill mode (interactive panel) ──
        try:
            parent_comp.par.hmode = 1               # Horizontal: Fill
            parent_comp.par.vmode = 1               # Vertical: Fill
            parent_comp.par.sizefromwindow = True    # Size from Window
        except Exception as e:
            print(f"[WebUI Bootstrap] Plugin container layout warning: {e}")

        # ── Set project-level Background TOP → plugin container ──
        try:
            target = f'./{parent_comp.name}'
            current = ''
            try: current = grandparent.par.top.eval()
            except: pass
            if current != target:
                grandparent.par.top = target
                print(f"[WebUI Bootstrap] Project Background TOP → {target}")
        except Exception as e:
            print(f"[WebUI Bootstrap] Could not set project Background TOP: {e}")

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
        # Row 3: Touch chain below transitions
        base_x = self.ownerComp.nodeX + 400
        base_y = self.ownerComp.nodeY - 700

        # ── Panel CHOP: captures mouse UV + click from project1 ──
        panel_touch = parent_comp.op('panel_touch')
        if not panel_touch:
            try:
                panel_touch = parent_comp.create(panelCHOP, 'panel_touch')
                panel_touch.nodeX = base_x + 400
                panel_touch.nodeY = base_y - 350
                print("[WebUI Bootstrap] Created panel_touch (Panel CHOP)")
            except Exception as e:
                print(f"[WebUI Bootstrap] Could not create panel_touch: {e}")

        # Always refresh Panel CHOP settings (channel toggles + viewer)
        if panel_touch:
            # Enable the specific channels we need via individual toggle pars
            for ch_name in ('insideu', 'insidev', 'lselect', 'rollu'):
                try: setattr(panel_touch.par, ch_name, True)
                except: pass
            try: panel_touch.viewer = True
            except: pass

        # ── Select CHOP: rename lselect → select for clean state tracking ──
        touch_filter = parent_comp.op('touch_filter')
        if not touch_filter and panel_touch:
            try:
                touch_filter = parent_comp.create(selectCHOP, 'touch_filter')
                touch_filter.nodeX = base_x + 550
                touch_filter.nodeY = base_y - 350
                touch_filter.inputConnectors[0].connect(panel_touch)
                print("[WebUI Bootstrap] Created touch_filter (Select CHOP)")
            except Exception as e:
                print(f"[WebUI Bootstrap] Could not create touch_filter: {e}")

        # Always refresh Select CHOP settings
        if touch_filter:
            try:
                touch_filter.par.channames = 'lselect insideu insidev rollu'
                touch_filter.par.renameto  = 'select insideu insidev rollu'
            except: pass
            try: touch_filter.viewer = True
            except: pass

        # ── Null CHOP: clean named output ──
        out_touch = parent_comp.op('out_touch')
        _upstream = touch_filter or panel_touch
        if not out_touch and _upstream:
            try:
                out_touch = parent_comp.create(nullCHOP, 'out_touch')
                out_touch.nodeX = base_x + 700
                out_touch.nodeY = base_y - 350
                out_touch.inputConnectors[0].connect(_upstream)
                print("[WebUI Bootstrap] Created out_touch (Null CHOP)")
            except Exception as e:
                print(f"[WebUI Bootstrap] Could not create out_touch: {e}")

        # Always refresh Null CHOP viewer
        if out_touch:
            try: out_touch.viewer = True
            except: pass

        # ── Constant CHOP: haptic feedback state ──
        haptic_feedback = parent_comp.op('haptic_feedback')
        if not haptic_feedback:
            try:
                haptic_feedback = parent_comp.create(constantCHOP, 'haptic_feedback')
                print("[WebUI Bootstrap] Created haptic_feedback (Constant CHOP)")
            except Exception as e:
                print(f"[WebUI Bootstrap] Could not create haptic_feedback: {e}")
        if haptic_feedback:
            haptic_feedback.nodeX = base_x + 1000
            haptic_feedback.nodeY = base_y - 350

        # ── Null CHOP: haptic output ──
        haptic_out = parent_comp.op('haptic_out')
        if not haptic_out and haptic_feedback:
            try:
                haptic_out = parent_comp.create(nullCHOP, 'haptic_out')
                haptic_out.inputConnectors[0].connect(haptic_feedback)
                print("[WebUI Bootstrap] Created haptic_out (Null CHOP)")
            except Exception as e:
                print(f"[WebUI Bootstrap] Could not create haptic_out: {e}")
        if haptic_out:
            haptic_out.nodeX = base_x + 1150
            haptic_out.nodeY = base_y - 350
            try: haptic_out.viewer = True
            except: pass

        # ── CHOP Execute DAT: routes mouse to active Web Render TOP ──
        touch_exec = parent_comp.op('touch_exec')
        if not touch_exec:
            try:
                touch_exec = parent_comp.create(chopexecuteDAT, 'touch_exec')
                touch_exec.nodeX = base_x + 850
                touch_exec.nodeY = base_y - 350
                print("[WebUI Bootstrap] Created touch_exec (CHOP Execute DAT)")
            except Exception as e:
                print(f"[WebUI Bootstrap] Could not create touch_exec: {e}")

        # Always update code + settings (fixes stale code from previous builds)
        if touch_exec:
            _touch_code = (
                "# ── Centralised mouse router ──\n"
                "# Routes mouse + clicks to the active Web Render TOP.\n"
                "# Click state is tracked via onValueChange on the 'select' channel\n"
                "# (most reliable — guaranteed to fire since mouse movement works).\n"
                "\n"
                "def _get_web_top():\n"
                "    trans = parent().op('transitions')\n"
                "    if trans and hasattr(trans.ext, 'WebUITransitionExt'):\n"
                "        return trans.ext.WebUITransitionExt.GetActiveWebTop()\n"
                "    return None\n"
                "\n"
                "def _reset_idle():\n"
                "    trans = parent().op('transitions')\n"
                "    if trans and hasattr(trans.ext, 'WebUITransitionExt'):\n"
                "        trans.ext.WebUITransitionExt.ResetIdleTimer()\n"
                "\n"
                "def _get_click():\n"
                "    '''Read current click state from the select channel.'''\n"
                "    try:\n"
                "        return int(op('out_touch')['select'][0])\n"
                "    except:\n"
                "        return 0\n"
                "\n"
                "def onValueChange(channel, sampleIndex, val, prev):\n"
                "    if channel.name == 'select':\n"
                "        # Click down (val=1) or click up (val=0)\n"
                "        wt = _get_web_top()\n"
                "        if wt:\n"
                "            wt.interactMouse(op('out_touch')['insideu'][0],\n"
                "                             op('out_touch')['insidev'][0],\n"
                "                             left=int(val))\n"
                "        if val:\n"
                "            _reset_idle()\n"
                "        # Haptic Feedback logic\n"
                "        hf = parent().op('haptic_feedback')\n"
                "        if hf:\n"
                "            web_ui = parent().op('web_UI')\n"
                "            if web_ui and hasattr(web_ui.par, 'Hapticenabled') and web_ui.par.Hapticenabled.eval():\n"
                "                try:\n"
                "                    hf.par.value0 = int(val)\n"
                "                except:\n"
                "                    pass\n"
                "            elif val == 0:\n"
                "                try:\n"
                "                    hf.par.value0 = 0\n"
                "                except:\n"
                "                    pass\n"
                "    elif channel.name in ('insideu', 'insidev'):\n"
                "        wt = _get_web_top()\n"
                "        if wt:\n"
                "            wt.interactMouse(op('out_touch')['insideu'][0],\n"
                "                             op('out_touch')['insidev'][0],\n"
                "                             left=_get_click())\n"
                "    elif channel.name == 'rollu':\n"
                "        wt = _get_web_top()\n"
                "        if wt and val != prev:\n"
                "            delta = int((val - prev) * 120)\n"
                "            wt.interactMouse(op('out_touch')['insideu'][0],\n"
                "                             op('out_touch')['insidev'][0],\n"
                "                             left=_get_click(), wheel=delta)\n"
                "        _reset_idle()\n"
                "    return\n"
                "\n"
                "# Backup callbacks — onValueChange handles clicks above,\n"
                "# but these fire too if the offtoon/ontooff flags are set.\n"
                "def onOffToOn(channel, sampleIndex, val, prev):\n"
                "    if channel.name == 'select':\n"
                "        wt = _get_web_top()\n"
                "        if wt:\n"
                "            wt.interactMouse(op('out_touch')['insideu'][0],\n"
                "                             op('out_touch')['insidev'][0], left=1)\n"
                "        _reset_idle()\n"
                "        # Haptic Feedback logic fallback\n"
                "        hf = parent().op('haptic_feedback')\n"
                "        if hf:\n"
                "            web_ui = parent().op('web_UI')\n"
                "            if web_ui and hasattr(web_ui.par, 'Hapticenabled') and web_ui.par.Hapticenabled.eval():\n"
                "                try:\n"
                "                    hf.par.value0 = 1\n"
                "                except:\n"
                "                    pass\n"
                "    return\n"
                "\n"
                "def onOnToOff(channel, sampleIndex, val, prev):\n"
                "    if channel.name == 'select':\n"
                "        wt = _get_web_top()\n"
                "        if wt:\n"
                "            wt.interactMouse(op('out_touch')['insideu'][0],\n"
                "                             op('out_touch')['insidev'][0], left=0)\n"
                "        # Haptic Feedback logic fallback\n"
                "        hf = parent().op('haptic_feedback')\n"
                "        if hf:\n"
                "            try:\n"
                "                hf.par.value0 = 0\n"
                "            except:\n"
                "                pass\n"
                "    return\n"
            )
            touch_exec.text = _touch_code
            # Set/refresh CHOP reference (try both parameter name variants)
            try: touch_exec.par.chop = 'out_touch'
            except: pass
            try: touch_exec.par.chops = 'out_touch'
            except: pass
            # Enable all relevant callback flags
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
            print("[WebUI Bootstrap] touch_exec code + settings refreshed.")

        # ── Keyboard In DAT: captures keyboard events ──
        key_in = parent_comp.op('key_in')
        if not key_in:
            try:
                key_in = parent_comp.create(keyboardinDAT, 'key_in')
                key_in.nodeX = base_x + 550
                key_in.nodeY = base_y - 200
                print("[WebUI Bootstrap] Created key_in (Keyboard In DAT)")
            except Exception as e:
                print(f"[WebUI Bootstrap] Could not create key_in: {e}")

        # Always refresh key_in settings (viewer + log so keypresses are visible)
        if key_in:
            try: key_in.viewer = True        # show table data in node tile
            except: pass
            try: key_in.par.active = True    # ensure it is listening
            except: pass
            try: key_in.par.log = True       # accumulate keypress rows in the log
            except: pass

        # ── DAT Execute: routes keyboard to active Web Render TOP ──
        key_exec = parent_comp.op('key_exec')
        if not key_exec and key_in:
            try:
                key_exec = parent_comp.create(datexecuteDAT, 'key_exec')
                key_exec.nodeX = base_x + 700
                key_exec.nodeY = base_y - 200
                key_exec.par.dats = key_in.path
                try:
                    key_exec.par.tablechange = True
                except Exception:
                    pass
                _key_code = (
                    "# ── Centralised keyboard router ──\n"
                    "# Uses transition.GetActiveWebTop() to find the active Web Render TOP.\n"
                    "# No sort logic — the transition extension handles page resolution.\n"
                    "\n"
                    "def _get_web_top():\n"
                    "    trans = parent().op('transitions')\n"
                    "    if trans and hasattr(trans.ext, 'WebUITransitionExt'):\n"
                    "        return trans.ext.WebUITransitionExt.GetActiveWebTop()\n"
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
                    "            wt.sendKey(key, char=char,\n"
                    "                       shift=bool(shift), alt=bool(alt),\n"
                    "                       ctrl=bool(ctrl))\n"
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
        Enables the viewer flag on operators inside child COMPs
        so their contents are visible in the network editor.
        Skips direct child COMPs to prevent them from rendering
        as panel children in the parent container's output.
        """
        parent_comp = self.ownerComp.parent()
        count = 0
        for child in parent_comp.findChildren(depth=2):
            try:
                # Skip direct child COMPs — setting viewer=True on Container COMPs
                # activates panel rendering which causes duplicate display in output
                if child.parent() == parent_comp and child.isCOMP:
                    continue
                child.viewer = True
                count += 1
            except Exception:
                pass
        
        # Disable viewers for specific nodes to hide their "guts"
        hide_nodes = ['panel_touch', 'touch_filter', 'key_in_callbacks']
        for name in hide_nodes:
            op_node = parent_comp.op(name)
            if op_node:
                try:
                    op_node.viewer = False
                except Exception:
                    pass

        print(f"[WebUI Bootstrap] Enabled viewers on {count} nodes.")

    # ------------------------------------------------------------------ #
    #   LAYOUT: Save & Restore node positions
    # ------------------------------------------------------------------ #

    def _getLayoutPath(self):
        """Returns the path to the layout JSON file."""
        project_path = self.ownerComp.par.Projectpath.eval()
        if project_path:
            return os.path.join(project_path, 'td_python', 'node_layout.json')
        return None

    def SaveLayout(self):
        """Reads all node positions from the parent network and saves to JSON.
        Arrange your nodes in TouchDesigner, then press Save Layout to persist."""
        parent_comp = self.ownerComp.parent()
        layout_path = self._getLayoutPath()
        if not layout_path:
            self._updateStatus("Error: No Projectpath set.")
            return

        layout = {}

        # Save the bootstrap position itself
        layout[self.ownerComp.name] = {
            'x': self.ownerComp.nodeX,
            'y': self.ownerComp.nodeY
        }

        # Save all children at depth=1 (the nodes we create)
        for child in parent_comp.children:
            layout[child.name] = {
                'x': child.nodeX,
                'y': child.nodeY
            }

        try:
            with open(layout_path, 'w', encoding='utf-8') as f:
                json.dump(layout, f, indent=2)
            count = len(layout)
            self._updateStatus(f"Layout saved! ({count} nodes → node_layout.json)")
            print(f"[WebUI Bootstrap] Saved {count} node positions to {layout_path}")
        except Exception as e:
            self._updateStatus(f"Save layout error: {e}")

    def _restoreLayout(self):
        """Restores node positions from the saved JSON file (if it exists).
        Called automatically at the end of Build()."""
        layout_path = self._getLayoutPath()
        if not layout_path or not os.path.exists(layout_path):
            return  # No saved layout — keep calculated positions

        try:
            with open(layout_path, 'r', encoding='utf-8') as f:
                layout = json.load(f)
        except Exception as e:
            print(f"[WebUI Bootstrap] Could not read layout: {e}")
            return

        parent_comp = self.ownerComp.parent()
        restored = 0

        for child in parent_comp.children:
            if child.name in layout:
                pos = layout[child.name]
                child.nodeX = pos['x']
                child.nodeY = pos['y']
                restored += 1

        # Restore bootstrap position too
        if self.ownerComp.name in layout:
            pos = layout[self.ownerComp.name]
            self.ownerComp.nodeX = pos['x']
            self.ownerComp.nodeY = pos['y']
            restored += 1

        if restored > 0:
            print(f"[WebUI Bootstrap] Restored {restored} node positions from layout.")

    # ------------------------------------------------------------------ #
    #   INTERNAL: CREATE OPERATORS
    # ------------------------------------------------------------------ #

    def _createBgEffectsComp(self, project_path):
        """Creates the bg_effects container COMP for user-created background effects.

        This COMP acts as a container where users create/clone effect COMPs.
        Each child baseCOMP with an out1 (Out TOP) is auto-detected as a valid effect.

        Layout:
          [bg_effect_ext]     (Text DAT — synced to disk)
          X=0, Y=-200

          [example_gradient/] (baseCOMP — template effect)
            ├── ramp1  (Ramp TOP)
            ├── level1 (Level TOP)
            └── out1   (Out TOP)

        Preserved across Rebuild() — user effects are not destroyed.
        """
        parent_comp = self.ownerComp.parent()
        bg_effects = parent_comp.op('bg_effects')

        if bg_effects:
            # Reposition but don't recreate
            bg_effects.nodeX = self.ownerComp.nodeX - 200
            bg_effects.nodeY = self.ownerComp.nodeY - 500
            print("[WebUI Bootstrap] bg_effects already exists. Skipping.")
            return

        bg_effects = parent_comp.create(baseCOMP, 'bg_effects')
        bg_effects.nodeX = self.ownerComp.nodeX - 200
        bg_effects.nodeY = self.ownerComp.nodeY - 500

        # ── Extension: Inject bg_effect_ext.py (synced to disk) ──
        ext_dat = bg_effects.create(textDAT, 'bg_effect_ext')
        ext_dat.nodeX = 0
        ext_dat.nodeY = -200
        ext_dat.par.extension = 'py'
        ext_dat.par.language = 'python'
        ext_dat.viewer = False
        script_path = os.path.join(project_path, 'td_python', 'bg_effect_ext.py')
        if os.path.exists(script_path):
            ext_dat.par.file = script_path
            ext_dat.par.syncfile = True
            ext_dat.par.loadonstart = True
        else:
            code = self._readScript(project_path, 'bg_effect_ext.py')
            if code:
                ext_dat.text = code

        bg_effects.par.extension1 = "me.op('bg_effect_ext').module.BgEffectContainerExt(me)"
        bg_effects.par.promoteextension1 = True

        # No custom resolution parameters — TOPs read from parent container directly

        # ── Create example effects ──
        self._createExampleEffect(bg_effects)
        self._createAnimatedCircleEffect(bg_effects)

        self._reinitExtensions(bg_effects)
        print("[WebUI Bootstrap] Created bg_effects container with example effects.")

    def _createExampleEffect(self, bg_effects):
        """Creates a colorful gradient effect inside bg_effects as a template.

        Chain: [ramp1] → [level1] → [out1]
        Gradient: vibrant red → deep purple (clearly visible on black or white).
        """
        example = bg_effects.op('example_gradient')
        if example:
            return  # Already exists

        example = bg_effects.create(baseCOMP, 'example_gradient')
        example.nodeX = 0
        example.nodeY = 0

        # Ramp TOP — generates a colorful diagonal gradient
        ramp = example.create(rampTOP, 'ramp1')
        ramp.nodeX = 0
        ramp.nodeY = 0
        # Resolution: read directly from the plugin container (web_plugIn)
        try:
            ramp.par.resolutionw.expr = "parent().parent().parent().width"
            ramp.par.resolutionh.expr = "parent().parent().parent().height"
        except Exception:
            pass
        # Make it a diagonal ramp (type=Diagonal if available, else angle)
        try:
            ramp.par.type = 'diagonal'
        except Exception:
            pass
        # Set colorful ramp keys: vibrant red (#E63946) → deep purple (#6A0572)
        try:
            # Position 0: vibrant red
            ramp.par.color1r = 0.9
            ramp.par.color1g = 0.22
            ramp.par.color1b = 0.27
            # Position 1: deep purple
            ramp.par.color2r = 0.42
            ramp.par.color2g = 0.02
            ramp.par.color2b = 0.45
        except Exception:
            pass

        # Level TOP — allows opacity/brightness control
        level = example.create(levelTOP, 'level1')
        level.nodeX = 200
        level.nodeY = 0
        level.inputConnectors[0].connect(ramp)

        # Out TOP — the required output contract
        out = example.create(outTOP, 'out1')
        out.nodeX = 400
        out.nodeY = 0
        out.inputConnectors[0].connect(level)

    def _createAnimatedCircleEffect(self, bg_effects):
        """Creates an animated 'edge glow' effect inside bg_effects.

        Chain:
          [circle1] ─────────────────────────────→ [displace1] → [edge1] → [level1] → [out1]
          [noise1]  (animated t=absTime.seconds) →/

        - circle1 : white circle on black, dynamic resolution
        - noise1  : animated noise used as displacement map
        - displace1: warps the circle with noise for organic movement
        - edge1   : extracts glowing edge from the displaced shape
        - level1  : brightness / colour control
        - out1    : required output connector
        """
        comp_name = 'animated_circle'
        if bg_effects.op(comp_name):
            return  # Already exists

        effect = bg_effects.create(baseCOMP, comp_name)
        effect.nodeX = 250
        effect.nodeY = 0


        # ── Resolution expression helper ──────────────────────────────
        def _setRes(top):
            # Resolution: read directly from the plugin container (web_plugIn)
            try:
                top.par.resolutionw.expr = "parent().parent().parent().width"
                top.par.resolutionh.expr = "parent().parent().parent().height"
            except Exception:
                pass

        # ── Circle TOP ───────────────────────────────────────────────
        circle = effect.create(circleTOP, 'circle1')
        circle.nodeX = 0
        circle.nodeY = 0
        try:
            circle.par.fillr = 1.0
            circle.par.fillg = 1.0
            circle.par.fillb = 1.0
            circle.par.filla = 1.0
            circle.par.radius1 = 0.35
            circle.par.radius2 = 0.35
        except Exception:
            pass
        _setRes(circle)

        # ── Noise TOP (displacement map, animated) ───────────────────
        noise = effect.create(noiseTOP, 'noise1')
        noise.nodeX = 0
        noise.nodeY = -200
        try:
            noise.par.period = 0.4
            noise.par.harmonics = 4
            noise.par.t.expr   = "absTime.seconds * 0.3"
        except Exception:
            pass
        _setRes(noise)

        # ── Displace TOP ─────────────────────────────────────────────
        displace = effect.create(displaceTOP, 'displace1')
        displace.nodeX = 200
        displace.nodeY = 0
        try:
            displace.par.displacex = 0.04
            displace.par.displacey = 0.04
        except Exception:
            pass
        try:
            displace.inputConnectors[0].connect(circle)
            displace.inputConnectors[1].connect(noise)
        except Exception:
            pass

        # ── Edge TOP ─────────────────────────────────────────────────
        edge = effect.create(edgeTOP, 'edge1')
        edge.nodeX = 400
        edge.nodeY = 0
        try:
            edge.par.edgewidth = 0.012
            edge.par.edger = 1.0
            edge.par.edgeg = 0.2
            edge.par.edgeb = 0.1
        except Exception:
            pass
        try:
            edge.inputConnectors[0].connect(displace)
        except Exception:
            pass

        # ── Level TOP ────────────────────────────────────────────────
        level = effect.create(levelTOP, 'level1')
        level.nodeX = 600
        level.nodeY = 0
        try:
            level.par.opacity = 1.0
            level.par.brightness = 1.0
        except Exception:
            pass
        try:
            level.inputConnectors[0].connect(edge)
        except Exception:
            pass

        # ── Out TOP ──────────────────────────────────────────────────
        out = effect.create(outTOP, 'out1')
        out.nodeX = 800
        out.nodeY = 0
        try:
            out.inputConnectors[0].connect(level)
        except Exception:
            pass

        print(f"[WebUI Bootstrap] Created '{comp_name}' animated effect.")

    def _createMasterComp(self, project_path):
        """Creates the web_UI master COMP if it doesn't exist."""
        parent_comp = self.ownerComp.parent()
        master = parent_comp.op('web_UI')

        if master:
            master.nodeX = self.ownerComp.nodeX
            master.nodeY = self.ownerComp.nodeY - 200
            print("[WebUI Bootstrap] Master COMP 'web_UI' already exists. Skipping.")
            return

        master = parent_comp.create(baseCOMP, 'web_UI')
        master.nodeX = self.ownerComp.nodeX
        master.nodeY = self.ownerComp.nodeY - 200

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
        p = cpage.appendStr('Projectpath', label='Project Path')[0]
        p.val = project_path

        # Re-init extensions so master_ext initialises
        self._reinitExtensions(master)
        print("[WebUI Bootstrap] Created master COMP: web_UI")

    def _createPanelComp(self, project_path, page_name):
        """Creates a web_{page_name} panel COMP if it doesn't exist.
        
        Internal node layout:
        
        Web Layer:
          [web_page_path]  →  [web_render_out]
          (Web Render TOP)    (Null TOP — read by transitions via Select TOP)
          X=0, Y=-150         X=200, Y=0
        
        Data Layer:
          [panel_ext]         [parexec1]
          (Text DAT)          (ParExec DAT)
          X=0, Y=-350         X=250, Y=-350
        
          [button_event_data] →  [out_buttons]
          (Table DAT)             (Out DAT)
          X=0, Y=-500             X=250, Y=-500
        
        On-demand (created by panel_ext.py when td-effect streaming starts):
          [bg_stream_scale]   (Resolution TOP — scales effect for encoding)
        
        Background rendering:
          All background types (solid, gradient, image, video, td-effect)
          are rendered INSIDE the browser via CSS/HTML. The Web Render TOP
          captures the final result. For td-effect, frames from bg_effects
          are streamed to the browser via executeJavaScript (panel_ext.py).
        """
        parent_comp = self.ownerComp.parent()
        panel_name = f'web_{page_name}'
        panel = parent_comp.op(panel_name)

        if panel:
            print(f"[WebUI Bootstrap] Panel '{panel_name}' already exists. Skipping.")
            return

        # Count existing panels for horizontal positioning
        existing_panels = [
            c for c in parent_comp.findChildren(type=baseCOMP, depth=1)
            if c.name.startswith('web_') and c.name != 'web_UI'
        ]

        panel = parent_comp.create(baseCOMP, panel_name)
        # Vertical stacking: Pages laid out vertically, spaced 150px apart
        panel.nodeX = self.ownerComp.nodeX + 200
        panel.nodeY = self.ownerComp.nodeY - 500 - (len(existing_panels) * 150)

        # ── Extension: Inject panel_ext.py (synced to disk) ──────────
        ext_dat = panel.create(textDAT, 'panel_ext')
        ext_dat.nodeX = 0
        ext_dat.nodeY = -350
        script_path = os.path.join(project_path, 'td_python', 'panel_ext.py')
        if os.path.exists(script_path):
            ext_dat.par.file = script_path
            ext_dat.par.syncfile = True
            ext_dat.par.loadonstart = True
        else:
            panel_code = self._readScript(project_path, 'panel_ext.py')
            if panel_code:
                ext_dat.text = panel_code
        print(f"[WebUI Bootstrap] Injected panel_ext.py into {panel_name}.")

        # ── Custom parameters (Settings page) ────────────────────────
        cpage = panel.appendCustomPage('Settings')
        p_active = cpage.appendToggle('Active', label='Active')[0]

        p1 = cpage.appendStr('Projectpath', label='Project Path')[0]
        p1.startSection = True

        p2 = cpage.appendStr('Selectpage',  label='Select Page')[0]
        p3 = cpage.appendStr('Webrendertop', label='Web Render TOP')[0]

        p_active.val = True
        p1.val = project_path
        p1.readOnly = True
        p2.val = page_name
        p3.val = 'web_page_path'

        # ── Web Render TOP (the CEF browser instance) ────────────────
        webtop = panel.create(webrenderTOP, 'web_page_path')
        webtop.nodeX = 0
        webtop.nodeY = -150

        url_str = (f"file:///{project_path.replace(chr(92), '/').replace(' ', '%20')}"
                   f"/pages/{page_name}/index.html")
        webtop.par.url = url_str
        webtop.par.active.expr = 'parent().par.Active'
        # Dynamic resolution: match the plugin container (web_plugIn)
        try:
            webtop.par.resolutionw.expr = 'parent().parent().width'
            webtop.par.resolutionh.expr = 'parent().parent().height'
        except Exception:
            pass

        # ── Null TOP (clean render output) ───────────────────────────
        null_top = panel.create(nullTOP, 'web_render_out')
        null_top.nodeX = 200
        null_top.nodeY = 0
        null_top.inputConnectors[0].connect(webtop)

        # ── Set panel Background TOP ──────────────────────────────────
        # NOTE: No Out TOP needed — the transitions COMP reads this panel's
        # web_render_out directly via an internal Select TOP.
        try: panel.par.top = './web_render_out'
        except: pass

        # ── Set extension reference ──────────────────────────────────
        panel.par.extension1 = "me.op('panel_ext').module.WebUIPanelExt(me)"
        panel.par.promoteextension1 = True

        # Re-init extensions so panel_ext runs Setup()
        self._reinitExtensions(panel)
        print(f"[WebUI Bootstrap] Created panel COMP: {panel_name}")

    def _createStartupDAT(self):
        """Creates the execute1 startup DAT in the parent network."""
        parent_comp = self.ownerComp.parent()
        startup = parent_comp.op('execute1')

        # Ensure compile_status is placed on top of webUI_Bootstrap
        c_status = parent_comp.op('compile_status')
        if c_status:
            c_status.nodeX = self.ownerComp.nodeX
            c_status.nodeY = self.ownerComp.nodeY + 150

        if startup:
            startup.nodeX = self.ownerComp.nodeX + 200
            startup.nodeY = self.ownerComp.nodeY + 150
            print("[WebUI Bootstrap] execute1 DAT already exists. Skipping.")
            return

        startup = parent_comp.create(executeDAT, 'execute1')
        startup.nodeX = self.ownerComp.nodeX + 200
        startup.nodeY = self.ownerComp.nodeY + 150

        code = (
            "def onStart():\n"
            "    '''Registers all Web Render TOPs with the master on startup.'''\n"
            "    master = op('web_UI')\n"
            "    if not master or not hasattr(master.ext, 'WebUIMasterExt'):\n"
            "        print('[WebUI Startup] Master extension not ready.')\n"
            "        return\n\n"
            "    master.ext.WebUIMasterExt.BuildParameters()\n\n"
            "    # Auto-register all web_ panels with the master\n"
            "    for comp in parent().findChildren(depth=1):\n"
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

    def _createTransitionChain(self, pages):
        """Creates a SINGLE transition COMP + output preview, NO physical wires.

        Architecture:
          transitions/          (baseCOMP — self-contained, NO input connectors)
            ├── select_current  (Select TOP → reads active page panel)
            ├── select_next     (Select TOP → reads target page panel)
            ├── blend network   (Cross/Transform/Switch/Select → out1)
            └── out1            (Out TOP)
          transitions_out       (Null TOP — wired to transitions output for preview)

        Page panels are read via Select TOPs inside the transitions COMP.
        No physical wires between panels and transitions.
        """
        parent_comp = self.ownerComp.parent()
        project_path = self.ownerComp.par.Projectpath.eval()

        if len(pages) < 2:
            print("[WebUI Bootstrap] Only 1 page — no transitions needed.")
            return

        # ── 1. Create SINGLE transitions COMP ──
        trans_name = 'transitions'
        trans = parent_comp.op(trans_name)
        if not trans:
            trans = parent_comp.create(baseCOMP, trans_name)
            trans.nodeX = self.ownerComp.nodeX + 450
            trans.nodeY = self.ownerComp.nodeY - 575

            # Inject transition_ext.py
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

        # ── 2. Create transitions_out (Null TOP — simple preview of output) ──
        null_name = 'transitions_out'
        t_null = parent_comp.op(null_name)
        if not t_null:
            t_null = parent_comp.create(nullTOP, null_name)
            t_null.viewer = True
            t_null.nodeX = trans.nodeX + 200
            t_null.nodeY = trans.nodeY

        # ── 3. Deferred initialization ──
        trans_path = trans.path

        # Wire transitions_out ← transitions output (simple preview)
        wire_code = (
            f"_t = op('{trans_path}')\n"
            f"_n = op('{parent_comp.path}/{null_name}')\n"
            f"if _t and _n:\n"
            f"    try:\n"
            f"        _n.inputConnectors[0].connect(_t.outputConnectors[0])\n"
            f"        print('[Bootstrap] {null_name} wired to transitions output')\n"
            f"    except Exception as e:\n"
            f"        print('[Bootstrap] {null_name} wire error: ' + str(e))\n"
        )
        run(wire_code, delayFrames=35, delayRef=trans)

        # Pass page list for nav context
        pages_repr = repr(pages)
        nav_code = (
            f"_t = op('{trans_path}')\n"
            f"if _t and hasattr(_t.ext, 'WebUITransitionExt'):\n"
            f"    _t.ext.WebUITransitionExt.SetNavMap({pages_repr})\n"
        )
        run(nav_code, delayFrames=40, delayRef=trans)

        # Set background TOP
        parent_path = parent_comp.path
        init_bg_code = (
            f"_p = op('{parent_path}')\n"
            f"if _p:\n"
            f"    _p.par.top = './{null_name}'\n"
            f"    print('[Bootstrap] Background TOP \u2192 ./{null_name}')\n"
        )
        run(init_bg_code, delayFrames=45, delayRef=parent_comp)

        arrow = ' \u2192 '
        chain_str = arrow.join(pages)
        print(f"[WebUI Bootstrap] Created transitions COMP for {len(pages)} pages: {chain_str}")

    # ------------------------------------------------------------------ #
    #   TRANSITION EFFECTS CONTAINER
    # ------------------------------------------------------------------ #

    def _createTransitionEffectsComp(self, project_path):
        """Creates the transition_effects container COMP for custom transitions.

        This COMP acts as a container where users create/clone transition
        effect COMPs. Each child baseCOMP with an out1 (Out TOP) is
        auto-detected as a valid effect.

        Layout:
          [transition_effect_ext]  (Text DAT — synced to disk)
          X=0, Y=-200

          [iris_wipe/]            (baseCOMP — template effect)
            ├── select_current    (Select TOP)
            ├── select_next       (Select TOP)
            ├── select_fraction   (Select CHOP)
            ├── circle_mask       (Circle TOP)
            ├── iris_matte        (Matte TOP)
            └── out1              (Out TOP)

        Preserved across Rebuild() — user effects are not destroyed.
        """
        parent_comp = self.ownerComp.parent()
        te = parent_comp.op('transition_effects')

        if te:
            # Reposition but don't recreate
            te.nodeX = self.ownerComp.nodeX - 200
            te.nodeY = self.ownerComp.nodeY - 700
            print("[WebUI Bootstrap] transition_effects already exists. Skipping.")
            return

        te = parent_comp.create(baseCOMP, 'transition_effects')
        te.nodeX = self.ownerComp.nodeX - 200
        te.nodeY = self.ownerComp.nodeY - 700

        # ── Extension: Inject transition_effect_ext.py (synced to disk) ──
        ext_dat = te.create(textDAT, 'transition_effect_ext')
        ext_dat.nodeX = 0
        ext_dat.nodeY = -200
        ext_dat.par.extension = 'py'
        ext_dat.par.language = 'python'
        ext_dat.viewer = False
        script_path = os.path.join(project_path, 'td_python', 'transition_effect_ext.py')
        if os.path.exists(script_path):
            ext_dat.par.file = script_path
            ext_dat.par.syncfile = True
            ext_dat.par.loadonstart = True
        else:
            code = self._readScript(project_path, 'transition_effect_ext.py')
            if code:
                ext_dat.text = code

        te.par.extension1 = "me.op('transition_effect_ext').module.TransitionEffectContainerExt(me)"
        te.par.promoteextension1 = True

        # ── Create example effects ──
        self._createIrisWipeEffect(te)
        self._createPixelateEffect(te)

        self._reinitExtensions(te)
        print("[WebUI Bootstrap] Created transition_effects container with example effects.")

    def _createIrisWipeEffect(self, container):
        """Creates an iris wipe effect inside transition_effects.

        Chain:
          [select_current] ─────────────────→ [iris_matte] → [out1]
          [select_next]    ─────────────────→/
          [circle_mask]    (radius by frac) →/

        select_fraction (Select CHOP) drives circle_mask radius.
        """
        comp_name = 'iris_wipe'
        if container.op(comp_name):
            return  # Already exists

        effect = container.create(baseCOMP, comp_name)
        effect.nodeX = 0
        effect.nodeY = 0

        # ── Resolution expression helper ──
        def _setRes(top):
            try:
                top.par.resolutionw.expr = "parent().parent().parent().width"
                top.par.resolutionh.expr = "parent().parent().parent().height"
            except Exception:
                pass

        # ── Select TOPs: read pages from transitions COMP ──
        sel_cur = effect.create(selectTOP, 'select_current')
        sel_cur.nodeX = 0; sel_cur.nodeY = 0
        sel_cur.par.top = '../../transitions/select_current'

        sel_nxt = effect.create(selectTOP, 'select_next')
        sel_nxt.nodeX = 0; sel_nxt.nodeY = -150
        sel_nxt.par.top = '../../transitions/select_next'

        # ── Select CHOP: read timer fraction ──
        sel_frac = effect.create(selectCHOP, 'select_fraction')
        sel_frac.nodeX = 0; sel_frac.nodeY = -300
        sel_frac.par.chop = '../../transitions/timer1'

        # ── Circle TOP: iris mask (radius driven by fraction) ──
        circle = effect.create(circleTOP, 'circle_mask')
        circle.nodeX = 200; circle.nodeY = -300
        circle.par.softness = 0.1
        try:
            circle.par.radius1.expr = (
                "(op('select_fraction')[0] * 1.5) "
                "if op('select_fraction') and op('select_fraction').numChans > 0 else 0"
            )
            circle.par.radius2.expr = (
                "(op('select_fraction')[0] * 1.5) "
                "if op('select_fraction') and op('select_fraction').numChans > 0 else 0"
            )
        except Exception:
            pass
        _setRes(circle)

        # ── Matte TOP: combines pages via circle mask ──
        matte = effect.create(matteTOP, 'iris_matte')
        matte.nodeX = 400; matte.nodeY = -150
        try: matte.inputConnectors[0].connect(sel_nxt)
        except: pass
        try: matte.inputConnectors[1].connect(sel_cur)
        except: pass
        try: matte.inputConnectors[2].connect(circle)
        except: pass

        # ── Out TOP ──
        out = effect.create(outTOP, 'out1')
        out.nodeX = 600; out.nodeY = -150
        try: out.inputConnectors[0].connect(matte)
        except: pass

        print(f"[WebUI Bootstrap] Created '{comp_name}' transition effect.")

    def _createPixelateEffect(self, container):
        """Creates a pixelate dissolve effect inside transition_effects.

        Chain:
          [select_current] → [pixelate_cur] ─→ [crossfade] → [out1]
          [select_next]    → [pixelate_nxt] ─→/

        select_fraction (Select CHOP) drives resolution and crossfade.
        """
        comp_name = 'pixelate'
        if container.op(comp_name):
            return  # Already exists

        effect = container.create(baseCOMP, comp_name)
        effect.nodeX = 250
        effect.nodeY = 0

        # ── Select TOPs: read pages from transitions COMP ──
        sel_cur = effect.create(selectTOP, 'select_current')
        sel_cur.nodeX = 0; sel_cur.nodeY = 0
        sel_cur.par.top = '../../transitions/select_current'

        sel_nxt = effect.create(selectTOP, 'select_next')
        sel_nxt.nodeX = 0; sel_nxt.nodeY = -150
        sel_nxt.par.top = '../../transitions/select_next'

        # ── Select CHOP: read timer fraction ──
        sel_frac = effect.create(selectCHOP, 'select_fraction')
        sel_frac.nodeX = 0; sel_frac.nodeY = -300
        sel_frac.par.chop = '../../transitions/timer1'

        # ── Resolution TOP (current page — shrinks by fraction) ──
        res_cur = effect.create(resolutionTOP, 'pixelate_cur')
        res_cur.nodeX = 200; res_cur.nodeY = 0
        res_cur.par.outputresolution = 9  # Custom Resolution
        try:
            res_cur.par.resolutionw.expr = (
                "max(10, int((op('select_current').width or parent().parent().parent().width) "
                "* (1.0 - (op('select_fraction')[0] if op('select_fraction') "
                "and op('select_fraction').numChans > 0 else 0))))"
            )
            res_cur.par.resolutionh.expr = (
                "max(10, int((op('select_current').height or parent().parent().parent().height) "
                "* (1.0 - (op('select_fraction')[0] if op('select_fraction') "
                "and op('select_fraction').numChans > 0 else 0))))"
            )
        except Exception:
            pass
        try: res_cur.inputConnectors[0].connect(sel_cur)
        except: pass

        # ── Resolution TOP (next page — grows by fraction) ──
        res_nxt = effect.create(resolutionTOP, 'pixelate_nxt')
        res_nxt.nodeX = 200; res_nxt.nodeY = -150
        res_nxt.par.outputresolution = 9  # Custom Resolution
        try:
            res_nxt.par.resolutionw.expr = (
                "max(10, int((op('select_current').width or parent().parent().parent().width) "
                "* (op('select_fraction')[0] if op('select_fraction') "
                "and op('select_fraction').numChans > 0 else 0)))"
            )
            res_nxt.par.resolutionh.expr = (
                "max(10, int((op('select_current').height or parent().parent().parent().height) "
                "* (op('select_fraction')[0] if op('select_fraction') "
                "and op('select_fraction').numChans > 0 else 0)))"
            )
        except Exception:
            pass
        try: res_nxt.inputConnectors[0].connect(sel_nxt)
        except: pass

        # ── Cross TOP: blend the two pixelated versions ──
        cross = effect.create(crossTOP, 'crossfade')
        cross.nodeX = 400; cross.nodeY = -75
        try:
            cross.par.cross.expr = (
                "op('select_fraction')[0] if op('select_fraction') "
                "and op('select_fraction').numChans > 0 else 0"
            )
        except Exception:
            pass
        try: cross.inputConnectors[0].connect(res_cur)
        except: pass
        try: cross.inputConnectors[1].connect(res_nxt)
        except: pass

        # ── Out TOP ──
        out = effect.create(outTOP, 'out1')
        out.nodeX = 600; out.nodeY = -75
        try: out.inputConnectors[0].connect(cross)
        except: pass

        print(f"[WebUI Bootstrap] Created '{comp_name}' transition effect.")

    # ------------------------------------------------------------------ #
    #   ANALYTICS COMP
    # ------------------------------------------------------------------ #

    def _createAnalyticsComp(self, project_path):
        """Creates the analytics COMP at project1 level for session tracking."""
        parent_comp = self.ownerComp.parent()

        analytics = parent_comp.op('analytics')
        if analytics:
            analytics.nodeX = self.ownerComp.nodeX
            analytics.nodeY = self.ownerComp.nodeY - 350
            
        if not analytics:
            analytics = parent_comp.create(baseCOMP, 'analytics')
            analytics.nodeX = self.ownerComp.nodeX
            analytics.nodeY = self.ownerComp.nodeY - 350
            print("[WebUI Bootstrap] Created analytics COMP")

        # Sync analytics_ext.py
        ext_dat = analytics.op('analytics_ext')
        if not ext_dat:
            ext_dat = analytics.create(textDAT, 'analytics_ext')
            ext_dat.nodeX = 0; ext_dat.nodeY = 0

        script_path = os.path.join(project_path, 'td_python', 'analytics_ext.py')
        if os.path.exists(script_path):
            try:
                ext_dat.par.file = script_path
                ext_dat.par.syncfile = True
                ext_dat.par.loadonstart = True
            except Exception as e:
                print(f"[WebUI Bootstrap] analytics_ext sync error: {e}")

        # Set extension (same pattern as master/panel COMPs)
        try:
            analytics.par.extension1 = "me.op('analytics_ext').module.WebUIAnalyticsExt(me)"
            analytics.par.promoteextension1 = True
            analytics.par.reinitextensions.pulse()
        except Exception as e:
            print(f"[WebUI Bootstrap] Analytics extension error: {e}")

        # Set export path to project_path/analytical_data (deferred so pars exist)
        export_path = os.path.join(project_path, 'analytical_data')
        analytics_path = analytics.path
        run(
            f"_a = op('{analytics_path}')\n"
            f"if _a and hasattr(_a.par, 'Exportpath'):\n"
            f"    _a.par.Exportpath = '{export_path.replace(chr(92), '/')}'\n"
            f"    print('[WebUI Bootstrap] Analytics export path set.')\n",
            delayFrames=20, delayRef=analytics
        )

        print("[WebUI Bootstrap] Analytics COMP configured.")
