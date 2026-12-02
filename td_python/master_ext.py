"""
============================================================================
TouchDesigner Web UI Plugin - Master Extension (master_ext.py)
============================================================================
Drop this extension onto the top-level Master COMP that controls the
entire WEB Template project.

REQUIRED CUSTOM PARAMETERS ON THIS COMP (create these manually BEFORE loading):
  - Projectpath  (Str)   : Root path of the WEB Template project folder
                            e.g., "/path/to/touchdesigner-web-ui"

This extension auto-creates parameter pages for ALL global settings:
  - Theme Colors   → Color pickers for every theme color
  - Typography     → Font name strings, font size sliders
  - Cursor         → Toggle, color picker, size slider
  - Scrollbar      → Toggle, color picker, width slider
  - Background     → Type menu, gradient colors, speed, etc.
  - Attract Loop   → Enable, type, video source, CTA, delay
  - Media          → Master volume, mute, auto-play
  - Language       → Active language, show switcher toggle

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
        'solid', 'gradient', 'image', 'video'
    ]

    # ------------------------------------------------------------------ #
    #   SETUP
    # ------------------------------------------------------------------ #

    def __init__(self, ownerComp):
        self.ownerComp = ownerComp
        self._suppress_callbacks = False
        self._web_render_tops = []  # Cache of connected Web Render TOPs
        self._par_to_json = {}     # Reverse lookup: sanitized par name → original JSON key
        self._cached_master = None # In-memory JSON cache for debounced writes
        self._master_dirty = False # Dirty flag for deferred flush
        self._flush_scheduled = False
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
        Listens on the IPv4 loopback address on port 9980 and routes messages to the correct panel based on the message prefix.
        """
        found_ws = self.ownerComp.findChildren(type=webserverDAT, name='ws_bridge', depth=1)
        ws_dat = found_ws[0] if found_ws else None

        if not ws_dat:
            try:
                ws_dat = self.ownerComp.create(webserverDAT, 'ws_bridge')
                ws_dat.nodeX = 0
                ws_dat.nodeY = -300
                ws_dat.par.localaddress = '127.0.0.1'
                ws_dat.par.port = 9980
                ws_dat.par.active = True
                print("[WebUI Master] Setup: ws_bridge (Web Server DAT) listening on 127.0.0.1:9980.")
            except Exception as e:
                print(f"[WebUI Master] Setup: Could not create ws_bridge: {e}")

        found_cb = self.ownerComp.findChildren(type=textDAT, name='ws_callbacks', depth=1)
        ws_cb = found_cb[0] if found_cb else None

        if not ws_cb and ws_dat:
            try:
                ws_cb = self.ownerComp.create(textDAT, 'ws_callbacks')
                ws_cb.nodeX = 150
                ws_cb.nodeY = -300
                print("[WebUI Master] Setup: ws_callbacks (Text DAT) created.")
            except Exception as e:
                print(f"[WebUI Master] Setup: Could not create ws_callbacks: {e}")

        # Always refresh ws_callbacks code (ensures attract:dismissed handler etc.)
        if ws_cb:
            _ws_cb_code = (
                "def onWebSocketReceiveText(webServerDAT, client, message):\n"
                "    # Format expected from JS: 'page_id|payload'\n"
                "    if '|' not in message:\n"
                "        print(f'[WebUI Master] Warning: Unprefixed WS message: {message[:80]}')\n"
                "        return\n"
                "\n"
                "    page_id, payload = message.split('|', 1)\n"
                "    _root = webServerDAT.parent().parent()\n"
                "    trans = _root.op('transitions')\n"
                "\n"
                "    # ── Attract loop dismissed → route to transition ext ──\n"
                "    if payload == 'attract:dismissed':\n"
                "        if trans and hasattr(trans.ext, 'WebUITransitionExt'):\n"
                "            trans.ext.WebUITransitionExt.OnAttractDismissed()\n"
                "        return\n"
                "\n"
                "    # ── Reset idle timer on any browser activity ──\n"
                "    if trans and hasattr(trans.ext, 'WebUITransitionExt'):\n"
                "        trans.ext.WebUITransitionExt.ResetIdleTimer()\n"
                "\n"
                "    # ── Button events → route to TRANSITION COMP (global navigation) ──\n"
                "    if payload.startswith('button:'):\n"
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
            if ws_dat:
                ws_dat.par.callbacks = ws_cb.name
            print("[WebUI Master] Setup: ws_callbacks code refreshed.")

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
        """Reads master.json, using in-memory cache if available."""
        if self._cached_master is not None:
            return self._cached_master
        path = self._getMasterJsonPath()
        if not path or not os.path.exists(path):
            return {}
        try:
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                self._cached_master = data
                return data
        except Exception as e:
            print(f"[WebUI Master] Error reading master.json: {e}")
            return {}

    def _writeMasterJson(self, data):
        """Buffers write in memory. Actual disk I/O deferred to _flushToDisk()."""
        self._cached_master = data
        self._master_dirty = True
        self._scheduleDiskFlush()

    def _scheduleDiskFlush(self):
        """Schedules a deferred disk write ~500ms from now (15 frames at 30fps)."""
        if not self._flush_scheduled:
            self._flush_scheduled = True
            run("args[0]._flushToDisk()", self, delayFrames=15, delayRef=self.ownerComp)

    def _flushToDisk(self):
        """Writes cached JSON to disk. Called by deferred run(), not directly."""
        self._flush_scheduled = False
        if self._master_dirty and self._cached_master is not None:
            path = self._getMasterJsonPath()
            if path:
                try:
                    with open(path, 'w', encoding='utf-8') as f:
                        json.dump(self._cached_master, f, indent=4, ensure_ascii=False)
                except Exception as e:
                    print(f"[WebUI Master] Flush error: {e}")
            self._master_dirty = False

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
        Reads master.json and builds the custom parameters dynamically.
        Deletes old auto-generated pages and rebuilds them.
        """
        import os
        import json
        master_path = self._getMasterJsonPath()

        # Ensure standard asset directories exist
        for d in [
            'assets/fonts', 'assets/music', 'assets/svg', 'assets/qr_codes',
            'assets/images/background', 'assets/videos/background',
            'assets/videos/attract_loop'
        ]:
            folder = os.path.join(project.folder, *d.split('/'))
            if not os.path.exists(folder):
                try: os.makedirs(folder, exist_ok=True)
                except: pass

        if not master_path or not os.path.exists(master_path):
            print("[WebUI Master] Cannot find master.json (or it is empty/missing).")
            return

        self._suppress_callbacks = True
        
        try:
            # ---- Load master.json data ---- #
            data = self._readMasterJson()
            if not data:
                print("[WebUI Master] master.json is empty or could not be read.")
                return

            # ---- Clear old auto-generated pages ---- #
            auto_pages = ['Themecolors', 'Theme Colors', 'Typography',
                          'Theme Typography', 'Cursor', 'Scrollbar',
                          'Transition', 'Background',
                          'Attract Loop', 'Media', 'Language', 'Haptic']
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
                page = self.ownerComp.appendCustomPage('Theme Colors')
                for key, value in colors.items():
                    san_name = self._sanitizeParName('Color', key)
                    self._par_to_json[san_name] = ('colors', key)
                    css_val = str(value)

                    # Detect if this color uses alpha (rgba)
                    if css_val.lower().startswith('rgba'):
                        r, g, b, a = self._cssColorToRgba(css_val)
                        par = page.appendRGBA(
                            san_name,
                            label=self._camelToLabel(key)
                        )
                        if len(par) >= 4:
                            for i, v in enumerate([r, g, b, a]):
                                par[i].default = v
                                par[i].val = v
                    else:
                        r, g, b = self._hexToRgb(css_val)
                        par = page.appendRGB(
                            san_name,
                            label=self._camelToLabel(key)
                        )
                        if len(par) >= 3:
                            for i, v in enumerate([r, g, b]):
                                par[i].default = v
                                par[i].val = v
                    
                    if key in ('textPrimary', 'accentPrimary', 'bgBase'):
                        par[0].startSection = True

            # =================== TYPOGRAPHY ============================ #
            typo = data.get('theme', {}).get('typography', {})
            if typo:
                page = self.ownerComp.appendCustomPage('Typography')
                
                # Scan for fonts
                font_files = self._scan_directory('assets/fonts', ['.ttf', '.woff', '.woff2', '.otf'])
                font_families = []
                for f in font_files:
                    family = f.split('-')[0].split('.')[0]
                    if family not in font_families:
                        font_families.append(family)
                if not font_families:
                    font_families = ['sans-serif']
                    
                for key, value in typo.items():
                    san_name = self._sanitizeParName('Typo', key)
                    self._par_to_json[san_name] = ('typography', key)
                    
                    if key in ('fontHeading', 'fontBody'):
                        par = page.appendMenu(
                            san_name,
                            label=self._camelToLabel(key)
                        )
                        if len(par) > 0:
                            menu_names = [f"'{f}', sans-serif" for f in font_families]
                            par[0].menuNames = menu_names
                            par[0].menuLabels = font_families
                            try:
                                par[0].default = str(value)
                                par[0].val = str(value)
                            except:
                                if menu_names:
                                    par[0].default = menu_names[0]
                                    par[0].val = menu_names[0]
                            if key == 'fontHeading':
                                par[0].startSection = True

                    elif key == 'scaleRatio':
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
                            if key == 'baseFontSize':
                                par[0].startSection = True

            # ===================== CURSOR & HAPTIC ===================== #
            cursor = data.get('cursor', {})
            haptic = data.get('haptic', {})
            if cursor or haptic:
                page = self.ownerComp.appendCustomPage('Cursor')
                
                par = page.appendToggle('Cursorenabled', label='Enable Cursor')
                if len(par) > 0:
                    par[0].default = int(cursor.get('enabled', True))
                    par[0].val = int(cursor.get('enabled', True))
                
                r, g, b = self._hexToRgb(cursor.get('color', '#00A19B'))
                par = page.appendRGB('Cursorcolor', label='Color')
                if len(par) >= 3:
                    for i, v in enumerate([r, g, b]):
                        par[i].default = v
                        par[i].val = v
                    par[0].startSection = True
                
                par = page.appendStr('Cursorsize', label='Size')
                if len(par) > 0:
                    par[0].default = cursor.get('size', '20px')
                    par[0].val = cursor.get('size', '20px')

                par = page.appendFloat('Cursoridletimeout', label='Idle Timeout (s)')
                if len(par) > 0:
                    par[0].default = float(cursor.get('idleTimeout', 3.0))
                    par[0].val = float(cursor.get('idleTimeout', 3.0))
                    par[0].min = 0.0
                    par[0].max = 10.0
                    par[0].clampMin = True
                    par[0].startSection = True

                par = page.appendToggle('Hapticenabled', label='Enable Haptic Feedback')
                if len(par) > 0:
                    par[0].default = int(haptic.get('enabled', True))
                    par[0].val = int(haptic.get('enabled', True))
                    par[0].startSection = True

            # ==================== SCROLLBAR ============================ #
            scrollbar = data.get('scrollbar', {})
            if scrollbar:
                page = self.ownerComp.appendCustomPage('Scrollbar')
                
                par = page.appendToggle('Scrollbarenabled', label='Enable Scrollbar')
                if len(par) > 0:
                    par[0].default = int(scrollbar.get('enabled', False))
                    par[0].val = int(scrollbar.get('enabled', False))
                
                r, g, b = self._hexToRgb(scrollbar.get('color', '#00A19B'))
                par = page.appendRGB('Scrollbarcolor', label='Color')
                if len(par) >= 3:
                    for i, v in enumerate([r, g, b]):
                        par[i].default = v
                        par[i].val = v
                    par[0].startSection = True
                
                par = page.appendStr('Scrollbarwidth', label='Width')
                if len(par) > 0:
                    par[0].default = scrollbar.get('width', '8px')
                    par[0].val = scrollbar.get('width', '8px')

            # NOTE: Transition settings are managed by the transitions
            # COMP's own Settings tab — not duplicated here.

            # ==================== BACKGROUND =========================== #
            background = data.get('background', {})
            if background:
                page = self.ownerComp.appendCustomPage('Background')
                
                par = page.appendMenu('Bgtype', label='Type')
                if len(par) > 0:
                    par[0].menuNames = self.BACKGROUND_TYPES
                    par[0].menuLabels = [t.replace('-', ' ').title() for t in self.BACKGROUND_TYPES]
                    current = background.get('type', 'solid')
                    par[0].default = current
                    par[0].val = current
                
                config = background.get('config', {})
                
                # ── Section: Gradient ──
                gradient_colors = config.get('colors', ['#050505', '#0a1628', '#050505'])
                while len(gradient_colors) < 3:
                    gradient_colors.append('#050505')

                gradient_labels = ['Gradient Start', 'Gradient Mid', 'Gradient End']
                for ci, (gc, gl) in enumerate(zip(gradient_colors[:3], gradient_labels)):
                    gname = f'Bgcolor{ci + 1}val'
                    r, g, b = self._hexToRgb(gc)
                    par = page.appendRGB(gname, label=gl)
                    if len(par) >= 3:
                        for i, v in enumerate([r, g, b]):
                            par[i].default = v
                            par[i].val = v
                        if ci == 0:
                            par[0].startSection = True
                
                par = page.appendFloat('Bgangle', label='Angle')
                if len(par) > 0:
                    par[0].default = float(config.get('angle', 135))
                    par[0].val = float(config.get('angle', 135))
                    par[0].min = 0
                    par[0].max = 360
                
                
                # ── Section: Media ──
                base_path_bg_img = '../../assets/images/background/'
                base_path_bg_vid = '../../assets/videos/background/'
                bg_img_files = self._scan_directory('assets/images/background', ['.png', '.jpg', '.jpeg', '.webp', '.svg'])
                bg_vid_files = self._scan_directory('assets/videos/background', ['.mp4', '.webm', '.mov'])
                
                bg_files = bg_img_files + bg_vid_files
                bg_paths = [base_path_bg_img + f for f in bg_img_files] + [base_path_bg_vid + f for f in bg_vid_files]
                
                if not bg_files:
                    bg_paths = ['none']
                    bg_files = ['No background media found']

                par = page.appendMenu('Bgsrc', label='Media Source')
                if len(par) > 0:
                    par[0].menuNames = bg_paths
                    par[0].menuLabels = bg_files
                    saved_src = config.get('src', '')
                    if saved_src and saved_src in bg_paths:
                        par[0].default = saved_src
                        par[0].val = saved_src
                    else:
                        par[0].default = bg_paths[0]
                        par[0].val = bg_paths[0]
                    par[0].startSection = True
                
                par = page.appendFloat('Bgopacity', label='Opacity')
                if len(par) > 0:
                    par[0].default = float(config.get('opacity', 1.0))
                    par[0].val = float(config.get('opacity', 1.0))
                    par[0].min = 0.0
                    par[0].max = 1.0
                

            # =================== ATTRACT LOOP ========================== #
            attract = data.get('attractLoop', {})
            if attract or True:  # Always create page with defaults
                page = self.ownerComp.appendCustomPage('Attract Loop')

                par = page.appendToggle('Attractenabled', label='Enabled')
                if len(par) > 0:
                    par[0].default = int(attract.get('enabled', True))
                    par[0].val = int(attract.get('enabled', True))

                attract_types = ['gradient', 'video', 'none']
                par = page.appendMenu('Attracttype', label='Type')
                if len(par) > 0:
                    par[0].menuNames = attract_types
                    par[0].menuLabels = [t.title() for t in attract_types]
                    current = attract.get('type', 'gradient')
                    par[0].default = current
                    par[0].val = current

                # ── Section: Content ──
                par = page.appendStr('Attractcta', label='CTA Text')
                if len(par) > 0:
                    par[0].default = attract.get('ctaText', 'Touch to Begin')
                    par[0].val = attract.get('ctaText', 'Touch to Begin')
                    par[0].startSection = True

                par = page.appendInt('Attractdelay', label='Delay (sec)')
                if len(par) > 0:
                    par[0].default = int(attract.get('delay', 3))
                    par[0].val = int(attract.get('delay', 3))
                    par[0].min = 0
                    par[0].max = 30

                # ── Section: Video ──
                base_path_al = '../../assets/videos/attract_loop/'
                al_files = self._scan_directory('assets/videos/attract_loop', ['.mp4', '.webm', '.mov'])
                al_paths = [base_path_al + f for f in al_files]
                
                if not al_files:
                    al_paths = ['none']
                    al_files = ['No videos found']

                par = page.appendMenu('Attractsrc', label='Video Source')
                if len(par) > 0:
                    par[0].menuNames = al_paths
                    par[0].menuLabels = al_files
                    saved_src = attract.get('src', '')
                    if saved_src and saved_src in al_paths:
                        par[0].default = saved_src
                        par[0].val = saved_src
                    else:
                        par[0].default = al_paths[0]
                        par[0].val = al_paths[0]
                    par[0].startSection = True

                par = page.appendToggle('Attractmuted', label='Mute Video')
                if len(par) > 0:
                    par[0].default = int(attract.get('muted', True))
                    par[0].val = int(attract.get('muted', True))

            # ====================== MEDIA ============================== #
            media = data.get('media', {})
            if media or True:
                page = self.ownerComp.appendCustomPage('Media')

                # ── Section: Audio ──
                par = page.appendFloat('Mediavolume', label='Master Volume')
                if len(par) > 0:
                    par[0].default = float(media.get('volume', 1.0))
                    par[0].val = float(media.get('volume', 1.0))
                    par[0].min = 0.0
                    par[0].max = 1.0

                par = page.appendToggle('Mediamuted', label='Mute All')
                if len(par) > 0:
                    par[0].default = int(media.get('muted', False))
                    par[0].val = int(media.get('muted', False))

                # ── Section: Playback ──
                par = page.appendToggle('Mediaautoplay', label='Auto-Play Videos')
                if len(par) > 0:
                    par[0].default = int(media.get('autoplay', False))
                    par[0].val = int(media.get('autoplay', False))
                    par[0].startSection = True

            # ==================== LANGUAGE ============================= #
            language = data.get('language', {})
            if language or True:
                page = self.ownerComp.appendCustomPage('Language')

                par = page.appendStr('Languageactive', label='Active Language')
                if len(par) > 0:
                    par[0].default = language.get('active', 'en')
                    par[0].val = language.get('active', 'en')

                par = page.appendToggle('Langshowswitcher', label='Show Switcher UI')
                if len(par) > 0:
                    par[0].default = int(language.get('showSwitcher', True))
                    par[0].val = int(language.get('showSwitcher', True))
                    par[0].startSection = True

            # Haptic has been moved to the Cursor page to keep settings tidy.
            pass

            print(f"[WebUI Master] Parameters built from master.json.")

        finally:
            self._suppress_callbacks = False

    # ------------------------------------------------------------------ #
    #   HELPERS: File System & Paths
    # ------------------------------------------------------------------ #

    def _scan_directory(self, rel_path, exts):
        """Scans a directory relative to project.folder for files with given extensions."""
        import os
        folder = os.path.join(project.folder, *rel_path.split('/'))
        files = []
        try:
            if not os.path.exists(folder):
                os.makedirs(folder, exist_ok=True)
            for f in os.listdir(folder):
                if any(f.lower().endswith(ext) for ext in exts):
                    files.append(f)
        except Exception as e:
            print(f"[WebUI Master] Error scanning directory {rel_path}: {e}")
        return sorted(files)

    # ------------------------------------------------------------------ #
    #   HELPERS: Naming & Labels
    # ------------------------------------------------------------------ #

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
        clean = ''.join(c for c in raw if c.isalnum())
        if clean:
            clean = clean[0].upper() + clean[1:].lower()
        if clean and clean[-1].isdigit():
            clean += 'val'
        return clean if clean else 'Param'

    # ------------------------------------------------------------------ #
    #   HELPERS: Color conversion (CSS ↔ TD float tuples)
    # ------------------------------------------------------------------ #

    def _hexToRgb(self, hex_str):
        """Converts '#RRGGBB' to (r, g, b) floats 0.0–1.0."""
        h = hex_str.strip().lstrip('#')
        if len(h) == 3:
            h = h[0]*2 + h[1]*2 + h[2]*2
        if len(h) < 6:
            h = h.ljust(6, '0')
        r = int(h[0:2], 16) / 255.0
        g = int(h[2:4], 16) / 255.0
        b = int(h[4:6], 16) / 255.0
        return (r, g, b)

    def _cssColorToRgba(self, css_str):
        """Parses 'rgba(20, 20, 20, 0.7)' into (r, g, b, a) floats 0.0–1.0."""
        import re
        m = re.match(r'rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)(?:\s*,\s*([\d.]+))?\s*\)', css_str)
        if m:
            r = float(m.group(1)) / 255.0
            g = float(m.group(2)) / 255.0
            b = float(m.group(3)) / 255.0
            a = float(m.group(4)) if m.group(4) else 1.0
            return (r, g, b, a)
        # Fallback: try hex
        rgb = self._hexToRgb(css_str)
        return (rgb[0], rgb[1], rgb[2], 1.0)

    def _rgbToHex(self, r, g, b):
        """Converts TD float (0.0–1.0) RGB back to '#RRGGBB'."""
        ri = max(0, min(255, int(round(r * 255))))
        gi = max(0, min(255, int(round(g * 255))))
        bi = max(0, min(255, int(round(b * 255))))
        return f'#{ri:02X}{gi:02X}{bi:02X}'

    def _rgbaToCSS(self, r, g, b, a):
        """Converts TD float (0.0–1.0) RGBA back to 'rgba(r, g, b, a)'."""
        ri = max(0, min(255, int(round(r * 255))))
        gi = max(0, min(255, int(round(g * 255))))
        bi = max(0, min(255, int(round(b * 255))))
        return f'rgba({ri}, {gi}, {bi}, {round(a, 2)})'

    def _readColorPar(self, par_name):
        """
        Reads an RGB or RGBA color ParGroup and returns its CSS string.
        Checks how many channels the parameter group has (3=RGB, 4=RGBA).
        """
        try:
            pg = getattr(self.ownerComp.parGroup, par_name, None)
            if pg is None:
                return '#FFFFFF'
            vals = [p.eval() for p in pg]
            if len(vals) >= 4:
                return self._rgbaToCSS(*vals[:4])
            elif len(vals) >= 3:
                return self._rgbToHex(*vals[:3])
        except Exception:
            pass
        return '#FFFFFF'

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

        # Fix 1: Defensive rebuild if _par_to_json lost on restart
        if not self._par_to_json:
            print("[WebUI Master] Warning: _par_to_json empty, rebuilding...")
            self.BuildParameters()
            if not self._par_to_json:
                return  # master.json is probably missing

        par_name = par.name
        new_value = par.eval()
        page_name = par.page.name.lower() if par.page else ''
        
        data = self._readMasterJson()
        
        # ----- THEME COLORS ----- #
        if page_name == 'theme colors':
            # Color pars fire per-channel (r/g/b/a). Strip channel suffix
            # to find the base par name in our lookup table.
            base_name = par_name.rstrip('rgba0123456789')
            if not base_name:
                base_name = par_name

            # Find the lookup entry
            lookup_name = None
            for candidate in (par_name, base_name, base_name.rstrip('r')):
                if candidate in self._par_to_json:
                    lookup_name = candidate
                    break

            if lookup_name:
                _, json_key = self._par_to_json[lookup_name]
            else:
                return  # Unknown parameter — ignore

            # Read the full color value from the ParGroup (not the single channel)
            css_color = self._readColorPar(lookup_name)
            data.setdefault('theme', {}).setdefault('colors', {})[json_key] = css_color
            self._writeMasterJson(data)

            theme_payload = json.dumps(data.get('theme', {}))
            self._execJSAll(f"window.TDUI.setTheme({theme_payload})")

        # ----- TYPOGRAPHY ----- #
        elif page_name == 'theme typography':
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

        # ----- CURSOR & HAPTIC ----- #
        elif page_name == 'cursor':
            cursor = data.setdefault('cursor', {})
            if par_name == 'Cursorenabled':
                cursor['enabled'] = bool(new_value)
            elif par_name.startswith('Cursorcolor'):
                cursor['color'] = self._readColorPar('Cursorcolor')
            elif par_name == 'Cursorsize':
                cursor['size'] = str(new_value)
            elif par_name == 'Cursoridletimeout':
                cursor['idleTimeout'] = float(new_value)
            elif par_name == 'Hapticenabled':
                haptic = data.setdefault('haptic', {})
                haptic['enabled'] = bool(new_value)
            
            self._writeMasterJson(data)
            master_payload = json.dumps(data)
            self._execJSAll(f"window.TDUI.applyGlobalSettings({master_payload})")

        # ----- SCROLLBAR ----- #
        elif page_name == 'scrollbar':
            scrollbar = data.setdefault('scrollbar', {})
            if par_name == 'Scrollbarenabled':
                scrollbar['enabled'] = bool(new_value)
            elif par_name.startswith('Scrollbarcolor'):
                scrollbar['color'] = self._readColorPar('Scrollbarcolor')
            elif par_name == 'Scrollbarwidth':
                scrollbar['width'] = str(new_value)
            
            self._writeMasterJson(data)
            master_payload = json.dumps(data)
            self._execJSAll(f"window.TDUI.applyGlobalSettings({master_payload})")

        # ----- BACKGROUND ----- #
        elif page_name == 'background':
            bg = data.setdefault('background', {'type': 'solid', 'config': {}})
            config = bg.setdefault('config', {})
            
            if par_name == 'Bgtype':
                bg['type'] = str(new_value)
            elif par_name.startswith('Bgcolor'):
                # Read all 3 gradient color pickers and rebuild the colors array
                grad = []
                for ci in range(1, 4):
                    gname = f'Bgcolor{ci}val'
                    grad.append(self._readColorPar(gname))
                config['colors'] = grad
            elif par_name == 'Bgangle':
                config['angle'] = float(new_value)
            elif par_name == 'Bgsrc':
                config['src'] = str(new_value)
            elif par_name == 'Bgopacity':
                config['opacity'] = float(new_value)
            
            self._writeMasterJson(data)
            bg_payload = json.dumps(bg)
            self._execJSAll(f"window.TDBackgrounds.init({bg_payload}, null)")

        # ----- ATTRACT LOOP ----- #
        elif page_name == 'attract loop':
            attract = data.setdefault('attractLoop', {})
            if par_name == 'Attractenabled':
                attract['enabled'] = bool(new_value)
            elif par_name == 'Attracttype':
                attract['type'] = str(new_value)
            elif par_name == 'Attractsrc':
                attract['src'] = str(new_value)
            elif par_name == 'Attractcta':
                attract['ctaText'] = str(new_value)
            elif par_name == 'Attractdelay':
                attract['delay'] = int(new_value)
            elif par_name == 'Attractmuted':
                attract['muted'] = bool(new_value)

            self._writeMasterJson(data)
            attract_payload = json.dumps(attract)
            self._execJSAll(f"window.TDAttractLoop.init({attract_payload})")

        # ----- MEDIA ----- #
        elif page_name == 'media':
            media = data.setdefault('media', {})
            if par_name == 'Mediavolume':
                media['volume'] = float(new_value)
                self._writeMasterJson(data)
                self._execJSAll(f"window.TDVideoPlayer.setVolume({float(new_value)})")
            elif par_name == 'Mediamuted':
                media['muted'] = bool(new_value)
                self._writeMasterJson(data)
                muted_str = 'true' if bool(new_value) else 'false'
                self._execJSAll(f"window.TDVideoPlayer.setMuted({muted_str})")
            elif par_name == 'Mediaautoplay':
                media['autoplay'] = bool(new_value)
                self._writeMasterJson(data)

        # ----- LANGUAGE ----- #
        elif page_name == 'language':
            language = data.setdefault('language', {})
            if par_name == 'Languageactive':
                lang_code = str(new_value).strip()
                language['active'] = lang_code
                self._writeMasterJson(data)
                safe_lang = json.dumps(lang_code)  # Properly escapes quotes
                self._execJSAll(f"window.TDUI.switchLanguage({safe_lang})")
            elif par_name == 'Langshowswitcher':
                language['showSwitcher'] = bool(new_value)
                self._writeMasterJson(data)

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

        # Global settings (cursor, scrollbar, attract loop)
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

        # Media (video player global settings)
        if data.get('media'):
            vol = data['media'].get('volume', 1.0)
            muted = 'true' if data['media'].get('muted', False) else 'false'
            self._execJSAll(f"window.TDVideoPlayer.setVolume({vol})")
            self._execJSAll(f"window.TDVideoPlayer.setMuted({muted})")

        # Language
        if data.get('language', {}).get('active'):
            lang = json.dumps(data['language']['active'])
            self._execJSAll(f"window.TDUI.switchLanguage({lang})")

        print("[WebUI Master] Full settings push complete.")
