"""
============================================================================
TouchDesigner Web UI Plugin - Master Extension (master_ext.py)
============================================================================
Drop this extension onto the top-level Master COMP that controls the
entire WEB Template project.

REQUIRED CUSTOM PARAMETERS ON THIS COMP (create these manually BEFORE loading):
  - Projectpath  (Str)   : Root path of the WEB Template project folder
                            e.g., "C:/Users/sarpa/Desktop/WEB Template"

This extension auto-creates parameter pages for ALL global settings:
  - Theme Colors   → Color pickers for every theme color
  - Typography     → Font name strings, font size sliders
  - Cursor         → Toggle, color picker, size slider
  - Scrollbar      → Toggle, color picker, width slider
  - Transition     → Type menu, duration slider, easing menu
  - Background     → Type menu, gradient colors, speed, etc.

Every change is:
  1. Written to core/master.json immediately
  2. Pushed to ALL connected Web Render TOPs via executeJavaScript
============================================================================
"""

import json
import os
import td


class WebUIMasterExt:

    # -- Transition and Background type options -- #
    TRANSITION_TYPES = [
        'none', 'fade', 'slide-left', 'slide-right', 'slide-up', 'slide-down',
        'zoom-in', 'zoom-out', 'flip-x', 'flip-y', 'blur',
        'wipe-left', 'wipe-up', 'glitch', 'curtain'
    ]
    
    EASING_TYPES = [
        'ease', 'ease-in', 'ease-out', 'ease-in-out', 'linear',
        'cubic-bezier(0.25, 0.8, 0.25, 1)'
    ]
    
    BACKGROUND_TYPES = [
        'solid', 'gradient', 'animated-gradient', 'image', 'video', 'particles'
    ]

    # ------------------------------------------------------------------ #
    #   SETUP
    # ------------------------------------------------------------------ #

    def __init__(self, ownerComp):
        self.ownerComp = ownerComp
        self._suppress_callbacks = False
        self._web_render_tops = []  # Cache of connected Web Render TOPs
        self._par_to_json = {}     # Reverse lookup: sanitized par name → original JSON key
        print("[WebUI Master] Extension initialized.")
        # Auto-setup: create parexec1 inside this COMP after 5 frames,
        # then auto-build parameters from master.json after 10 frames.
        run("args[0]._SetupParExec()", self, delayFrames=5, delayRef=ownerComp)
        run("args[0]._SetupWebSocket()", self, delayFrames=8, delayRef=ownerComp)
        run("args[0].BuildParameters()", self, delayFrames=10, delayRef=ownerComp)

    def _SetupParExec(self):
        """
        Auto-creates a Parameter Execute DAT inside this COMP and writes
        the onValueChange/onPulse callbacks so parameter changes route
        into onParValueChange() automatically. No manual paste needed.
        """
        found = self.ownerComp.findChildren(type=td.parameterexecuteDAT, depth=1)
        par_exec = found[0] if found else None

        if not par_exec:
            try:
                par_exec = self.ownerComp.create(td.parameterexecuteDAT, 'parexec1')
                par_exec.nodeX = 0
                par_exec.nodeY = -150
                print("[WebUI Master] Setup: parexec1 (Parameter Execute DAT) created.")
            except Exception as e:
                print(f"[WebUI Master] Setup: Could not create parexec1: {e}")
                return

        if par_exec:
            _code = (
                "def onValueChange(par, prev):\n"
                "    if hasattr(par.owner.ext, 'WebUIMasterExt'):\n"
                "        par.owner.ext.WebUIMasterExt.onParValueChange(par, prev)\n"
                "    return\n"
                "\n"
                "def onPulse(par):\n"
                "    if hasattr(par.owner.ext, 'WebUIMasterExt'):\n"
                "        par.owner.ext.WebUIMasterExt.onParValueChange(par, None)\n"
                "    return\n"
            )
            try:
                if 'WebUIMasterExt' not in (par_exec.text or ''):
                    par_exec.text = _code
                    print("[WebUI Master] Setup: parexec1 callbacks written.")
            except Exception as e:
                print(f"[WebUI Master] Setup: Could not write parexec1: {e}")

            # TD API: par.op = operator to watch, par.pars = which pars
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

    def _SetupWebSocket(self):
        """
        Auto-creates the shared WebSocket server for all panels.
        Listens on port 9980 and routes messages to the correct panel based on the message prefix.
        """
        found_ws = self.ownerComp.findChildren(type=webserverDAT, name='ws_bridge', depth=1)
        ws_dat = found_ws[0] if found_ws else None

        if not ws_dat:
            try:
                ws_dat = self.ownerComp.create(webserverDAT, 'ws_bridge')
                ws_dat.nodeX = 0
                ws_dat.nodeY = -300
                ws_dat.par.port = 9980
                ws_dat.par.active = True
                print("[WebUI Master] Setup: ws_bridge (Web Server DAT) created on port 9980.")
            except Exception as e:
                print(f"[WebUI Master] Setup: Could not create ws_bridge: {e}")

        found_cb = self.ownerComp.findChildren(type=textDAT, name='ws_callbacks', depth=1)
        ws_cb = found_cb[0] if found_cb else None

        if not ws_cb and ws_dat:
            try:
                ws_cb = self.ownerComp.create(textDAT, 'ws_callbacks')
                ws_cb.nodeX = 150
                ws_cb.nodeY = -300
                _ws_cb_code = (
                    "def onWebSocketReceiveText(webServerDAT, client, message):\n"
                    "    # Format expected from JS: 'page_id|payload'\n"
                    "    if '|' not in message:\n"
                    "        print(f'[WebUI Master] Warning: Unprefixed WS message: {message[:80]}')\n"
                    "        return\n"
                    "\n"
                    "    page_id, payload = message.split('|', 1)\n"
                    "    _root = webServerDAT.parent().parent()\n"
                    "\n"
                    "    # ── Button events → route to TRANSITION COMP (global navigation) ──\n"
                    "    if payload.startswith('button:'):\n"
                    "        trans = _root.op('transition')\n"
                    "        if trans and hasattr(trans.ext, 'WebUITransitionExt'):\n"
                    "            trans.ext.WebUITransitionExt.OnButtonEvent(payload, page_id)\n"
                    "        else:\n"
                    "            print(f'[WebUI Master] Warning: No transition COMP for button event')\n"
                    "\n"
                    "    # ── All other events → route to PANEL COMP (page-specific) ──\n"
                    "    else:\n"
                    "        panel = _root.op('web_' + page_id)\n"
                    "        if panel and hasattr(panel.ext, 'WebUIPanelExt'):\n"
                    "            panel.ext.WebUIPanelExt.OnCefQuery(payload)\n"
                    "        else:\n"
                    "            print(f'[WebUI Master] Warning: No panel for page_id: {page_id}')\n"
                    "    return\n"
                )
                ws_cb.text = _ws_cb_code
                ws_dat.par.callbacks = ws_cb.name
                print("[WebUI Master] Setup: ws_callbacks (Text DAT) created and wired.")
            except Exception as e:
                print(f"[WebUI Master] Setup: Could not create ws_callbacks: {e}")

    # ------------------------------------------------------------------ #
    #   HELPERS
    # ------------------------------------------------------------------ #

    def _getMasterJsonPath(self):
        """Returns the absolute path to core/master.json."""
        project = self.ownerComp.par.Projectpath.eval()
        if not project:
            return None
        return os.path.join(project, 'core', 'master.json')

    def _readMasterJson(self):
        """Reads and returns master.json as a dict."""
        path = self._getMasterJsonPath()
        if not path or not os.path.exists(path):
            return {}
        try:
            with open(path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"[WebUI Master] Error reading master.json: {e}")
            return {}

    def _writeMasterJson(self, data):
        """Writes a dict back to master.json."""
        path = self._getMasterJsonPath()
        if not path:
            return
        try:
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=4, ensure_ascii=False)
        except Exception as e:
            print(f"[WebUI Master] Error writing master.json: {e}")

    def _execJSAll(self, js_code):
        """
        Executes JavaScript on ALL registered Web Render TOPs.
        Call RegisterWebRenderTop() to add TOPs to the broadcast list.
        """
        for top_path in self._web_render_tops:
            try:
                top = op(top_path)
                if top:
                    top.executeJavaScript(js_code)
            except Exception as e:
                print(f"[WebUI Master] JS exec error on {top_path}: {e}")

    def RegisterWebRenderTop(self, top_path):
        """
        Register a Web Render TOP to receive global settings broadcasts.
        Call this from your panel COMP's init:
          op('WebUI_Master').ext.WebUIMasterExt.RegisterWebRenderTop(op('webrender1').path)
        """
        if top_path not in self._web_render_tops:
            self._web_render_tops.append(top_path)
            print(f"[WebUI Master] Registered Web Render TOP: {top_path}")

    def UnregisterWebRenderTop(self, top_path):
        """Remove a Web Render TOP from the broadcast list."""
        if top_path in self._web_render_tops:
            self._web_render_tops.remove(top_path)

    # ------------------------------------------------------------------ #
    #   AUTO-BUILD PARAMETER PAGES FROM master.json
    # ------------------------------------------------------------------ #

    def BuildParameters(self):
        """
        Reads master.json and creates Custom Parameter pages for every
        configurable setting. Call this once on project startup.
        """
        data = self._readMasterJson()
        if not data:
            print("[WebUI Master] Warning: master.json is empty or missing.")
            return

        self._suppress_callbacks = True
        
        try:
            # ---- Clear old auto-generated pages ---- #
            auto_pages = ['Themecolors', 'Typography', 'Cursor', 'Scrollbar', 'Transition', 'Background']
            for page_name in auto_pages:
                try:
                    for p in self.ownerComp.customPages:
                        if p.name.lower() == page_name.lower():
                            p.destroy()
                except Exception:
                    pass

            # =================== THEME COLORS ========================== #
            colors = data.get('theme', {}).get('colors', {})
            if colors:
                page = self.ownerComp.appendCustomPage('Themecolors')
                for key, value in colors.items():
                    san_name = self._sanitizeParName('Color', key)
                    self._par_to_json[san_name] = ('colors', key)
                    par = page.appendStr(
                        san_name,
                        label=self._camelToLabel(key)
                    )
                    if len(par) > 0:
                        par[0].default = str(value)
                        par[0].val = str(value)

            # =================== TYPOGRAPHY ============================ #
            typo = data.get('theme', {}).get('typography', {})
            if typo:
                page = self.ownerComp.appendCustomPage('Typography')
                for key, value in typo.items():
                    san_name = self._sanitizeParName('Typo', key)
                    self._par_to_json[san_name] = ('typography', key)
                    if key == 'scaleRatio':
                        par = page.appendFloat(
                            san_name,
                            label=self._camelToLabel(key)
                        )
                        if len(par) > 0:
                            par[0].default = float(value)
                            par[0].val = float(value)
                            par[0].min = 0.1
                            par[0].max = 2.0
                    else:
                        par = page.appendStr(
                            san_name,
                            label=self._camelToLabel(key)
                        )
                        if len(par) > 0:
                            par[0].default = str(value)
                            par[0].val = str(value)

            # ===================== CURSOR ============================== #
            cursor = data.get('cursor', {})
            if cursor:
                page = self.ownerComp.appendCustomPage('Cursor')
                
                par = page.appendToggle('Cursorenabled', label='Show Cursor')
                if len(par) > 0:
                    par[0].default = int(cursor.get('enabled', True))
                    par[0].val = int(cursor.get('enabled', True))
                
                par = page.appendStr('Cursorcolor', label='Cursor Color')
                if len(par) > 0:
                    par[0].default = cursor.get('color', '#00A19B')
                    par[0].val = cursor.get('color', '#00A19B')
                
                par = page.appendStr('Cursorsize', label='Cursor Size')
                if len(par) > 0:
                    par[0].default = cursor.get('size', '20px')
                    par[0].val = cursor.get('size', '20px')

            # ==================== SCROLLBAR ============================ #
            scrollbar = data.get('scrollbar', {})
            if scrollbar:
                page = self.ownerComp.appendCustomPage('Scrollbar')
                
                par = page.appendToggle('Scrollbarenabled', label='Show Scrollbar')
                if len(par) > 0:
                    par[0].default = int(scrollbar.get('enabled', False))
                    par[0].val = int(scrollbar.get('enabled', False))
                
                par = page.appendStr('Scrollbarcolor', label='Scrollbar Color')
                if len(par) > 0:
                    par[0].default = scrollbar.get('color', '#00A19B')
                    par[0].val = scrollbar.get('color', '#00A19B')
                
                par = page.appendStr('Scrollbarwidth', label='Scrollbar Width')
                if len(par) > 0:
                    par[0].default = scrollbar.get('width', '8px')
                    par[0].val = scrollbar.get('width', '8px')

            # ==================== TRANSITION =========================== #
            transition = data.get('transition', {})
            if transition:
                page = self.ownerComp.appendCustomPage('Transition')
                
                par = page.appendMenu('Transitiontype', label='Transition Type')
                if len(par) > 0:
                    par[0].menuNames = self.TRANSITION_TYPES
                    par[0].menuLabels = [t.replace('-', ' ').title() for t in self.TRANSITION_TYPES]
                    current = transition.get('type', 'fade')
                    par[0].default = current
                    par[0].val = current
                
                par = page.appendStr('Transitionduration', label='Duration')
                if len(par) > 0:
                    par[0].default = transition.get('duration', '0.4s')
                    par[0].val = transition.get('duration', '0.4s')
                
                par = page.appendMenu('Transitioneasing', label='Easing')
                if len(par) > 0:
                    par[0].menuNames = self.EASING_TYPES
                    par[0].menuLabels = [e.title() if not e.startswith('cubic') else 'Custom Bezier' for e in self.EASING_TYPES]
                    current = transition.get('easing', 'ease-in-out')
                    par[0].default = current
                    par[0].val = current

            # ==================== BACKGROUND =========================== #
            background = data.get('background', {})
            if background:
                page = self.ownerComp.appendCustomPage('Background')
                
                par = page.appendMenu('Bgtype', label='Background Type')
                if len(par) > 0:
                    par[0].menuNames = self.BACKGROUND_TYPES
                    par[0].menuLabels = [t.replace('-', ' ').title() for t in self.BACKGROUND_TYPES]
                    current = background.get('type', 'solid')
                    par[0].default = current
                    par[0].val = current
                
                config = background.get('config', {})
                
                # Gradient colors (stored as semicolon-separated string for TD)
                colors = config.get('colors', ['#050505', '#0a1628', '#050505'])
                par = page.appendStr('Bgcolors', label='Gradient Colors (;-separated)')
                if len(par) > 0:
                    color_str = ';'.join(colors)
                    par[0].default = color_str
                    par[0].val = color_str
                
                # Angle
                par = page.appendFloat('Bgangle', label='Gradient Angle')
                if len(par) > 0:
                    par[0].default = float(config.get('angle', 135))
                    par[0].val = float(config.get('angle', 135))
                    par[0].min = 0
                    par[0].max = 360
                
                # Speed
                par = page.appendStr('Bgspeed', label='Animation Speed')
                if len(par) > 0:
                    par[0].default = config.get('speed', '15s')
                    par[0].val = config.get('speed', '15s')
                
                # Image/Video source path
                par = page.appendStr('Bgsrc', label='Image/Video Source')
                if len(par) > 0:
                    par[0].default = config.get('src', '')
                    par[0].val = config.get('src', '')
                
                # Opacity
                par = page.appendFloat('Bgopacity', label='Media Opacity')
                if len(par) > 0:
                    par[0].default = float(config.get('opacity', 1.0))
                    par[0].val = float(config.get('opacity', 1.0))
                    par[0].min = 0.0
                    par[0].max = 1.0
                
                # Particle count
                par = page.appendInt('Bgparticlecount', label='Particle Count')
                if len(par) > 0:
                    par[0].default = int(config.get('count', 50))
                    par[0].val = int(config.get('count', 50))
                    par[0].min = 1
                    par[0].max = 200

            print(f"[WebUI Master] Parameters built from master.json.")

        finally:
            self._suppress_callbacks = False

    def _camelToLabel(self, name):
        """Converts camelCase to a human-readable label: textPrimary → Text Primary"""
        result = name[0].upper()
        for c in name[1:]:
            if c.isupper():
                result += ' '
            result += c
        return result

    def _sanitizeParName(self, prefix, key):
        """
        Creates a valid TouchDesigner parameter name from a prefix and JSON key.
        TD rules: Start with uppercase, then lowercase letters and numbers only.
        Cannot end with digits.
        e.g. ('Color', 'textPrimary') → 'Colortextprimary'
        """
        raw = prefix + key
        # Remove non-alphanumeric characters
        clean = ''.join(c for c in raw if c.isalnum())
        # Ensure starts with uppercase, rest lowercase
        if clean:
            clean = clean[0].upper() + clean[1:].lower()
            
        # Cannot end with a digit
        if clean and clean[-1].isdigit():
            clean += 'val'
            
        return clean if clean else 'Param'

    # ------------------------------------------------------------------ #
    #   PARAMETER VALUE CHANGE HANDLER
    # ------------------------------------------------------------------ #

    def onParValueChange(self, par, prev):
        """
        Called by TouchDesigner whenever any Custom Parameter on this COMP changes.
        Routes the change to master.json and pushes it live to all web pages.

        IMPORTANT: Wire this up in the COMP's callbacks:
          def onParValueChange(par, prev):
              ext.WebUIMasterExt.onParValueChange(par, prev)
        """
        if self._suppress_callbacks:
            return

        par_name = par.name
        new_value = par.eval()
        page_name = par.page.name.lower() if par.page else ''
        
        data = self._readMasterJson()
        
        # ----- THEME COLORS ----- #
        if page_name == 'themecolors':
            # Use reverse lookup to get original JSON key
            if par_name in self._par_to_json:
                _, json_key = self._par_to_json[par_name]
            else:
                json_key = par_name[5:]  # Fallback: strip 'Color'
                json_key = json_key[0].lower() + json_key[1:]
            
            data.setdefault('theme', {}).setdefault('colors', {})[json_key] = new_value
            self._writeMasterJson(data)
            
            theme_payload = json.dumps(data.get('theme', {}))
            self._execJSAll(f"window.TDUI.setTheme({theme_payload})")

        # ----- TYPOGRAPHY ----- #
        elif page_name == 'typography':
            if par_name in self._par_to_json:
                _, json_key = self._par_to_json[par_name]
            else:
                json_key = par_name[4:]  # Fallback: strip 'Typo'
                json_key = json_key[0].lower() + json_key[1:]
            
            # Handle scaleRatio as float
            val = new_value
            if json_key == 'scaleratio':
                json_key = 'scaleRatio'
                val = float(new_value)
            
            data.setdefault('theme', {}).setdefault('typography', {})[json_key] = val
            self._writeMasterJson(data)
            
            theme_payload = json.dumps(data.get('theme', {}))
            self._execJSAll(f"window.TDUI.setTheme({theme_payload})")

        # ----- CURSOR ----- #
        elif page_name == 'cursor':
            cursor = data.setdefault('cursor', {})
            if par_name == 'Cursorenabled':
                cursor['enabled'] = bool(new_value)
            elif par_name == 'Cursorcolor':
                cursor['color'] = str(new_value)
            elif par_name == 'Cursorsize':
                cursor['size'] = str(new_value)
            
            self._writeMasterJson(data)
            master_payload = json.dumps(data)
            self._execJSAll(f"window.TDUI.applyGlobalSettings({master_payload})")

        # ----- SCROLLBAR ----- #
        elif page_name == 'scrollbar':
            scrollbar = data.setdefault('scrollbar', {})
            if par_name == 'Scrollbarenabled':
                scrollbar['enabled'] = bool(new_value)
            elif par_name == 'Scrollbarcolor':
                scrollbar['color'] = str(new_value)
            elif par_name == 'Scrollbarwidth':
                scrollbar['width'] = str(new_value)
            
            self._writeMasterJson(data)
            master_payload = json.dumps(data)
            self._execJSAll(f"window.TDUI.applyGlobalSettings({master_payload})")

        # ----- TRANSITION ----- #
        elif page_name == 'transition':
            transition = data.setdefault('transition', {})
            if par_name == 'Transitiontype':
                transition['type'] = str(new_value)
            elif par_name == 'Transitionduration':
                transition['duration'] = str(new_value)
            elif par_name == 'Transitioneasing':
                transition['easing'] = str(new_value)
            
            self._writeMasterJson(data)
            trans_payload = json.dumps(transition)
            self._execJSAll(f"window.TDTransitions.init({trans_payload})")

        # ----- BACKGROUND ----- #
        elif page_name == 'background':
            bg = data.setdefault('background', {'type': 'solid', 'config': {}})
            config = bg.setdefault('config', {})
            
            if par_name == 'Bgtype':
                bg['type'] = str(new_value)
            elif par_name == 'Bgcolors':
                # Parse semicolon-separated color string back to list
                config['colors'] = [c.strip() for c in str(new_value).split(';') if c.strip()]
            elif par_name == 'Bgangle':
                config['angle'] = float(new_value)
            elif par_name == 'Bgspeed':
                config['speed'] = str(new_value)
            elif par_name == 'Bgsrc':
                config['src'] = str(new_value)
            elif par_name == 'Bgopacity':
                config['opacity'] = float(new_value)
            elif par_name == 'Bgparticlecount':
                config['count'] = int(new_value)
            
            self._writeMasterJson(data)
            bg_payload = json.dumps(bg)
            self._execJSAll(f"window.TDBackgrounds.init({bg_payload}, null)")

    # ------------------------------------------------------------------ #
    #   PUSH ALL SETTINGS TO WEB (Full refresh)
    # ------------------------------------------------------------------ #

    def PushAllToWeb(self):
        """
        Reads the current master.json and pushes ALL settings to ALL
        registered Web Render TOPs. Use this for a full refresh.
        """
        data = self._readMasterJson()
        if not data:
            return

        # Theme
        if data.get('theme'):
            payload = json.dumps(data['theme'])
            self._execJSAll(f"window.TDUI.setTheme({payload})")

        # Global settings (cursor, scrollbar)
        master_payload = json.dumps(data)
        self._execJSAll(f"window.TDUI.applyGlobalSettings({master_payload})")

        # Transition
        if data.get('transition'):
            payload = json.dumps(data['transition'])
            self._execJSAll(f"window.TDTransitions.init({payload})")

        # Background
        if data.get('background'):
            payload = json.dumps(data['background'])
            self._execJSAll(f"window.TDBackgrounds.init({payload}, null)")

        print("[WebUI Master] Full settings push complete.")
