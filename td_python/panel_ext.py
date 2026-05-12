"""
============================================================================
TouchDesigner Web UI Plugin - Panel Extension (panel_ext.py)
============================================================================
Drop this extension onto the Container COMP that houses your Web Render TOP.

REQUIRED CUSTOM PARAMETERS ON THIS COMP (create these manually BEFORE loading):
  - Projectpath  (Str)   : Root path of the WEB Template project folder
  - Selectpage   (Str)   : The currently loaded page folder name (e.g. "start_page")
  - Webrendertop (Str)   : Relative path to the Web Render TOP inside this COMP (e.g. "webrender1")

HOW IT WORKS:
  1. When the web page finishes loading, it sends a "schema:{...}" message via cefQuery.
  2. This extension receives it in OnCefQuery(), parses it, and auto-creates
     Custom Parameter pages (Content, Positions, Animations) with text fields,
     sliders, and menus for every element on the page.
  3. When the user changes any of these auto-generated parameters, 
     onParValueChange() fires, pushing the new value to the web page in 
     real-time via executeJavaScript AND persisting it to content.json.
============================================================================
"""

import json
import os
import td


class WebUIPanelExt:

    # ------------------------------------------------------------------ #
    #   SETUP
    # ------------------------------------------------------------------ #
    
    def __init__(self, ownerComp):
        self.ownerComp = ownerComp
        self._schema = None               # Cached schema from the last page load
        self._suppress_callbacks = False  # Guard to prevent loops during bulk updates
        self._web_client_dat = None       # Cached Web Client DAT reference
        print("[WebUI Panel] Extension initialized.")
        # Auto-setup: deferred by 5 frames so all OPs finish initialising first.
        # This creates/wires the Web Client DAT automatically — no manual steps needed.
        run("args[0].Setup()", self, delayFrames=5, delayRef=ownerComp)

    # ------------------------------------------------------------------ #
    #   AUTO-SETUP: Create and wire Web Client DAT automatically
    # ------------------------------------------------------------------ #

    def Setup(self):
        """
        FULLY AUTO-WIRES this COMP — zero manual operator creation needed.

        Called automatically from __init__ (deferred by 5 frames).
        Safe to call again at any time from the textport:
            op('web_page').ext.WebUIPanelExt.Setup()

        Creates / wires (skips any that already exist):
          1. Web Render TOP       — detected automatically from children
          2. ws_bridge DAT        — WebSocket server (JS → OnCefQuery())
          3. parexec1 DAT         — routes parameter changes to onParValueChange()
          4. panel_interactions   — Panel CHOP: captures mouse UV from this COMP
          5. filter               — Filter CHOP: smooths the raw mouse data
          6. out_web              — Out CHOP: exposes channels to chopexec1
          7. chopexec1 DAT        — calls interactMouse() on the Web Render TOP
        """
        # ================================================================= #
        # STEP 1 — Locate (or auto-detect) the Web Render TOP
        # ================================================================= #
        web_top = self._getWebRenderTop()
        if not web_top:
            for child in self.ownerComp.children:
                try:
                    if child.OPType == 'webRenderTOP':
                        web_top = child
                        if hasattr(self.ownerComp.par, 'Webrendertop'):
                            self.ownerComp.par.Webrendertop = child.name
                        print(f"[WebUI Panel] Setup: Auto-detected Web Render TOP: '{child.name}'")
                        break
                except Exception:
                    continue

        if not web_top:
            print("[WebUI Panel] Setup: No Web Render TOP found. Create one and re-run Setup().")
            return False

        web_top_name = web_top.name

        # ================================================================= #
        # STEP 2 — ws_bridge DAT: WebSocket server for JS → OnCefQuery()
        # ================================================================= #
        found_ws = self.ownerComp.findChildren(type=td.websocketDAT, depth=1)
        ws_bridge = found_ws[0] if found_ws else None

        if not ws_bridge:
            try:
                ws_bridge = self.ownerComp.create(td.websocketDAT, 'ws_bridge')
                ws_bridge.par.network = 'server' # set to server mode
                ws_bridge.par.port = 9980
                print("[WebUI Panel] Setup: ws_bridge (WebSocket DAT) created on port 9980.")
            except Exception as e:
                print(f"[WebUI Panel] Setup: Could not create WebSocket DAT: {e}")
                return False

        # Ensure we have the callbacks textDAT
        found_cbs = self.ownerComp.findChildren(type=td.textDAT, name='ws_callbacks', depth=1)
        ws_cbs = found_cbs[0] if found_cbs else None

        if not ws_cbs:
            try:
                ws_cbs = self.ownerComp.create(td.textDAT, 'ws_callbacks')
                print("[WebUI Panel] Setup: ws_callbacks (Text DAT) created.")
            except Exception as e:
                print(f"[WebUI Panel] Setup: Could not create ws_callbacks DAT: {e}")
                return False

        _ws_code = (
            "def onReceiveText(dat, rowIndex, message, bytes):\n"
            "    panel_comp = dat.parent()\n"
            "    if hasattr(panel_comp.ext, 'WebUIPanelExt'):\n"
            "        panel_comp.ext.WebUIPanelExt.OnCefQuery(message)\n"
            "    return\n"
        )
        try:
            if 'onReceiveText' not in (ws_cbs.text or ''):
                ws_cbs.text = _ws_code
                print("[WebUI Panel] Setup: onReceiveText callback written.")
        except Exception as e:
            print(f"[WebUI Panel] Setup: Could not write WebSocket callback: {e}")

        try:
            ws_bridge.par.callbacks = ws_cbs.name
        except Exception as e:
            print(f"[WebUI Panel] Setup: Could not assign callbacks to ws_bridge: {e}")
            
        try:
            for _pn in ('dat', 'Dat'):
                if hasattr(web_top.par, _pn):
                    setattr(web_top.par, _pn, '') # Clear any erroneous webclient1 binding
                    break
        except Exception:
            pass

        # ================================================================= #
        # STEP 3 — parexec1 DAT: routes parameter changes to onParValueChange()
        # ================================================================= #
        found_pe = self.ownerComp.findChildren(type=td.parameterexecuteDAT, depth=1)
        par_exec = found_pe[0] if found_pe else None

        if not par_exec:
            try:
                par_exec = self.ownerComp.create(td.parameterexecuteDAT, 'parexec1')
                print("[WebUI Panel] Setup: parexec1 (Parameter Execute DAT) created.")
            except Exception as e:
                print(f"[WebUI Panel] Setup: Could not create parexec1: {e}")

        if par_exec:
            _parexec_code = (
                "def onValueChange(par, prev):\n"
                "    if hasattr(par.owner.ext, 'WebUIPanelExt'):\n"
                "        par.owner.ext.WebUIPanelExt.onParValueChange(par, prev)\n"
                "    return\n"
                "\n"
                "def onPulse(par):\n"
                "    if hasattr(par.owner.ext, 'WebUIPanelExt'):\n"
                "        par.owner.ext.WebUIPanelExt.onParValueChange(par, None)\n"
                "    return\n"
            )
            try:
                if 'WebUIPanelExt' not in (par_exec.text or ''):
                    par_exec.text = _parexec_code
                    print("[WebUI Panel] Setup: parexec1 callbacks written.")
            except Exception as e:
                print(f"[WebUI Panel] Setup: Could not write parexec1: {e}")
            # Set the parexec DAT to watch this COMP's parameters
            # TD API: par.op = operator to watch, par.pars = which pars ('*' = all)
            try:
                par_exec.par.op = self.ownerComp.path
            except Exception:
                pass
            try:
                par_exec.par.pars = '*'
            except Exception:
                pass
            for _flag in ('valuechange', 'pulse'):
                try:
                    setattr(par_exec.par, _flag, True)
                except Exception:
                    pass

        # ================================================================= #
        # STEP 4 — panel_interactions (Panel CHOP): capture mouse UV
        # ================================================================= #
        found_panel = self.ownerComp.findChildren(type=td.panelCHOP, depth=1)
        panel_chop = found_panel[0] if found_panel else None

        if not panel_chop:
            try:
                panel_chop = self.ownerComp.create(td.panelCHOP, 'panel_interactions')
                # TD API: par.component = which panel COMP to monitor
                #         par.select = which panel values to output as channels
                try:
                    panel_chop.par.component = self.ownerComp.path
                except Exception:
                    pass
                try:
                    panel_chop.par.select = 'insideu insidev lselect'
                except Exception:
                    pass
                print("[WebUI Panel] Setup: panel_interactions (Panel CHOP) created.")
            except Exception as e:
                print(f"[WebUI Panel] Setup: Could not create Panel CHOP: {e}")

        # ================================================================= #
        # STEP 5 — filter (Filter CHOP): smooth the raw mouse data
        # ================================================================= #
        found_filter = self.ownerComp.findChildren(type=td.filterCHOP, depth=1)
        filter_chop = found_filter[0] if found_filter else None

        if not filter_chop and panel_chop:
            try:
                filter_chop = self.ownerComp.create(td.filterCHOP, 'filter')
                filter_chop.inputConnectors[0].connect(panel_chop)
                print("[WebUI Panel] Setup: filter (Filter CHOP) created and wired.")
            except Exception as e:
                print(f"[WebUI Panel] Setup: Could not create Filter CHOP: {e}")

        # ================================================================= #
        # STEP 6 — out_web (Out CHOP): named output chopexec1 references
        # ================================================================= #
        found_out = self.ownerComp.findChildren(type=outCHOP, depth=1)
        out_chop = found_out[0] if found_out else None
        _upstream = filter_chop or panel_chop

        if not out_chop and _upstream:
            try:
                out_chop = self.ownerComp.create(outCHOP, 'out_web')
                out_chop.inputConnectors[0].connect(_upstream)
                print("[WebUI Panel] Setup: out_web (Out CHOP) created and wired.")
            except Exception as e:
                print(f"[WebUI Panel] Setup: Could not create Out CHOP: {e}")

        # ================================================================= #
        # STEP 7 — chopexec1 DAT: calls interactMouse() on the Web Render TOP
        # ================================================================= #
        found_ce = self.ownerComp.findChildren(type=td.chopexecuteDAT, depth=1)
        chop_exec = found_ce[0] if found_ce else None

        if not chop_exec:
            try:
                chop_exec = self.ownerComp.create(td.chopexecuteDAT, 'chopexec1')
                print("[WebUI Panel] Setup: chopexec1 (CHOP Execute DAT) created.")
            except Exception as e:
                print(f"[WebUI Panel] Setup: Could not create chopexec1: {e}")

        if chop_exec:
            _chopexec_code = (
                "# Mouse Interaction Bridge\n"
                "# Routes Panel CHOP mouse UV into the Web Render TOP interactMouse().\n"
                "# insideu/insidev are normalised [0..1] screen coordinates.\n"
                "\n"
                "def onValueChange(channel, sampleIndex, val, prev):\n"
                "    try:\n"
                f"        chop = op('out_web')\n"
                f"        web  = op('{web_top_name}')\n"
                "        if chop and web:\n"
                "            u = chop['insideu'][0] if chop['insideu'] else 0\n"
                "            v = chop['insidev'][0] if chop['insidev'] else 0\n"
                "            web.interactMouse(u, v)\n"
                "    except Exception:\n"
                "        pass\n"
                "    return\n"
                "\n"
                "def onOffToOn(channel, sampleIndex, val, prev):\n"
                "    try:\n"
                f"        chop = op('out_web')\n"
                f"        web  = op('{web_top_name}')\n"
                "        if chop and web:\n"
                "            u = chop['insideu'][0] if chop['insideu'] else 0\n"
                "            v = chop['insidev'][0] if chop['insidev'] else 0\n"
                "            web.interactMouse(u, v, leftClick=True)\n"
                "    except Exception:\n"
                "        pass\n"
                "    return\n"
                "\n"
                "def onOnToOff(channel, sampleIndex, val, prev):\n"
                "    try:\n"
                f"        chop = op('out_web')\n"
                f"        web  = op('{web_top_name}')\n"
                "        if chop and web:\n"
                "            u = chop['insideu'][0] if chop['insideu'] else 0\n"
                "            v = chop['insidev'][0] if chop['insidev'] else 0\n"
                "            web.interactMouse(u, v)\n"
                "    except Exception:\n"
                "        pass\n"
                "    return\n"
            )
            try:
                if 'interactMouse' not in (chop_exec.text or ''):
                    chop_exec.text = _chopexec_code
                    print("[WebUI Panel] Setup: chopexec1 mouse callbacks written.")
            except Exception as e:
                print(f"[WebUI Panel] Setup: Could not write chopexec1: {e}")
            try:
                chop_exec.par.chop = 'out_web'
            except Exception:
                pass
            for _flag in ('valuechange', 'offtoon', 'ontooff'):
                try:
                    setattr(chop_exec.par, _flag, True)
                except Exception:
                    pass

        # ================================================================= #
        # DONE
        # ================================================================= #
        print(
            "[WebUI Panel] Setup complete:\n"
            f"  1. Web Render TOP : {web_top_name}\n"
            f"  2. webclient1     : {web_client.name if web_client else 'FAILED'}\n"
            f"  3. parexec1       : {par_exec.name if par_exec else 'FAILED'}\n"
            f"  4. Panel CHOP     : {panel_chop.name if panel_chop else 'FAILED'}\n"
            f"  5. Filter CHOP    : {filter_chop.name if filter_chop else 'FAILED'}\n"
            f"  6. Out CHOP       : {out_chop.name if out_chop else 'FAILED'}\n"
            f"  7. chopexec1      : {chop_exec.name if chop_exec else 'FAILED'}"
        )
        return True

    # ------------------------------------------------------------------ #
    #   HELPER: Resolve paths and operator references
    # ------------------------------------------------------------------ #

    def _getProjectPath(self):
        """Returns the project root folder path."""
        return self.ownerComp.par.Projectpath.eval()

    def _getPageJsonPath(self):
        """Returns the absolute path to the current page's content.json."""
        project = self._getProjectPath()
        page = self.ownerComp.par.Selectpage.eval()
        if not project or not page:
            return None
        return os.path.join(project, 'pages', page, 'content.json')

    def _getWebRenderTop(self):
        """
        Returns the Web Render TOP operator reference.
        First checks the Webrendertop custom parameter; if empty or invalid,
        falls back to scanning direct children for any webrender OP.
        """
        name = ''
        try:
            name = self.ownerComp.par.Webrendertop.eval()
        except Exception:
            pass

        if name:
            op_ref = self.ownerComp.op(name)
            if op_ref:
                return op_ref

        # Fallback: scan children
        for child in self.ownerComp.children:
            try:
                if child.OPType == 'webRenderTOP':
                    return child
            except Exception:
                continue
        return None

    def _execJS(self, js_code):
        """Safely executes JavaScript on the Web Render TOP."""
        web = self._getWebRenderTop()
        if web:
            try:
                web.executeJavaScript(js_code)
            except Exception as e:
                print(f"[WebUI Panel] JS exec error: {e}")
        else:
            print("[WebUI Panel] Warning: Web Render TOP not found.")

    def _readPageJson(self):
        """Reads and returns the current page's content.json as a dict."""
        path = self._getPageJsonPath()
        if not path or not os.path.exists(path):
            return {}
        try:
            with open(path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"[WebUI Panel] Error reading JSON: {e}")
            return {}

    def _writePageJson(self, data):
        """Writes a dict back to the current page's content.json."""
        path = self._getPageJsonPath()
        if not path:
            return
        try:
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=4, ensure_ascii=False)
        except Exception as e:
            print(f"[WebUI Panel] Error writing JSON: {e}")

    # ------------------------------------------------------------------ #
    #   SCHEMA → CUSTOM PARAMETERS (The core auto-builder)
    # ------------------------------------------------------------------ #
    
    def BuildParametersFromSchema(self, schema_dict):
        """
        Dynamically creates Custom Parameter pages on this COMP based on
        the schema received from the web page's getSchema() call.
        
        Creates:
          - "Content" page  → one String par for each header/body/button/media element
          - "Positions" page → X/Y Float pars for each positionable element
          - "Animations" page → String pars for each animation variable
          - "Page Settings" page → Background override menu + page-level toggles
        """
        self._schema = schema_dict
        data = self._readPageJson()
        
        # Suppress value-change callbacks while we bulk-create parameters
        self._suppress_callbacks = True
        
        try:
            # ---- Destroy old auto-generated pages (keep built-in ones) ---- #
            auto_page_names = ['Content', 'Positions', 'Animations', 'Pagesettings', 'Buttons']
            for page_name in auto_page_names:
                try:
                    existing = self.ownerComp.customPages
                    for p in existing:
                        if p.name.lower() == page_name.lower():
                            p.destroy()
                except Exception:
                    pass

            # ====================== CONTENT PAGE ========================= #
            content_page = self.ownerComp.appendCustomPage('Content')
            elements = schema_dict.get('elements', {})
            content_data = data.get('content', {})
            
            # Collect all element IDs across all type groups
            all_ids = []
            for type_group in ['headers', 'bodies', 'buttons', 'media']:
                ids = elements.get(type_group, [])
                all_ids.extend(ids)
            
            for elem_id in all_ids:
                # Create a String parameter for each element
                par = content_page.appendStr(
                    self._sanitizeParName(elem_id),
                    label=elem_id
                )
                # Pre-fill with the value from content.json if it exists
                default_val = content_data.get(elem_id, '')
                if len(par) > 0:
                    par[0].default = str(default_val)
                    par[0].val = str(default_val)

            # ===================== POSITIONS PAGE ======================== #
            positions_page = self.ownerComp.appendCustomPage('Positions')
            pos_data = data.get('positions', {})
            
            for elem_id in all_ids:
                pos = pos_data.get(elem_id, {'x': 0, 'y': 0})
                
                # X position
                par_x = positions_page.appendFloat(
                    self._sanitizeParName(elem_id) + 'x',
                    label=f"{elem_id} X"
                )
                if len(par_x) > 0:
                    par_x[0].default = float(pos.get('x', 0))
                    par_x[0].val = float(pos.get('x', 0))
                    par_x[0].min = -2000
                    par_x[0].max = 2000
                    par_x[0].clampMin = False
                    par_x[0].clampMax = False
                
                # Y position
                par_y = positions_page.appendFloat(
                    self._sanitizeParName(elem_id) + 'y',
                    label=f"{elem_id} Y"
                )
                if len(par_y) > 0:
                    par_y[0].default = float(pos.get('y', 0))
                    par_y[0].val = float(pos.get('y', 0))
                    par_y[0].min = -2000
                    par_y[0].max = 2000
                    par_y[0].clampMin = False
                    par_y[0].clampMax = False

            # ==================== ANIMATIONS PAGE ======================== #
            animations_page = self.ownerComp.appendCustomPage('Animations')
            anim_data = data.get('animations', {})
            
            for anim_key, anim_val in anim_data.items():
                par = animations_page.appendStr(
                    self._sanitizeParName(anim_key),
                    label=anim_key
                )
                if len(par) > 0:
                    par[0].default = str(anim_val)
                    par[0].val = str(anim_val)

            # ================= PAGE SETTINGS PAGE ======================== #
            settings_page = self.ownerComp.appendCustomPage('Pagesettings')
            
            # Background type override (per-page)
            bg_types = ['inherit', 'solid', 'gradient', 'animated-gradient', 'image', 'video', 'particles']
            par_bg = settings_page.appendMenu(
                'Pagebgtype',
                label='Background Type'
            )
            if len(par_bg) > 0:
                par_bg[0].menuNames = bg_types
                par_bg[0].menuLabels = [t.title() for t in bg_types]
                par_bg[0].default = 'inherit'
                par_bg[0].val = 'inherit'

            # Components display (read-only info)
            components = schema_dict.get('components', [])
            if components:
                comp_list = ', '.join([f"{c['type']}({c['id']})" for c in components])
                par_info = settings_page.appendStr(
                    'Componentlist',
                    label='Components (Read-Only)'
                )
                if len(par_info) > 0:
                    par_info[0].default = comp_list
                    par_info[0].val = comp_list
                    par_info[0].readOnly = True

            # =================== BUTTONS PAGE ============================ #
            buttons_page = self.ownerComp.appendCustomPage('Buttons')
            
            # Pulse: fires every time ANY button is clicked
            buttons_page.appendPulse(
                'Buttonpressed',
                label='Button Pressed'
            )
            
            # Read-only: shows the data-td-id of the last clicked button
            par_bid = buttons_page.appendStr(
                'Lastbuttonid',
                label='Last Button ID (Read-Only)'
            )
            if len(par_bid) > 0:
                par_bid[0].default = ''
                par_bid[0].val = ''
                par_bid[0].readOnly = True
            
            # Read-only: shows the target page name (empty for pulse-only buttons)
            par_tp = buttons_page.appendStr(
                'Targetpage',
                label='Target Page (Read-Only)'
            )
            if len(par_tp) > 0:
                par_tp[0].default = ''
                par_tp[0].val = ''
                par_tp[0].readOnly = True

            print(f"[WebUI Panel] Built {len(all_ids)} content params, "
                  f"{len(all_ids)} position pairs, "
                  f"{len(anim_data)} animation params, "
                  f"+ button event controls.")

        finally:
            self._suppress_callbacks = False

    def _sanitizeParName(self, name):
        """
        Converts a data-td-id like 'section_1_title' into a valid
        TouchDesigner parameter name like 'Section1title'.
        TD par names: alphanumeric only, must start with uppercase letter.
        """
        # Remove underscores and make CamelCase
        parts = name.split('_')
        camel = ''.join(part.capitalize() for part in parts)
        # Remove any remaining non-alphanumeric chars
        clean = ''.join(c for c in camel if c.isalnum())
        # Ensure starts with uppercase letter
        if clean and not clean[0].isalpha():
            clean = 'P' + clean
        return clean

    def _parNameToJsonKey(self, par_name):
        """
        Reverse lookup: given a sanitized par name, find the original
        data-td-id from the cached schema. Falls back to a best-effort
        CamelCase→snake_case conversion.
        """
        if self._schema:
            elements = self._schema.get('elements', {})
            for type_group in ['headers', 'bodies', 'buttons', 'media']:
                for elem_id in elements.get(type_group, []):
                    if self._sanitizeParName(elem_id) == par_name:
                        return elem_id
        
        # Fallback: convert CamelCase back to snake_case
        result = ''
        for i, c in enumerate(par_name):
            if c.isupper() and i > 0:
                result += '_'
            result += c.lower()
        return result

    # ------------------------------------------------------------------ #
    #   PARAMETER VALUE CHANGE HANDLER
    # ------------------------------------------------------------------ #

    def onParValueChange(self, par, prev):
        """
        Called by TouchDesigner whenever ANY custom parameter on this COMP changes.
        Routes the change to the correct JS API function and saves to disk.
        
        IMPORTANT: Wire this up in the COMP's callbacks:
          def onParValueChange(par, prev):
              ext.WebUIPanelExt.onParValueChange(par, prev)
        """
        if self._suppress_callbacks:
            return

        par_name = par.name
        new_value = par.eval()
        page = par.page.name.lower() if par.page else ''

        # ----- SELECTPAGE change → reload web page and refresh schema ----- #
        # When the user changes which page is loaded, auto-navigate the Web Render
        # TOP to the new page's index.html and request a fresh schema.
        if par_name == 'Selectpage':
            project = self._getProjectPath()
            if project and new_value:
                new_url = 'file:///' + os.path.join(
                    project, 'pages', new_value, 'index.html'
                ).replace('\\', '/')
                web_top = self._getWebRenderTop()
                if web_top:
                    try:
                        web_top.par.url = new_url
                        print(f"[WebUI Panel] Page changed → '{new_value}' | Loading: {new_url}")
                    except Exception as e:
                        print(f"[WebUI Panel] Could not set Web Render TOP URL: {e}")
            return

        # ----- CONTENT parameters → setContent() ----- #
        if page == 'content':
            json_key = self._parNameToJsonKey(par_name)
            payload = json.dumps({json_key: new_value})
            self._execJS(f"window.TDUI.setContent({payload})")
            
            # Persist to disk
            data = self._readPageJson()
            data.setdefault('content', {})[json_key] = new_value
            self._writePageJson(data)

        # ----- POSITIONS parameters → setPositions() ----- #
        elif page == 'positions':
            # Par names end in 'x' or 'y' (e.g. 'Maintitlex', 'Maintitley')
            axis = par_name[-1].lower()  # 'x' or 'y'
            base_par_name = par_name[:-1]
            json_key = self._parNameToJsonKey(base_par_name)
            
            # Read the companion axis value
            companion_axis = 'y' if axis == 'x' else 'x'
            companion_par_name = base_par_name + companion_axis
            companion_val = 0
            if hasattr(self.ownerComp.par, companion_par_name):
                companion_val = getattr(self.ownerComp.par, companion_par_name).eval()
            
            if axis == 'x':
                pos = {'x': float(new_value), 'y': float(companion_val)}
            else:
                pos = {'x': float(companion_val), 'y': float(new_value)}
            
            payload = json.dumps({json_key: pos})
            self._execJS(f"window.TDUI.setPositions({payload})")
            
            # Persist
            data = self._readPageJson()
            data.setdefault('positions', {})[json_key] = pos
            self._writePageJson(data)

        # ----- ANIMATION parameters → setAnimations() ----- #
        elif page == 'animations':
            json_key = self._parNameToJsonKey(par_name)
            payload = json.dumps({json_key: new_value})
            self._execJS(f"window.TDUI.setAnimations({payload})")
            
            # Persist
            data = self._readPageJson()
            data.setdefault('animations', {})[json_key] = new_value
            self._writePageJson(data)

        # ----- PAGE SETTINGS parameters ----- #
        elif page == 'pagesettings':
            if par_name == 'Pagebgtype' and new_value != 'inherit':
                bg_config = json.dumps({'type': new_value, 'config': {}})
                self._execJS(f"window.TDBackgrounds.init(null, {bg_config})")
                
                data = self._readPageJson()
                data['background'] = {'type': new_value, 'config': {}}
                self._writePageJson(data)



    # ================================================================== #
    #   WEBSOCKET QUERY HANDLER (Messages FROM the web page)
    # ================================================================== #

    def OnCefQuery(self, request):
        """
        Called when the WebSocket Server DAT receives a message from JavaScript.
        
        IMPORTANT: Wired automatically by Setup() in the ws_callbacks DAT:
          def onReceiveText(dat, rowIndex, message, bytes):
              dat.parent().ext.WebUIPanelExt.OnCefQuery(message)
        
        Expected messages:
          "schema:{...}"       → Auto-build parameters
          "tab_changed:..."    → Tab panel event
          "accordion_toggled:..."  → Accordion event
        """
        if request.startswith("schema:"):
            schema_json = request[len("schema:"):]
            try:
                schema_dict = json.loads(schema_json)
                print(f"[WebUI Panel] Schema received: "
                      f"{len(schema_dict.get('components', []))} components, "
                      f"{sum(len(v) for v in schema_dict.get('elements', {}).values())} elements.")
                self.BuildParametersFromSchema(schema_dict)
            except json.JSONDecodeError as e:
                print(f"[WebUI Panel] Schema parse error: {e}")
            
        elif request.startswith("button:"):
            # Format: "button:<button_id>:pulse" or "button:<button_id>:page:<page_name>"
            parts = request.split(":")
            button_id = parts[1] if len(parts) >= 2 else 'unknown'
            action = parts[2] if len(parts) >= 3 else 'pulse'
            target_page = parts[3] if len(parts) >= 4 and action == 'page' else ''
            
            print(f"[WebUI Panel] Button pressed: id={button_id}, action={action}, target={target_page}")
            
            # Update the read-only parameters so TD can see what was pressed
            self._suppress_callbacks = True
            try:
                if hasattr(self.ownerComp.par, 'Lastbuttonid'):
                    self.ownerComp.par.Lastbuttonid = button_id
                if hasattr(self.ownerComp.par, 'Targetpage'):
                    self.ownerComp.par.Targetpage = target_page
            finally:
                self._suppress_callbacks = False
            
            # Pulse the button-pressed parameter
            if hasattr(self.ownerComp.par, 'Buttonpressed'):
                self.ownerComp.par.Buttonpressed.pulse()

        elif request.startswith("tab_changed:"):
            parts = request.split(":")
            if len(parts) >= 4:
                panel_id, tab_id, tab_index = parts[1], parts[2], parts[3]
                print(f"[WebUI Panel] Tab changed: panel={panel_id}, tab={tab_id}, index={tab_index}")

        elif request.startswith("accordion_toggled:"):
            parts = request.split(":")
            if len(parts) >= 3:
                item_id, is_open = parts[1], parts[2]
                print(f"[WebUI Panel] Accordion toggled: item={item_id}, open={is_open}")

        else:
            print(f"[WebUI Panel] Unknown WS message: {request[:80]}")



    # ------------------------------------------------------------------ #
    #   MANUAL REFRESH
    # ------------------------------------------------------------------ #

    def Refresh(self):
        """
        Manually request the schema from the current page.
        Useful after hot-reloading HTML or if the auto-schema failed.
        """
        self._execJS("window.TDUI.getSchema()")
        print("[WebUI Panel] Schema refresh requested.")

