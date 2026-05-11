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


class WebUIPanelExt:

    # ------------------------------------------------------------------ #
    #   SETUP
    # ------------------------------------------------------------------ #
    
    def __init__(self, ownerComp):
        self.ownerComp = ownerComp
        self._schema = None            # Cached schema from the last page load
        self._suppress_callbacks = False  # Guard to prevent loops during bulk updates
        self._nav_target = ''          # Stores the pending navigation URL
        print("[WebUI Panel] Extension initialized.")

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
        """Returns the Web Render TOP operator reference."""
        name = self.ownerComp.par.Webrendertop.eval() if hasattr(self.ownerComp.par, 'Webrendertop') else 'webrender1'
        try:
            return self.ownerComp.op(name)
        except Exception:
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
            auto_page_names = ['Navigation', 'Content', 'Positions', 'Animations', 'Pagesettings']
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
                if par and len(par) > 0:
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
                if par_x and len(par_x) > 0:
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
                if par_y and len(par_y) > 0:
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
                if par and len(par) > 0:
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
            if par_bg and len(par_bg) > 0:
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
                if par_info and len(par_info) > 0:
                    par_info[0].default = comp_list
                    par_info[0].val = comp_list
                    par_info[0].readOnly = True

            # ================ NAVIGATION PAGE ============================ #
            nav_page = self.ownerComp.appendCustomPage('Navigation')
            
            # Pulse parameters — momentary True when user clicks a nav button
            par_next = nav_page.appendPulse(
                'Navnext',
                label='Next Page Pressed'
            )

            par_prev = nav_page.appendPulse(
                'Navprev',
                label='Prev Page Pressed'
            )

            # Generic button press pulse (for any button)
            par_btn = nav_page.appendPulse(
                'Navbtnpressed',
                label='Any Button Pressed'
            )

            # Read-only: shows what URL the user tried to navigate to
            par_target = nav_page.appendStr(
                'Navtarget',
                label='Target URL (Read-Only)'
            )
            if par_target and len(par_target) > 0:
                par_target[0].default = ''
                par_target[0].val = ''
                par_target[0].readOnly = True
            
            # Read-only: shows the extracted folder name
            par_folder = nav_page.appendStr(
                'Navtargetfolder',
                label='Target Folder (Read-Only)'
            )
            if par_folder and len(par_folder) > 0:
                par_folder[0].default = ''
                par_folder[0].val = ''
                par_folder[0].readOnly = True

            # Button to confirm navigation (user presses this in TD to go)
            par_go = nav_page.appendPulse(
                'Navgo',
                label='Go To Target Page'
            )

            print(f"[WebUI Panel] Built {len(all_ids)} content params, "
                  f"{len(all_ids)} position pairs, "
                  f"{len(anim_data)} animation params, "
                  f"+ navigation pulse controls.")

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

        # ----- NAVIGATION parameters ----- #
        elif page == 'navigation':
            if par_name == 'Navgo':
                # User pressed "Go To Target Page" in TD
                self.GoToTarget()

    # ------------------------------------------------------------------ #
    #   CEF QUERY HANDLER (Messages FROM the web page)
    # ------------------------------------------------------------------ #

    def OnCefQuery(self, request):
        """
        Called when the Web Render TOP receives a cefQuery message from JavaScript.
        
        IMPORTANT: Wire this up in the Web Client DAT's callbacks:
          def onQuery(webClientDAT, id, request, response):
              ext.WebUIPanelExt.OnCefQuery(request)
              response.default = True
        
        Expected messages:
          "schema:{...}"       → Auto-build parameters
          "navigating:url"     → Sync page selection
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
            
        elif request.startswith("navigating:"):
            target_url = request[len("navigating:"):]
            print(f"[WebUI Panel] Navigation button pressed → {target_url}")
            
            # Extract folder name from relative URL
            # e.g., "../page_one/index.html" → "page_one"
            if '/pages/' in target_url:
                folder = target_url.split('/pages/')[1].split('/')[0]
            else:
                parts = target_url.replace('\\', '/').rstrip('/').split('/')
                folder = parts[-2] if len(parts) >= 2 else parts[-1].replace('.html', '')
            
            # Store the target (do NOT navigate yet — TD decides when)
            self._nav_target = target_url
            
            # Update the read-only target parameters so the user can see them
            self._suppress_callbacks = True
            try:
                if hasattr(self.ownerComp.par, 'Navtarget'):
                    self.ownerComp.par.Navtarget = target_url
                if hasattr(self.ownerComp.par, 'Navtargetfolder'):
                    self.ownerComp.par.Navtargetfolder = folder
            finally:
                self._suppress_callbacks = False
            
            # Pulse the appropriate direction parameter
            # Detect direction: check for 'prev' in the URL path or button context
            # Also treat navigating back to start_page as "prev"
            is_prev = ('prev' in target_url.lower() or folder == 'start_page')
            is_next = not is_prev
            
            if is_next and hasattr(self.ownerComp.par, 'Navnext'):
                self.ownerComp.par.Navnext.pulse()
                print(f"[WebUI Panel] ▶ Navnext PULSED (target: {folder})")
            elif is_prev and hasattr(self.ownerComp.par, 'Navprev'):
                self.ownerComp.par.Navprev.pulse()
                print(f"[WebUI Panel] ◀ Navprev PULSED (target: {folder})")
            
            # Always pulse the generic button-press parameter
            if hasattr(self.ownerComp.par, 'Navbtnpressed'):
                self.ownerComp.par.Navbtnpressed.pulse()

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
            print(f"[WebUI Panel] Unknown cefQuery: {request[:80]}")

    # ------------------------------------------------------------------ #
    #   NAVIGATION CONTROL
    # ------------------------------------------------------------------ #

    def GoToTarget(self):
        """
        Actually navigate to the stored target URL.
        Call this from TD when you're ready to change pages.
        
        Typical usage:
          - Wire a CHOP Execute to Navnext pulse → call GoToTarget()
          - Or press the "Go To Target Page" pulse button manually
        """
        if not self._nav_target:
            print("[WebUI Panel] No pending navigation target.")
            return
        
        target = self._nav_target
        print(f"[WebUI Panel] Executing navigation → {target}")
        
        # Extract folder name for Selectpage
        if '/pages/' in target:
            folder = target.split('/pages/')[1].split('/')[0]
        else:
            parts = target.replace('\\', '/').rstrip('/').split('/')
            folder = parts[-2] if len(parts) >= 2 else parts[-1].replace('.html', '')
        
        # Update Selectpage and navigate
        self.ownerComp.par.Selectpage = folder
        self.OnPageChanged()
        
        # Clear the pending target
        self._nav_target = ''

    # ------------------------------------------------------------------ #
    #   PAGE CHANGE HANDLER
    # ------------------------------------------------------------------ #

    def OnPageChanged(self):
        """
        Call this when the Selectpage parameter changes (e.g., via a 
        parameter callback or a script trigger).
        
        It navigates the Web Render TOP to the new page and the schema 
        callback will auto-rebuild the parameters.
        """
        page = self.ownerComp.par.Selectpage.eval()
        project = self._getProjectPath()
        
        if not page or not project:
            return
        
        url = os.path.join(project, 'pages', page, 'index.html')
        # Normalize path separators for the web renderer
        url = url.replace('\\', '/')
        
        web = self._getWebRenderTop()
        if web:
            # Set the URL parameter on the Web Render TOP
            try:
                web.par.url = url
                print(f"[WebUI Panel] Navigated to: {page}")
            except Exception:
                # Fallback: try executeJavaScript navigation
                self._execJS(f"window.location.href = '{url}'")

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

