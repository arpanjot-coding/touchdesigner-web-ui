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
          2. (Removed) ws_bridge DAT is now hosted centrally on the Master COMP
          3. parexec1 DAT         — routes parameter changes to onParValueChange()
          4. button_event_data    — Table DAT for debug readout of button events
          5. out_buttons          — Out DAT exposing button data

        NOTE: Touch/mouse interaction is handled centrally at the project1
        level (panel_touch + touch_exec). This COMP no longer creates any
        Panel CHOP, Select CHOP, Null CHOP, or CHOP Execute DAT.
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

        # Auto-set the Web Render TOP URL to dynamic expression if parameters exist
        try:
            if hasattr(self.ownerComp.par, 'Projectpath') and hasattr(self.ownerComp.par, 'Selectpage'):
                p_path = self.ownerComp.par.Projectpath.eval()
                p_page = self.ownerComp.par.Selectpage.eval()
                url_str = f"file:///{p_path.replace(chr(92), '/').replace(' ', '%20')}/pages/{p_page}/index.html"
                web_top.par.url = url_str
                print(f"[WebUI Panel] Setup: URL set on '{web_top_name}'.")
        except Exception as e:
            print(f"[WebUI Panel] Setup: Could not set URL expression: {e}")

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
                par_exec.nodeX = 0
                par_exec.nodeY = -150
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
        # STEP 4 — button_event_data (Table DAT) & out_buttons (Out DAT)
        # ================================================================= #
        found_bdat = self.ownerComp.findChildren(type=td.tableDAT, name='button_event_data', depth=1)
        b_dat = found_bdat[0] if found_bdat else None

        if not b_dat:
            try:
                b_dat = self.ownerComp.create(td.tableDAT, 'button_event_data')
                b_dat.nodeX = 0
                b_dat.nodeY = -300
                b_dat.text = "field_id\taction\tvalue\ttimestamp\nnone\tnone\tnone\t"
                print("[WebUI Panel] Setup: button_event_data (Table DAT) created.")
            except Exception as e:
                print(f"[WebUI Panel] Setup: Could not create Table DAT: {e}")

        found_bout = self.ownerComp.findChildren(type=td.outDAT, name='out_buttons', depth=1)
        bout_dat = found_bout[0] if found_bout else None

        if not bout_dat and b_dat:
            try:
                bout_dat = self.ownerComp.create(td.outDAT, 'out_buttons')
                bout_dat.nodeX = 150
                bout_dat.nodeY = -300
                bout_dat.inputConnectors[0].connect(b_dat)
                print("[WebUI Panel] Setup: out_buttons (Out DAT) created.")
            except Exception as e:
                print(f"[WebUI Panel] Setup: Could not create Out DAT: {e}")

        # ================================================================= #
        # DONE
        # ================================================================= #
        print(
            "[WebUI Panel] Setup complete:\n"
            f"  1. Web Render TOP : {web_top_name}\n"
            f"  2. parexec1       : {par_exec.name if par_exec else 'FAILED'}\n"
            f"  3. Event Table    : {b_dat.name if b_dat else 'FAILED'}\n"
            f"  4. Out DAT        : {bout_dat.name if bout_dat else 'FAILED'}\n"
            f"  (Touch is handled centrally at project1 level)"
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
            auto_page_names = ['Text', 'Content', 'Positions', 'Animations', 'Pagesettings', 'Buttons']
            for page_name in auto_page_names:
                try:
                    existing = self.ownerComp.customPages
                    for p in existing:
                        if p.name.lower() == page_name.lower():
                            p.destroy()
                except Exception:
                    pass

            # ====================== TEXT PAGE ========================= #
            text_page = self.ownerComp.appendCustomPage('Text')
            elements = schema_dict.get('elements', {})
            content_data = data.get('content', {})
            pos_data = data.get('positions', {})
            
            # Collect all element IDs across all type groups
            all_ids = []
            for type_group in ['headers', 'bodies', 'buttons', 'media']:
                ids = elements.get(type_group, [])
                all_ids.extend(ids)
            
            for elem_id in all_ids:
                # Create a String parameter for each element
                par = text_page.appendStr(
                    self._sanitizeParName(elem_id),
                    label=self._formatLabel(elem_id)
                )
                # Pre-fill with the value from content.json if it exists
                default_val = content_data.get(elem_id, '')
                if len(par) > 0:
                    par[0].default = str(default_val)
                    par[0].val = str(default_val)
                    
            if all_ids:
                # Add a dropdown menu to select the target element for positioning
                par_target = text_page.appendMenu(
                    'Targetelement',
                    label='Target Element (Pos)'
                )
                if len(par_target) > 0:
                    par_target[0].menuNames = all_ids
                    par_target[0].menuLabels = [self._formatLabel(eid) for eid in all_ids]
                    par_target[0].default = all_ids[0]
                    par_target[0].val = all_ids[0]
                    par_target[0].startSection = True  # Creates a visual divider line

                # Add separate Float parameters to bring back the sliders ("levers")
                first_pos = pos_data.get(all_ids[0], {'x': 0, 'y': 0})
                
                par_x = text_page.appendFloat(
                    'Elementposx',
                    label="X Coordinate"
                )
                if len(par_x) > 0:
                    par_x[0].default = float(first_pos.get('x', 0))
                    par_x[0].val = float(first_pos.get('x', 0))
                    par_x[0].min = -2000
                    par_x[0].max = 2000
                    par_x[0].clampMin = False
                    par_x[0].clampMax = False
                    
                par_y = text_page.appendFloat(
                    'Elementposy',
                    label="Y Coordinate"
                )
                if len(par_y) > 0:
                    par_y[0].default = float(first_pos.get('y', 0))
                    par_y[0].val = float(first_pos.get('y', 0))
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
                    label=self._formatLabel(anim_key)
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

            # ============================================================= #
            
            print(f"[WebUI Panel] Built {len(all_ids)} content params, "
                  f"{len(all_ids)} position pairs, "
                  f"{len(anim_data)} animation params, "
                  f"+ button event controls.")

        finally:
            self._suppress_callbacks = False

    def _sanitizeParName(self, name):
        """
        Converts a data-td-id like 'section_1_title' into a valid
        TouchDesigner parameter name like 'Section1titleval'.
        TD par names: alphanumeric only, must start with uppercase letter,
        followed by lowercase letters/numbers, and cannot end with a digit.
        """
        import re
        # Remove all non-alphanumeric characters
        clean = re.sub(r'[^a-zA-Z0-9]', '', str(name))
        if not clean:
            return "Unknown"
        
        # Must start with uppercase letter
        if not clean[0].isalpha():
            clean = 'P' + clean
            
        # First letter uppercase, rest lowercase
        clean = clean[0].upper() + clean[1:].lower()
        
        # Cannot end with a digit
        if clean[-1].isdigit():
            clean += 'val'
            
        return clean

    def _formatLabel(self, name):
        """
        Converts snake_case or camelCase strings into Title Case with spaces
        to match TouchDesigner's standard label conventions.
        """
        import re
        # Convert camelCase to snake_case first
        s1 = re.sub('(.)([A-Z][a-z]+)', r'\1_\2', str(name))
        snake = re.sub('([a-z0-9])([A-Z])', r'\1_\2', s1).lower()
        # Convert snake_case to Title Case words
        words = [w.capitalize() for w in snake.split('_') if w]
        return ' '.join(words)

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

        # ----- TEXT parameters → setContent() and setPositions() ----- #
        if page == 'text':
            if par_name == 'Targetelement':
                # User changed the dropdown selection. Load its coordinates into the slider.
                data = self._readPageJson()
                pos_data = data.get('positions', {})
                elem_id = new_value
                pos = pos_data.get(elem_id, {'x': 0, 'y': 0})
                
                self._suppress_callbacks = True
                try:
                    if hasattr(self.ownerComp.par, 'Elementposx'):
                        self.ownerComp.par.Elementposx.val = float(pos.get('x', 0))
                    if hasattr(self.ownerComp.par, 'Elementposy'):
                        self.ownerComp.par.Elementposy.val = float(pos.get('y', 0))
                finally:
                    self._suppress_callbacks = False
                return

            elif par_name in ('Elementposx', 'Elementposy'):
                # User is moving the shared position slider.
                if not hasattr(self.ownerComp.par, 'Targetelement'):
                    return
                elem_id = self.ownerComp.par.Targetelement.eval()
                
                try:
                    val_x = self.ownerComp.par.Elementposx.eval()
                    val_y = self.ownerComp.par.Elementposy.eval()
                except Exception:
                    return
                
                pos = {'x': float(val_x), 'y': float(val_y)}
                payload = json.dumps({elem_id: pos})
                self._execJS(f"window.TDUI.setPositions({payload})")
                
                # Persist
                data = self._readPageJson()
                data.setdefault('positions', {})[elem_id] = pos
                self._writePageJson(data)
            else:
                # This is a content/text parameter
                json_key = self._parNameToJsonKey(par_name)
                payload = json.dumps({json_key: new_value})
                self._execJS(f"window.TDUI.setContent({payload})")
                
                # Persist to disk
                data = self._readPageJson()
                data.setdefault('content', {})[json_key] = new_value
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
            
        elif request.startswith("input:"):
            # Format: "input:<field_id>:<value>"
            parts = request.split(":", 2)
            field_id = parts[1] if len(parts) > 1 else 'unknown'
            field_value = parts[2] if len(parts) > 2 else ''

            print(f"[WebUI Panel] Input changed: {field_id} = {field_value}")

            # Persist to content.json
            data = self._readPageJson()
            data.setdefault('content', {})[field_id] = field_value
            self._writePageJson(data)

            # Update the debug table
            b_dat = self.ownerComp.op('button_event_data')
            if b_dat:
                b_dat.clear()
                b_dat.appendRow(['field_id', 'action', 'value', 'timestamp'])
                b_dat.appendRow([field_id, 'input', field_value, ''])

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

