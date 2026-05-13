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
        # TD Effect streaming state
        self._effect_streaming = False
        self._last_frame_time = 0
        self._stream_buffer_idx = 0   # Double-buffer index (alternates 0/1)
        # Stream generation counter lives on the COMP (not self) so it
        # survives extension re-initialization from file sync. Incrementing
        # it here immediately kills any orphaned run() callbacks from a
        # previous extension instance.
        prev_gen = ownerComp.fetch('_stream_gen', 0)
        ownerComp.store('_stream_gen', prev_gen + 1)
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

        # Push background configuration
        bg = data.get('background', {})
        if bg:
            bg_type = bg.get('type', 'inherit')
            if bg_type == 'td-effect':
                # Stream-based: init the td-effect <img> in the browser,
                # then start streaming frames from the bg_effects container.
                bg_config = bg.get('config', {})
                effect_opacity = bg_config.get('effectOpacity', 1.0)
                bg_color = bg_config.get('color', '')
                if not bg_color and hasattr(self.ownerComp.par, 'Pagebgcolorr'):
                    bg_color = self._readColorPar('Pagebgcolor')
                bg_config_js = json.dumps({
                    'type': 'td-effect',
                    'config': {
                        'effectOpacity': effect_opacity,
                        'color': bg_color
                    }
                })
                self._execJS(f"window.TDBackgrounds.init(null, {bg_config_js})")
                self._startEffectStream()
            elif bg_type != 'inherit':
                bg_config_js = json.dumps(bg)
                self._execJS(f"window.TDBackgrounds.init(null, {bg_config_js})")

        print("[WebUI Panel] Pushed all content/positions/animations/background to web page.")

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
                               'Pagesettings', 'Page Settings',
                               'Background Settings', 'Backgroundsettings',
                               'Buttons']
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

            # =================== BACKGROUND SETTINGS ===================== #
            bg_page = self.ownerComp.appendCustomPage('Background Settings')
            
            # Read current background config from content.json
            bg_data = data.get('background', {})
            bg_config = bg_data.get('config', {})
            current_bg_type = bg_data.get('type', 'inherit')
            
            # ── Section: Background Type ──
            bg_types = ['inherit', 'solid', 'gradient', 'image', 'video', 'td-effect']
            par_bg = bg_page.appendMenu(
                'Pagebgtype',
                label='Background Type'
            )
            if len(par_bg) > 0:
                par_bg[0].menuNames = bg_types
                par_bg[0].menuLabels = [t.replace('-', ' ').title() for t in bg_types]
                par_bg[0].default = 'inherit'
                par_bg[0].val = current_bg_type
            
            # ── Section: Solid Color ──
            bg_color = bg_config.get('color', '#050505')
            r, g, b = self._hexToRgb(bg_color)
            par = bg_page.appendRGB('Pagebgcolor', label='Background Color')
            if len(par) >= 3:
                for i, v in enumerate([r, g, b]):
                    par[i].default = v
                    par[i].val = v
                par[0].startSection = True
            
            # ── Section: Gradient ──
            grad_colors = bg_config.get('gradientColors', ['#050505', '#0a1628', '#050505'])
            while len(grad_colors) < 3:
                grad_colors.append('#050505')
            grad_labels = ['Gradient Start', 'Gradient Mid', 'Gradient End']
            for ci, (gc, gl) in enumerate(zip(grad_colors[:3], grad_labels)):
                gname = f'Pagebggrad{ci + 1}val'
                r, g, b = self._hexToRgb(gc)
                par = bg_page.appendRGB(gname, label=gl)
                if len(par) >= 3:
                    for i, v in enumerate([r, g, b]):
                        par[i].default = v
                        par[i].val = v
                    if ci == 0:
                        par[0].startSection = True
            
            par = bg_page.appendFloat('Pagebgangle', label='Gradient Angle')
            if len(par) > 0:
                par[0].default = float(bg_config.get('gradientAngle', 135))
                par[0].val = float(bg_config.get('gradientAngle', 135))
                par[0].min = 0
                par[0].max = 360
            
            # ── Section: Media Source ──
            bg_img_files = self._scan_directory('assets/images/background', ['.png', '.jpg', '.jpeg', '.webp', '.svg'])
            bg_vid_files = self._scan_directory('assets/videos/background', ['.mp4', '.webm', '.mov'])
            
            base_img = '../../assets/images/background/'
            base_vid = '../../assets/videos/background/'
            bg_files = bg_img_files + bg_vid_files
            bg_paths = [base_img + f for f in bg_img_files] + [base_vid + f for f in bg_vid_files]
            
            if not bg_files:
                bg_paths = ['none']
                bg_files = ['No media found']
            
            par = bg_page.appendMenu('Pagebgsrc', label='Media Source')
            if len(par) > 0:
                par[0].menuNames = bg_paths
                par[0].menuLabels = bg_files
                saved_src = bg_config.get('src', '')
                if saved_src and saved_src in bg_paths:
                    par[0].default = saved_src
                    par[0].val = saved_src
                else:
                    par[0].default = bg_paths[0]
                    par[0].val = bg_paths[0]
                par[0].startSection = True
            
            par = bg_page.appendFloat('Pagebgopacity', label='Media Opacity')
            if len(par) > 0:
                par[0].default = float(bg_config.get('opacity', 1.0))
                par[0].val = float(bg_config.get('opacity', 1.0))
                par[0].min = 0.0
                par[0].max = 1.0
            
            # ── Section: TD Effect ──
            effect_names = self._getEffectNames()
            effect_labels = effect_names if effect_names else ['No effects found']
            effect_values = effect_names if effect_names else ['none']
            
            par = bg_page.appendMenu('Pagebgeffect', label='TD Effect Source')
            if len(par) > 0:
                par[0].menuNames = effect_values
                par[0].menuLabels = effect_labels
                saved_effect = bg_config.get('effect', '')
                if saved_effect and saved_effect in effect_values:
                    par[0].default = saved_effect
                    par[0].val = saved_effect
                else:
                    par[0].default = effect_values[0]
                    par[0].val = effect_values[0]
                par[0].startSection = True
            
            par = bg_page.appendFloat('Pagebgeffectopacity', label='Effect Opacity')
            if len(par) > 0:
                par[0].default = float(bg_config.get('effectOpacity', 1.0))
                par[0].val = float(bg_config.get('effectOpacity', 1.0))
                par[0].min = 0.0
                par[0].max = 1.0
            
            par = bg_page.appendInt('Pagebgfps', label='Effect FPS')
            if len(par) > 0:
                par[0].default = int(bg_config.get('streamFps', 24))
                par[0].val = int(bg_config.get('streamFps', 24))
                par[0].min = 1
                par[0].max = 60
            
            par = bg_page.appendInt('Pagebgjpegquality', label='JPEG Quality')
            if len(par) > 0:
                par[0].default = int(bg_config.get('streamQuality', 85))
                par[0].val = int(bg_config.get('streamQuality', 85))
                par[0].min = 1
                par[0].max = 100
            
            bg_page.appendPulse('Refresheffects', label='Refresh Effects List')

            # ── Section: Transition Override ──
            trans_container = self.ownerComp.parent().op('transition_effects')
            trans_effect_names = []
            if trans_container and hasattr(trans_container.ext, 'TransitionEffectContainerExt'):
                trans_effect_names = trans_container.ext.TransitionEffectContainerExt.GetEffectNames()

            trans_menu_names = ['inherit'] + trans_effect_names
            trans_menu_labels = ['Use Global Default'] + trans_effect_names

            par = bg_page.appendMenu('Pagetransitioneffect', label='Page Transition Effect')
            if len(par) > 0:
                par[0].menuNames = trans_menu_names
                par[0].menuLabels = trans_menu_labels
                saved_trans = bg_config.get('transitionEffect', 'inherit')
                if saved_trans and saved_trans in trans_menu_names:
                    par[0].default = saved_trans
                    par[0].val = saved_trans
                else:
                    par[0].default = 'inherit'
                    par[0].val = 'inherit'
                par[0].startSection = True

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

        # ----- ACTIVE toggle → pause/resume effect stream ----- #
        if par_name == 'Active':
            if not new_value and self._effect_streaming:
                self._stopEffectStream()
            elif new_value:
                data = self._readPageJson()
                bg = data.get('background', {})
                if bg.get('type') == 'td-effect':
                    self._startEffectStream()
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

        # ----- BACKGROUND SETTINGS parameters ----- #
        elif page in ('pagesettings', 'page settings', 'backgroundsettings', 'background settings'):
            data = self._readPageJson()
            bg = data.setdefault('background', {'type': 'inherit', 'config': {}})
            config = bg.setdefault('config', {})

            if par_name == 'Pagebgtype':
                bg['type'] = str(new_value)
                if new_value == 'inherit':
                    # Remove page-level override, reinit from master
                    data.pop('background', None)
                    self._writePageJson(data)
                    self._stopEffectStream()
                    self._execJS("window.TDBackgrounds.init(null, null)")
                elif new_value == 'td-effect':
                    # Start streaming TD effect frames into the browser
                    self._writePageJson(data)
                    effect_opacity = config.get('effectOpacity', 1.0)
                    bg_color = config.get('color', '')
                    if not bg_color and hasattr(self.ownerComp.par, 'Pagebgcolorr'):
                        bg_color = self._readColorPar('Pagebgcolor')
                    bg_config_js = json.dumps({
                        'type': 'td-effect',
                        'config': {
                            'effectOpacity': effect_opacity,
                            'color': bg_color
                        }
                    })
                    self._execJS(f"window.TDBackgrounds.init(null, {bg_config_js})")
                    self._startEffectStream()
                else:
                    self._writePageJson(data)
                    self._stopEffectStream()
                    bg_config_js = json.dumps({'type': new_value, 'config': config})
                    self._execJS(f"window.TDBackgrounds.init(null, {bg_config_js})")

            elif par_name.startswith('Pagebgcolor'):
                # Solid color — read full RGB from ParGroup
                css_color = self._readColorPar('Pagebgcolor')
                config['color'] = css_color
                self._writePageJson(data)
                bg_type = bg.get('type', '')
                if bg_type == 'solid':
                    bg_js = json.dumps({'type': 'solid', 'config': {'color': css_color}})
                    self._execJS(f"window.TDBackgrounds.init(null, {bg_js})")
                elif bg_type == 'td-effect':
                    # Update the base color behind the effect stream
                    self._execJS(
                        f"if(window.TDBackgrounds.element) "
                        f"window.TDBackgrounds.element.style.backgroundColor = '{css_color}'"
                    )

            elif par_name.startswith('Pagebggrad'):
                # Gradient colors — read all 3 pickers
                grad = []
                for ci in range(1, 4):
                    gname = f'Pagebggrad{ci}val'
                    grad.append(self._readColorPar(gname))
                config['gradientColors'] = grad
                self._writePageJson(data)
                if bg.get('type') == 'gradient':
                    angle = config.get('gradientAngle', 135)
                    bg_js = json.dumps({'type': 'gradient', 'config': {'colors': grad, 'angle': angle}})
                    self._execJS(f"window.TDBackgrounds.init(null, {bg_js})")

            elif par_name == 'Pagebgangle':
                config['gradientAngle'] = float(new_value)
                self._writePageJson(data)
                if bg.get('type') == 'gradient':
                    grad = config.get('gradientColors', ['#050505', '#0a1628', '#050505'])
                    bg_js = json.dumps({'type': 'gradient', 'config': {'colors': grad, 'angle': float(new_value)}})
                    self._execJS(f"window.TDBackgrounds.init(null, {bg_js})")

            elif par_name == 'Pagebgsrc':
                config['src'] = str(new_value)
                self._writePageJson(data)
                bg_type = bg.get('type', 'image')
                if bg_type in ('image', 'video'):
                    bg_js = json.dumps({'type': bg_type, 'config': config})
                    self._execJS(f"window.TDBackgrounds.init(null, {bg_js})")

            elif par_name == 'Pagebgopacity':
                config['opacity'] = float(new_value)
                self._writePageJson(data)
                bg_type = bg.get('type', 'image')
                if bg_type in ('image', 'video'):
                    bg_js = json.dumps({'type': bg_type, 'config': config})
                    self._execJS(f"window.TDBackgrounds.init(null, {bg_js})")

            elif par_name == 'Pagebgeffect':
                config['effect'] = str(new_value)
                self._writePageJson(data)
                if bg.get('type') == 'td-effect':
                    # Restart stream with the new effect source
                    self._stopEffectStream()
                    self._startEffectStream()

            elif par_name == 'Pagebgeffectopacity':
                config['effectOpacity'] = float(new_value)
                self._writePageJson(data)
                # Update opacity on the browser-side <img> element via CSS
                self._execJS(
                    f"if(window.TDBackgrounds._effectImg) "
                    f"window.TDBackgrounds._effectImg.style.opacity = {float(new_value)}"
                )

            elif par_name == 'Pagebgfps':
                config['streamFps'] = int(new_value)
                self._writePageJson(data)

            elif par_name == 'Pagebgjpegquality':
                config['streamQuality'] = int(new_value)
                self._writePageJson(data)

            elif par_name == 'Pagetransitioneffect':
                config['transitionEffect'] = str(new_value)
                self._writePageJson(data)
                # No JS push needed — transition_ext reads this at transition time

            elif par_name == 'Refresheffects':
                self._refreshEffectsList()


    # ------------------------------------------------------------------ #
    #   BACKGROUND SETTINGS: TD Effect Streaming
    # ------------------------------------------------------------------ #

    def _startEffectStream(self):
        """Begins streaming effect frames to the browser via executeJavaScript.
        Also activates cooking on the selected effect — disabling all others."""
        # Activate only the selected effect to save resources
        effect_name = ''
        if hasattr(self.ownerComp.par, 'Pagebgeffect'):
            try:
                effect_name = str(self.ownerComp.par.Pagebgeffect.eval())
            except Exception:
                pass

        bg_effects = self._getBgEffectsContainer()

        if bg_effects and effect_name:
            if hasattr(bg_effects.ext, 'BgEffectContainerExt'):
                try:
                    bg_effects.ext.BgEffectContainerExt.ActivateEffect(effect_name)
                except Exception as e:
                    print(f"[WebUI Panel] ActivateEffect error: {e}")
            else:
                print(f"[WebUI Panel] WARNING: bg_effects exists but extension not initialized!")
        elif not bg_effects:
            print(f"[WebUI Panel] WARNING: bg_effects container not found!")
            return  # No point starting a stream without the container
        elif not effect_name:
            print(f"[WebUI Panel] WARNING: No effect selected — stream not started.")
            return  # No point starting a stream without an effect

        # Increment gen on the COMP itself — kills ALL previous streams
        # (including orphans from old extension instances)
        gen = self.ownerComp.fetch('_stream_gen', 0) + 1
        self.ownerComp.store('_stream_gen', gen)
        self._effect_streaming = True
        self._last_frame_time = 0
        self._frame_count = 0  # Reset frame counter for this stream
        # Start capture loop — delay 10 frames to let the effect TOP cook
        run("args[0]._streamEffectFrame(args[1])", self, gen,
            delayFrames=10, delayRef=self.ownerComp)
        print(f"[WebUI Panel] Effect stream started (gen={gen}, effect='{effect_name}')")

    def _stopEffectStream(self):
        """Stops the streaming loop and deactivates all effects to save resources."""
        if not self._effect_streaming:
            return  # Not streaming — nothing to stop
        self._effect_streaming = False
        # Increment gen on the COMP — kills any pending run() chains
        gen = self.ownerComp.fetch('_stream_gen', 0) + 1
        self.ownerComp.store('_stream_gen', gen)
        # Deactivate all effects — no wasted cooking
        bg_effects = self._getBgEffectsContainer()
        if bg_effects:
            try:
                bg_effects.ext.BgEffectContainerExt.DeactivateAll()
            except Exception as e:
                print(f"[WebUI Panel] DeactivateAll error: {e}")
        print("[WebUI Panel] Effect stream stopped.")

    def _getBgEffectsContainer(self):
        """Returns the bg_effects baseCOMP from the parent network, or None."""
        try:
            return self.ownerComp.parent().op('bg_effects')
        except Exception:
            return None

    def _streamEffectFrame(self, gen):
        """Grabs one frame from the effect TOP, encodes as JPEG, injects into browser.
        Self-scheduling loop — calls itself via run() until stopped."""
        import time
        import tempfile

        # Guard: stale generation (checks COMP storage, not self) or streaming stopped
        current_gen = self.ownerComp.fetch('_stream_gen', 0)
        if gen != current_gen or not self._effect_streaming:
            return

        # Time-based FPS control
        now = time.time()
        target_fps = 24
        if hasattr(self.ownerComp.par, 'Pagebgfps'):
            try:
                target_fps = max(1, int(self.ownerComp.par.Pagebgfps.eval()))
            except Exception:
                pass
        interval = 1.0 / target_fps

        if self._last_frame_time > 0 and (now - self._last_frame_time) < interval * 0.8:
            # Too soon — reschedule 1 frame later
            run("args[0]._streamEffectFrame(args[1])", self, gen,
                delayFrames=1, delayRef=self.ownerComp)
            return

        # 1. Get the effect TOP
        effect_top = self._getEffectTop()
        if not effect_top:
            # Log this only once every ~60 retries (~2 seconds at 30fps)
            if not hasattr(self, '_null_top_count'):
                self._null_top_count = 0
            self._null_top_count += 1
            if self._null_top_count <= 3 or self._null_top_count % 60 == 0:
                print(f"[WebUI Panel] Stream: effect_top is None "
                      f"(retry #{self._null_top_count}, gen={gen})")
            run("args[0]._streamEffectFrame(args[1])", self, gen,
                delayFrames=5, delayRef=self.ownerComp)
            return

        if effect_top.width == 0:
            print(f"[WebUI Panel] Stream: effect_top '{effect_top.path}' "
                  f"has width=0 (not cooked yet), retrying...")
            run("args[0]._streamEffectFrame(args[1])", self, gen,
                delayFrames=5, delayRef=self.ownerComp)
            return

        # Reset the null counter on success
        self._null_top_count = 0

        try:
            # 2. Save as JPEG with user-configured quality
            quality = 0.85
            if hasattr(self.ownerComp.par, 'Pagebgjpegquality'):
                try:
                    quality = max(0.01, min(1.0,
                        self.ownerComp.par.Pagebgjpegquality.eval() / 100.0))
                except Exception:
                    pass

            # 3. Double-buffer: alternate between two files to avoid
            #    the read-while-write race condition that causes flickering.
            #    While the browser displays buffer A, TD writes to buffer B.
            buf = self._stream_buffer_idx
            self._stream_buffer_idx = 1 - buf  # Toggle 0↔1 for next frame

            tmp_path = os.path.join(
                tempfile.gettempdir(),
                f'_td_bg_{self.ownerComp.name}_{buf}.jpg'
            )
            effect_top.save(tmp_path, quality=quality)

            # 4. Build a file:// URL with cache-buster timestamp.
            #    This avoids the 8192 char executeJavaScript limit.
            file_url = 'file:///' + tmp_path.replace('\\', '/').replace(' ', '%20')
            cache_buster = f'?t={now}'
            frame_url = file_url + cache_buster

            # 5. Inject into browser — preloads via new Image() then swaps
            self._execJS(
                f"window.TDBackgrounds.updateEffectFrame('{frame_url}')"
            )
            self._last_frame_time = now

            # Log first successful frame + periodic heartbeat
            if not hasattr(self, '_frame_count'):
                self._frame_count = 0
            self._frame_count += 1
            if self._frame_count == 1:
                print(f"[WebUI Panel] ✓ First frame streamed! "
                      f"({effect_top.width}x{effect_top.height}, "
                      f"quality={quality:.0%}, buf={buf})")
            elif self._frame_count % 300 == 0:
                print(f"[WebUI Panel] Stream heartbeat: {self._frame_count} frames sent.")

        except Exception as e:
            print(f"[WebUI Panel] Stream frame error: {e}")
            import traceback
            traceback.print_exc()

        # 6. Schedule next frame
        run("args[0]._streamEffectFrame(args[1])", self, gen,
            delayFrames=1, delayRef=self.ownerComp)

    def _getEffectTop(self):
        """Returns the resolved effect TOP operator from bg_effects container.
        Includes diagnostic logging to trace resolution failures."""
        bg_effects = self._getBgEffectsContainer()
        if not bg_effects:
            if not hasattr(self, '_diag_no_container'):
                self._diag_no_container = True
                print(f"[WebUI Panel] _getEffectTop: bg_effects container NOT FOUND "
                      f"(parent='{self.ownerComp.parent()}')")
            return None

        if not hasattr(bg_effects.ext, 'BgEffectContainerExt'):
            if not hasattr(self, '_diag_no_ext'):
                self._diag_no_ext = True
                print(f"[WebUI Panel] _getEffectTop: bg_effects exists but "
                      f"BgEffectContainerExt NOT initialized! "
                      f"(ext attrs: {dir(bg_effects.ext)})")
            return None

        effect_name = ''
        if hasattr(self.ownerComp.par, 'Pagebgeffect'):
            effect_name = str(self.ownerComp.par.Pagebgeffect.eval())
        if not effect_name or effect_name == 'none':
            if not hasattr(self, '_diag_no_name'):
                self._diag_no_name = True
                print(f"[WebUI Panel] _getEffectTop: No effect selected "
                      f"(Pagebgeffect='{effect_name}')")
            return None

        path = bg_effects.ext.BgEffectContainerExt.GetEffectPath(effect_name)
        if not path:
            if not hasattr(self, '_diag_no_path'):
                self._diag_no_path = True
                available = bg_effects.ext.BgEffectContainerExt.GetEffectNames()
                print(f"[WebUI Panel] _getEffectTop: GetEffectPath('{effect_name}') "
                      f"returned None! Available effects: {available}")
            return None

        resolved = op(path)
        if not resolved:
            if not hasattr(self, '_diag_no_resolve'):
                self._diag_no_resolve = True
                print(f"[WebUI Panel] _getEffectTop: op('{path}') returned None! "
                      f"Path may be invalid or operator doesn't exist.")
            return None

        # Clear diagnostic flags on success (so they re-fire if issue recurs)
        for attr in ('_diag_no_container', '_diag_no_ext', '_diag_no_name',
                     '_diag_no_path', '_diag_no_resolve'):
            if hasattr(self, attr):
                delattr(self, attr)

        return resolved


    def _refreshEffectsList(self):
        """Re-scans bg_effects container and updates the effect dropdown."""
        effect_names = self._getEffectNames()
        effect_labels = effect_names if effect_names else ['No effects found']
        effect_values = effect_names if effect_names else ['none']

        try:
            par = self.ownerComp.par.Pagebgeffect
            par.menuNames = effect_values
            par.menuLabels = effect_labels
            print(f"[WebUI Panel] Refreshed effects list: {len(effect_names)} effects found.")
        except Exception as e:
            print(f"[WebUI Panel] Could not refresh effects list: {e}")

    def _getEffectNames(self):
        """Returns list of available effect names from bg_effects container."""
        bg_effects = self._getBgEffectsContainer()
        if bg_effects and hasattr(bg_effects.ext, 'BgEffectContainerExt'):
            return bg_effects.ext.BgEffectContainerExt.GetEffectNames()
        return []

    # ------------------------------------------------------------------ #
    #   HELPERS: Color Conversion
    # ------------------------------------------------------------------ #

    def _hexToRgb(self, hex_str):
        """Converts '#RRGGBB' to (r, g, b) floats 0.0–1.0."""
        h = str(hex_str).strip().lstrip('#')
        if len(h) == 3:
            h = h[0]*2 + h[1]*2 + h[2]*2
        if len(h) < 6:
            h = h.ljust(6, '0')
        try:
            r = int(h[0:2], 16) / 255.0
            g = int(h[2:4], 16) / 255.0
            b = int(h[4:6], 16) / 255.0
        except ValueError:
            r = g = b = 0.0196  # Fallback to near-black
        return (r, g, b)

    def _rgbToHex(self, r, g, b):
        """Converts TD float (0.0–1.0) RGB back to '#RRGGBB'."""
        ri = max(0, min(255, int(round(r * 255))))
        gi = max(0, min(255, int(round(g * 255))))
        bi = max(0, min(255, int(round(b * 255))))
        return f'#{ri:02X}{gi:02X}{bi:02X}'

    def _readColorPar(self, par_name):
        """Reads an RGB ParGroup and returns its CSS hex string."""
        try:
            pg = getattr(self.ownerComp.parGroup, par_name, None)
            if pg is None:
                return '#050505'
            vals = [p.eval() for p in pg]
            if len(vals) >= 3:
                return self._rgbToHex(*vals[:3])
        except Exception:
            pass
        return '#050505'

    # ------------------------------------------------------------------ #
    #   HELPERS: File System Scanner
    # ------------------------------------------------------------------ #

    def _scan_directory(self, rel_path, exts):
        """Scans a directory relative to the project for files with given extensions."""
        project = self._getProjectPath()
        if not project:
            return []
        folder = os.path.join(project, *rel_path.split('/'))
        files = []
        try:
            if not os.path.exists(folder):
                os.makedirs(folder, exist_ok=True)
            for f in os.listdir(folder):
                if any(f.lower().endswith(ext) for ext in exts):
                    files.append(f)
        except Exception as e:
            print(f"[WebUI Panel] Error scanning directory {rel_path}: {e}")
        return sorted(files)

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

