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
        self._cached_page = None          # In-memory JSON cache for debounced writes
        self._page_dirty = False          # Dirty flag for deferred flush
        self._page_flush_scheduled = False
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
                par_exec.nodeX = 250
                par_exec.nodeY = -200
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
        # STEP 4 — button_event_data (Table DAT) for internal debug
        # ================================================================= #
        # NOTE: Button events are routed via WebSocket (ws_callbacks),
        # NOT via wired DAT connections. This table is for debug only.
        found_bdat = self.ownerComp.findChildren(type=td.tableDAT, name='button_event_data', depth=1)
        b_dat = found_bdat[0] if found_bdat else None

        if not b_dat:
            try:
                b_dat = self.ownerComp.create(td.tableDAT, 'button_event_data')
                b_dat.nodeX = 0
                b_dat.nodeY = -350
                b_dat.text = "field_id\taction\tvalue\ttimestamp\nnone\tnone\tnone\t"
                print("[WebUI Panel] Setup: button_event_data (Table DAT) created.")
            except Exception as e:
                print(f"[WebUI Panel] Setup: Could not create Table DAT: {e}")

        # Remove legacy out_buttons Out DAT if it exists (no longer needed)
        found_bout = self.ownerComp.findChildren(type=td.outDAT, name='out_buttons', depth=1)
        if found_bout:
            try:
                found_bout[0].destroy()
                print("[WebUI Panel] Setup: Removed legacy out_buttons (Out DAT).")
            except Exception:
                pass

        # ================================================================= #
        # DONE
        # ================================================================= #
        print(
            "[WebUI Panel] Setup complete:\n"
            f"  1. Web Render TOP : {web_top_name}\n"
            f"  2. parexec1       : {par_exec.name if par_exec else 'FAILED'}\n"
            f"  3. Event Table    : {b_dat.name if b_dat else 'FAILED'}\n"
            f"  (Button events via WebSocket, touch handled at project1 level)"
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
                # Uncomment the line below for verbose debug:
                # print(f"[WebUI Panel] JS sent to '{web.name}': {js_code[:120]}")
            except Exception as e:
                print(f"[WebUI Panel] JS exec error on '{web.name}': {e}")
        else:
            print(f"[WebUI Panel] ERROR: Web Render TOP not found! "
                  f"Webrendertop par = '{self.ownerComp.par.Webrendertop.eval()}', "
                  f"children = {[c.name for c in self.ownerComp.children]}")

    def TestPush(self):
        """
        Call from textport to test the entire push chain:
            op('web_start_page').ext.WebUIPanelExt.TestPush()
        
        This sends a visible test string to the web page and prints
        diagnostic info at every step.
        """
        print("=" * 60)
        print("[WebUI Panel] TEST PUSH — Diagnostics")
        print("=" * 60)

        # 1. Check Web Render TOP
        web = self._getWebRenderTop()
        if not web:
            print("  ❌ FAIL: Web Render TOP not found!")
            print(f"     Webrendertop par = '{self.ownerComp.par.Webrendertop.eval()}'")
            print(f"     Children: {[c.name for c in self.ownerComp.children]}")
            return
        print(f"  ✓ Web Render TOP found: '{web.name}' (type: {web.OPType})")
        print(f"  ✓ URL: {web.par.url.eval()[:100]}")
        try:
            print(f"  ✓ Active: {web.par.active.eval()}")
        except:
            pass

        # 2. Check schema cache
        if self._schema:
            elems = self._schema.get('elements', {})
            total = sum(len(v) for v in elems.values())
            print(f"  ✓ Schema cached: {total} elements")
        else:
            print("  ⚠ Schema cache is EMPTY (no schema received yet)")

        # 3. Check parexec1
        pe = self.ownerComp.op('parexec1')
        if pe:
            print(f"  ✓ parexec1 found, watching: '{pe.par.op.eval()}'")
        else:
            print("  ⚠ parexec1 NOT found — parameter changes won't fire!")

        # 4. Send a test JS call
        test_js = 'document.title = "TD_TEST_OK"; console.log("TDUI TEST: executeJavaScript works!");'
        print(f"  → Sending test JS to '{web.name}'...")
        try:
            web.executeJavaScript(test_js)
            print("  ✓ executeJavaScript() call succeeded (no Python exception)")
        except Exception as e:
            print(f"  ❌ executeJavaScript() FAILED: {e}")
            return

        # 5. Try a content push
        test_content = '{"title_1": "✓ TD PUSH WORKS"}'
        js = f"if(window.TDUI) {{ window.TDUI.setContent({test_content}); console.log('TDUI: Test content set'); }} else {{ console.error('TDUI not defined!'); }}"
        print(f"  → Pushing test content...")
        web.executeJavaScript(js)
        print("  ✓ Test content sent. Check if the web page now shows '✓ TD PUSH WORKS'")
        print("=" * 60)

    def _readPageJson(self):
        """Reads page content.json, using in-memory cache if available."""
        if self._cached_page is not None:
            return self._cached_page
        path = self._getPageJsonPath()
        if not path or not os.path.exists(path):
            return {}
        try:
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                self._cached_page = data
                return data
        except Exception as e:
            print(f"[WebUI Panel] Error reading JSON: {e}")
            return {}

    def _writePageJson(self, data):
        """Buffers write in memory. Actual disk I/O deferred to _flushPageToDisk()."""
        self._cached_page = data
        self._page_dirty = True
        self._schedulePageFlush()

    def _schedulePageFlush(self):
        """Schedules a deferred disk write ~500ms from now."""
        if not self._page_flush_scheduled:
            self._page_flush_scheduled = True
            run("args[0]._flushPageToDisk()", self, delayFrames=15, delayRef=self.ownerComp)

    def _flushPageToDisk(self):
        """Writes cached page JSON to disk. Called by deferred run()."""
        self._page_flush_scheduled = False
        if self._page_dirty and self._cached_page is not None:
            path = self._getPageJsonPath()
            if path:
                try:
                    with open(path, 'w', encoding='utf-8') as f:
                        json.dump(self._cached_page, f, indent=4, ensure_ascii=False)
                except Exception as e:
                    print(f"[WebUI Panel] Flush error: {e}")
            self._page_dirty = False

    # ------------------------------------------------------------------ #
    #   PUSH CONTENT: TD parameters → Web Page
    # ------------------------------------------------------------------ #

    def _pushAllContent(self):
        """
        Reads all current values from content.json and pushes them to the
        web page via executeJavaScript. Called after BuildParametersFromSchema
        to ensure the web page displays TD's authoritative values.
        """
        data = self._readPageJson()
        
        # Push content (text/headings/buttons)
        content = data.get('content', {})
        if content:
            payload = json.dumps(content)
            self._execJS(f"window.TDUI.setContent({payload})")

        # Push positions
        positions = data.get('positions', {})
        if positions:
            payload = json.dumps(positions)
            self._execJS(f"window.TDUI.setPositions({payload})")

        # Push animations
        animations = data.get('animations', {})
        if animations:
            payload = json.dumps(animations)
            self._execJS(f"window.TDUI.setAnimations({payload})")

        print("[WebUI Panel] Pushed all content/positions/animations to web page.")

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
            auto_page_names = ['Text', 'Page Content', 'Content', 'Positions',
                               'Element Position', 'Animations', 'Page Animations',
                               'Pagesettings', 'Page Settings', 'Buttons']
            for page_name in auto_page_names:
                try:
                    existing = self.ownerComp.customPages
                    for p in existing:
                        if p.name.lower() == page_name.lower():
                            p.destroy()
                except Exception:
                    pass

            # ====================== PAGE CONTENT ======================== #
            text_page = self.ownerComp.appendCustomPage('Page Content')
            elements = schema_dict.get('elements', {})
            content_data = data.get('content', {})
            pos_data = data.get('positions', {})
            
            # Collect all element IDs, grouped by type for section headers
            all_ids = []
            type_groups = [
                ('headers', 'Headings'),
                ('bodies',  'Body Text'),
                ('buttons', 'Buttons'),
                ('media',   'Media'),
            ]
            
            first_in_page = True
            _used_names = set()  # Fix 11: collision detection
            for type_key, section_label in type_groups:
                ids = elements.get(type_key, [])
                if not ids:
                    continue
                for i, elem_id in enumerate(ids):
                    base_name = self._sanitizeParName(elem_id)
                    final_name = base_name
                    counter = 2
                    while final_name in _used_names:
                        final_name = base_name + str(counter)
                        if final_name[-1].isdigit():
                            final_name += 'val'
                        counter += 1
                    _used_names.add(final_name)
                    par = text_page.appendStr(
                        final_name,
                        label=self._formatLabel(elem_id)
                    )
                    default_val = content_data.get(elem_id, '')
                    if len(par) > 0:
                        par[0].default = str(default_val)
                        par[0].val = str(default_val)
                        # Add a section divider at the start of each type group
                        if i == 0 and not first_in_page:
                            par[0].startSection = True
                    first_in_page = False
                all_ids.extend(ids)

            # =================== ELEMENT POSITION ======================= #
            if all_ids:
                pos_page = self.ownerComp.appendCustomPage('Element Position')

                par_target = pos_page.appendMenu(
                    'Targetelement',
                    label='Target Element'
                )
                if len(par_target) > 0:
                    par_target[0].menuNames = all_ids
                    par_target[0].menuLabels = [self._formatLabel(eid) for eid in all_ids]
                    par_target[0].default = all_ids[0]
                    par_target[0].val = all_ids[0]

                first_pos = pos_data.get(all_ids[0], {'x': 0, 'y': 0})
                
                par_x = pos_page.appendFloat(
                    'Elementposx',
                    label='Position X'
                )
                if len(par_x) > 0:
                    par_x[0].default = float(first_pos.get('x', 0))
                    par_x[0].val = float(first_pos.get('x', 0))
                    par_x[0].min = -2000
                    par_x[0].max = 2000
                    par_x[0].clampMin = False
                    par_x[0].clampMax = False
                    par_x[0].startSection = True
                    
                par_y = pos_page.appendFloat(
                    'Elementposy',
                    label='Position Y'
                )
                if len(par_y) > 0:
                    par_y[0].default = float(first_pos.get('y', 0))
                    par_y[0].val = float(first_pos.get('y', 0))
                    par_y[0].min = -2000
                    par_y[0].max = 2000
                    par_y[0].clampMin = False
                    par_y[0].clampMax = False

                par_rot = pos_page.appendFloat(
                    'Elementrotation',
                    label='Rotation'
                )
                if len(par_rot) > 0:
                    par_rot[0].default = float(first_pos.get('rotation', 0))
                    par_rot[0].val = float(first_pos.get('rotation', 0))
                    par_rot[0].min = -360
                    par_rot[0].max = 360
                    par_rot[0].clampMin = False
                    par_rot[0].clampMax = False

                par_sc = pos_page.appendFloat(
                    'Elementscale',
                    label='Scale'
                )
                if len(par_sc) > 0:
                    par_sc[0].default = float(first_pos.get('scale', 1))
                    par_sc[0].val = float(first_pos.get('scale', 1))
                    par_sc[0].min = 0.1
                    par_sc[0].max = 3.0
                    par_sc[0].clampMin = True
                    par_sc[0].clampMax = False

            # ==================== PAGE ANIMATIONS ======================= #
            animations_page = self.ownerComp.appendCustomPage('Page Animations')
            anim_data = data.get('animations', {})
            
            for anim_key, anim_val in anim_data.items():
                par = animations_page.appendStr(
                    self._sanitizeParName(anim_key),
                    label=self._formatLabel(anim_key)
                )
                if len(par) > 0:
                    par[0].default = str(anim_val)
                    par[0].val = str(anim_val)

            # =================== PAGE SETTINGS ========================== #
            settings_page = self.ownerComp.appendCustomPage('Page Settings')
            
            # Background type override (per-page)
            bg_types = ['inherit', 'solid', 'gradient', 'animated-gradient', 'image', 'video', 'particles']
            par_bg = settings_page.appendMenu(
                'Pagebgtype',
                label='Background Override'
            )
            if len(par_bg) > 0:
                par_bg[0].menuNames = bg_types
                par_bg[0].menuLabels = [t.replace('-', ' ').title() for t in bg_types]
                par_bg[0].default = 'inherit'
                par_bg[0].val = 'inherit'

            # ============================================================= #
            
            print(f"[WebUI Panel] Built {len(all_ids)} content params, "
                  f"{len(all_ids)} position pairs, "
                  f"{len(anim_data)} animation params, "
                  f"+ button event controls.")

        finally:
            self._suppress_callbacks = False

        # ── Push ALL values to the web page after a short delay ──
        # The web page may have loaded content.json on its own, but this
        # ensures TD's values (which may have been edited) are authoritative.
        run("args[0]._pushAllContent()", self, delayFrames=10,
            delayRef=self.ownerComp)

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

        print(f"[WebUI Panel] onParValueChange: page='{page}' par='{par_name}' val='{str(new_value)[:60]}'")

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
        if page in ('text', 'page content'):
            # This is a content/text parameter
            json_key = self._parNameToJsonKey(par_name)
            payload = json.dumps({json_key: new_value})
            self._execJS(f"window.TDUI.setContent({payload})")
            
            # Persist to disk
            data = self._readPageJson()
            data.setdefault('content', {})[json_key] = new_value
            self._writePageJson(data)

        # ----- POSITION parameters → setPositions() ----- #
        elif page in ('element position',) or par_name in ('Targetelement', 'Elementposx', 'Elementposy', 'Elementrotation', 'Elementscale'):
            if par_name == 'Targetelement':
                # User changed the dropdown selection. Load its coordinates into the sliders.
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
                    if hasattr(self.ownerComp.par, 'Elementrotation'):
                        self.ownerComp.par.Elementrotation.val = float(pos.get('rotation', 0))
                    if hasattr(self.ownerComp.par, 'Elementscale'):
                        self.ownerComp.par.Elementscale.val = float(pos.get('scale', 1))
                finally:
                    self._suppress_callbacks = False
                return

            elif par_name in ('Elementposx', 'Elementposy', 'Elementrotation', 'Elementscale'):
                # User is moving a position/rotation/scale slider.
                if not hasattr(self.ownerComp.par, 'Targetelement'):
                    return
                elem_id = self.ownerComp.par.Targetelement.eval()
                
                try:
                    val_x = self.ownerComp.par.Elementposx.eval()
                    val_y = self.ownerComp.par.Elementposy.eval()
                    val_rot = self.ownerComp.par.Elementrotation.eval() if hasattr(self.ownerComp.par, 'Elementrotation') else 0
                    val_sc = self.ownerComp.par.Elementscale.eval() if hasattr(self.ownerComp.par, 'Elementscale') else 1
                except Exception:
                    return
                
                pos = {'x': float(val_x), 'y': float(val_y), 'rotation': float(val_rot), 'scale': float(val_sc)}
                payload = json.dumps({elem_id: pos})
                self._execJS(f"window.TDUI.setPositions({payload})")
                
                # Persist
                data = self._readPageJson()
                data.setdefault('positions', {})[elem_id] = pos
                self._writePageJson(data)

        # ----- ANIMATION parameters → setAnimations() ----- #
        elif page in ('animations', 'page animations'):
            json_key = self._parNameToJsonKey(par_name)
            payload = json.dumps({json_key: new_value})
            self._execJS(f"window.TDUI.setAnimations({payload})")
            
            # Persist
            data = self._readPageJson()
            data.setdefault('animations', {})[json_key] = new_value
            self._writePageJson(data)

        # ----- PAGE SETTINGS parameters ----- #
        elif page in ('pagesettings', 'page settings'):
            if par_name == 'Pagebgtype':
                if new_value == 'inherit':
                    # Remove page-level override, reinit from master
                    data = self._readPageJson()
                    data.pop('background', None)
                    self._writePageJson(data)
                    self._execJS("window.TDBackgrounds.init(null, null)")
                else:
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

