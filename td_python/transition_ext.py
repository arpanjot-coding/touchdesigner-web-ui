"""
TouchDesigner Web UI - Transition Extension (Single COMP)
=========================================================
Self-contained transition engine — NO physical wires to page panels.

  select_current (Select TOP)    → reads active page's web_render_out
  select_next    (Select TOP)    → reads target page's web_render_out
  select_effect  (Select TOP)    → reads active effect from transition_effects/

When GoToPage("page_one") is called:
  1. Set select_next ← web_page_one's web_render_out
  2. Blend from select_current → select_next
  3. When done: set select_current ← web_page_one, reset blend

TABS:
  Settings           → transition type, duration, easing, idle timeout, status
  Page Manager        → per-page "Next Page" routing graph (single-flow)
  Transition Effects  → global + per-page visual effect overrides
  Navigation Buttons  → remappable menu buttons (only if menu_ buttons exist)

NAVIGATION ACTIONS (from HTML data-td-action):
  page:<name>  → go to specific page (remapped if menu_ button)
  next         → next page (from Page Manager routing graph)
  back / prev  → previous page (reverse lookup of routing graph)
  home / start → first page
  reset        → reload current
  pulse        → non-nav (forwarded to panel)

BUTTON ID NAMING CONVENTION:
  button_*     → single-flow navigation (back/forward via Page Manager)
  menu_*       → menu navigation (shows in Navigation Buttons tab)

TOUCH INPUT:
  Mouse/keyboard does NOT flow through this COMP.
  The touch_exec at project1 level calls GetActiveWebTop()
  which returns the Web Render TOP inside the active panel.
  Input goes DIRECTLY to the CEF browser instance.
"""

import time
import os
import re


class WebUITransitionExt:

    def __init__(self, ownerComp):
        self.comp = ownerComp

        self._active_page   = ''
        self._target_page   = ''
        self._transitioning = False
        self._nav_map       = {}
        self._page_order    = []

        # Idle timeout state
        self._last_activity      = time.time()
        self._idle_warned        = False
        self._idle_check_active  = False
        self._session_active     = False
        self._attract_loop_active = False   # True while attract overlay is showing
        self._attract_start_time = 0        # Watchdog: when attract was triggered
        self._pending_attract    = False    # Deferred attract (waits for transition)

        self.NAV_ACTIONS = ('page', 'next', 'back', 'prev', 'previous',
                           'home', 'start', 'reset')

        print(f"[Transition] Initializing {ownerComp.name}...")
        self._createInputOutputSlots()

        run("args[0]._ensureCustomPars()", self, delayFrames=5,  delayRef=ownerComp)
        run("args[0]._SetupParExec()",     self, delayFrames=8,  delayRef=ownerComp)
        run("args[0].Build()",             self, delayFrames=15, delayRef=ownerComp)

        # Start idle check loop
        run("args[0]._startIdleCheckLoop()", self, delayFrames=20, delayRef=ownerComp)

    # ------------------------------------------------------------------ #
    #  INPUT / OUTPUT SLOTS — created on init
    # ------------------------------------------------------------------ #

    def _createInputOutputSlots(self):
        """Creates Out TOP only. NO In TOPs — pages are read via Select TOPs."""
        comp = self.comp

        # DESTROY any legacy In TOPs from old architecture
        for name in ('in_current', 'in_next', 'in_custom', 'in_usercustom'):
            old = comp.op(name)
            if old:
                old.destroy()

        # Out TOP only (for transitions_out preview)
        if not comp.op('out1'):
            o = comp.create(outTOP, 'out1')
            o.nodeX = 750; o.nodeY = -150

    def _sanitizePageName(self, page_name):
        """Sanitizes a page name for use in parameter naming.
        Strips spaces, dashes, underscores so 'start_page' → 'startpage'."""
        return page_name.replace(' ', '').replace('-', '').replace('_', '')

    # ------------------------------------------------------------------ #
    #  CUSTOM PARAMETERS
    # ------------------------------------------------------------------ #

    def _ensureCustomPars(self):
        if any(p.name == 'Settings' for p in self.comp.customPages):
            # Migration for existing components: add missing parameters
            s = [p for p in self.comp.customPages if p.name == 'Settings'][0]
            if not hasattr(self.comp.par, 'Idleaction'):
                ia = s.appendMenu('Idleaction', label='On Idle Timeout')[0]
                ia.menuNames  = ['home', 'attract']
                ia.menuLabels = ['Go to Home Page', 'Play Attract Loop']
                ia.val = 'attract'
            # Transitioneffect + Refresheffects live on the Transition Effects tab
            # Per-page routing lives on the Page Manager tab
            # Both are created dynamically in SetNavMap()
            return

        # Also clean up legacy tab names from previous versions
        for page in list(self.comp.customPages):
            if page.name in ('Setup', 'Debug', 'Operations'):
                page.destroy()

        s = self.comp.appendCustomPage('Settings')

        # ── Section: Transition ──
        tt = s.appendMenu('Transitiontype', label='Transition Type')[0]
        tt.menuNames  = ['fade', 'slideleft', 'slideright']
        tt.menuLabels = ['Fade', 'Slide Left', 'Slide Right']
        tt.val = 'fade'

        dur = s.appendFloat('Duration', label='Duration (sec)')[0]
        dur.val = 0.4; dur.min = 0.05; dur.max = 5.0; dur.default = 0.4

        ea = s.appendMenu('Easing', label='Easing')[0]
        ea.menuNames  = ['linear', 'easein', 'easeout', 'easeinout']
        ea.menuLabels = ['Linear', 'Ease-In', 'Ease-Out', 'Ease-In-Out']
        ea.val = 'linear'

        # ── Section: Idle Timeout ──
        ia = s.appendMenu('Idleaction', label='On Idle Timeout')[0]
        ia.menuNames  = ['home', 'attract']
        ia.menuLabels = ['Go to Home Page', 'Play Attract Loop']
        ia.val = 'attract'
        ia.startSection = True

        idle = s.appendFloat('Idletimeout', label='Idle Timeout (sec)')[0]
        idle.val = 60; idle.min = 0; idle.max = 600; idle.default = 60

        warn = s.appendFloat('Idlewarning', label='Warning Duration (sec)')[0]
        warn.val = 10; warn.min = 0; warn.max = 60; warn.default = 10

        wt = s.appendStr('Idlewarningtext', label='Warning Message')[0]
        wt.val = 'Touch the screen to continue...'

        ri = s.appendPulse('Resetidle', label='Reset Idle Timer')

        # ── Section: Status (read-only) ──
        ap = s.appendStr('Activepage', label='Active Page')[0]
        ap.readOnly = True; ap.val = ''
        ap.startSection = True

        st = s.appendStr('Status', label='Status')[0]
        st.readOnly = True; st.val = 'Initializing...'

    def _SetupParExec(self):
        par_exec = self.comp.op('par_exec')
        if not par_exec:
            try:
                par_exec = self.comp.create(parameterexecuteDAT, 'par_exec')
                par_exec.nodeX = 200; par_exec.nodeY = 150
            except Exception as e:
                print(f"[Transition] par_exec error: {e}"); return

        code = (
            "def onPulse(par):\n"
            "    ext = par.owner.ext\n"
            "    if hasattr(ext, 'WebUITransitionExt'):\n"
            "        ext.WebUITransitionExt.onPulse(par)\n"
            "\n"
            "def onValueChange(par, prev):\n"
            "    ext = par.owner.ext\n"
            "    if hasattr(ext, 'WebUITransitionExt'):\n"
            "        ext.WebUITransitionExt.onParValueChange(par, prev)\n"
        )
        par_exec.text = code
        try: par_exec.par.op = self.comp.path
        except: pass
        try: par_exec.par.pars = '*'
        except: pass
        try: par_exec.par.pulse = True
        except AttributeError: pass
        try: par_exec.par.valuechange = True
        except AttributeError: pass

    # ------------------------------------------------------------------ #
    #  PUBLIC API
    # ------------------------------------------------------------------ #

    def Build(self):
        """Builds the internal blend network."""
        self._updateStatus("Building...")
        try:
            self._buildBlendNetwork()
            # Auto-populate the transition effects dropdown
            self._refreshEffectsList()
            self._updateStatus(f"Ready. Page: {self._active_page or '(none)'}")
            print("[Transition] Blend network built.")
        except Exception as e:
            self._updateStatus(f"Build error: {e}")
            import traceback; traceback.print_exc()

    def SetNavMap(self, page_list):
        """Called by bootstrap. Registers pages and wires the initial page."""
        self._page_order = list(page_list)
        self._nav_map = {name: f'web_{name}' for name in page_list}

        # Write nav_map Table DAT
        nav_dat = self.comp.op('nav_map')
        if nav_dat:
            nav_dat.clear()
            nav_dat.appendRow(['page_name', 'panel_name', 'page_index'])
            for i, name in enumerate(page_list):
                nav_dat.appendRow([name, f'web_{name}', i])

        print(f"[Transition] Nav map: {page_list}")

        # Set initial state (inputs are pre-wired by bootstrap)
        if page_list:
            first = page_list[0]
            self._active_page = first

            # Wire initial page via Select TOP (no physical connection)
            self._wirePanel('current', first)
            self._applyBlend(0.0)
            self._updateActivePage()
            self._updateStatus(f"Ready. Page: {first}")

            # Save current routing before rebuilding Page Manager tab
            self._saveRouting()

            # Build Page Manager tab (navigation routing)
            self._buildPageManagerTab(page_list)

            # Build Transition Effects tab (effect selection)
            self._buildTransitionEffectsTab(page_list)

            # Build Navigation Buttons tab (only if multi-button pages exist)
            self._buildNavigationButtonsTab(page_list)

            # Auto-start idle tracking
            self._last_activity = time.time()
            self._session_active = True

    def GoToPage(self, page_name):
        """Navigate to a page by name."""
        if self._transitioning:
            print(f"[Transition] Busy — ignoring GoToPage('{page_name}').")
            return
        if page_name == self._active_page:
            return
        if page_name not in self._nav_map:
            print(f"[Transition] Unknown page '{page_name}'. "
                  f"Available: {list(self._nav_map.keys())}")
            return
        self._startTransition(page_name)

    def NextPage(self):
        """Navigate to the next page using the Page Manager routing graph.
        Reads the Pg<name>next dropdown. Falls back to linear order
        only if the Page Manager params don't exist yet."""
        if not self._page_order or not self._active_page:
            return

        # 1. Try Page Manager routing (Pg<safe>next dropdown)
        safe = self._sanitizePageName(self._active_page)
        par_name = f'Pg{safe}next'
        if hasattr(self.comp.par, par_name):
            target = str(getattr(self.comp.par, par_name).eval())
            if target == 'off':
                # Dead end — no forward navigation from this page
                print(f"[Transition] NextPage: '{self._active_page}' is set to Off (dead end).")
                return
            if target and target != self._active_page and target in self._nav_map:
                self.GoToPage(target)
                return
            elif target and target not in self._nav_map:
                print(f"[Transition] NextPage: target '{target}' not in nav map.")
            return  # Page Manager exists but no valid target — stop here

        # 2. Fallback: linear page order (only if Page Manager not built yet)
        try:
            idx = self._page_order.index(self._active_page)
            if idx + 1 < len(self._page_order):
                self.GoToPage(self._page_order[idx + 1])
        except ValueError:
            pass

    def PrevPage(self):
        """Navigate to the previous page using reverse lookup of the routing graph.
        Finds which page has the current page as its 'next' destination.
        Falls back to linear order if no reverse mapping found."""
        if not self._page_order or not self._active_page:
            return

        # 1. Reverse lookup: find which page's Pg<name>next points to us
        for page_name in self._page_order:
            safe = self._sanitizePageName(page_name)
            par_name = f'Pg{safe}next'
            if hasattr(self.comp.par, par_name):
                target = str(getattr(self.comp.par, par_name).eval())
                if target == self._active_page:
                    self.GoToPage(page_name)
                    return

        # 2. Fallback: linear page order
        try:
            idx = self._page_order.index(self._active_page)
            if idx - 1 >= 0:
                self.GoToPage(self._page_order[idx - 1])
        except ValueError:
            pass

    def GetActiveWebTop(self):
        """Returns the Web Render TOP for mouse/keyboard routing.
        During transitions → returns INCOMING page (what user will land on).
        At idle → returns current page."""
        page = self._target_page if self._transitioning else self._active_page
        if not page:
            return None
        panel = self.comp.parent().op(f'web_{page}')
        if panel:
            wt_name = 'web_page_path'
            if hasattr(panel.par, 'Webrendertop'):
                wt_name = panel.par.Webrendertop.eval() or 'web_page_path'
            return panel.op(wt_name)
        return None

    def GetActivePageName(self):
        return self._active_page



    def OnButtonEvent(self, payload, source_page_id=''):
        """Handles button events. Nav actions handled here;
        non-nav actions forwarded back to the source panel."""
        parts = payload.split(':')
        button_id   = parts[1] if len(parts) > 1 else 'unknown'
        action      = parts[2] if len(parts) > 2 else 'pulse'
        target_page = parts[3] if len(parts) > 3 and action == 'page' else ''

        # Debug table
        b_dat = self.comp.op('last_button_press')
        if b_dat:
            b_dat.clear()
            b_dat.appendRow(['button_id', 'action', 'target_page', 'source'])
            b_dat.appendRow([button_id, action, target_page, source_page_id])

        # Track ALL button presses in analytics (unconditionally)
        analytics = self._getAnalytics()
        if analytics:
            analytics.TrackButtonPress(
                source_page_id, button_id, action
            )

        # ── Navigation → handle ──
        if action in self.NAV_ACTIONS:
            print(f'[Transition] Nav: {button_id} → {action} {target_page}')
            if action == 'page' and target_page:
                # button_* = single-flow → route through Page Manager graph
                if button_id.startswith('button_'):
                    # Check if source page is a dead end (Off)
                    safe = self._sanitizePageName(source_page_id)
                    par_name = f'Pg{safe}next'
                    if hasattr(self.comp.par, par_name):
                        route = str(getattr(self.comp.par, par_name).eval())
                        if route == 'off':
                            print(f"[Transition] Blocked: '{source_page_id}' "
                                  f"is Off (dead end).")
                            return
                    # Determine direction from HTML target hint
                    try:
                        cur_idx = self._page_order.index(self._active_page)
                        tgt_idx = self._page_order.index(target_page)
                        if tgt_idx > cur_idx:
                            self.NextPage()
                        else:
                            self.PrevPage()
                    except ValueError:
                        self.GoToPage(target_page)
                else:
                    # menu_* = direct navigation with optional remap
                    remapped = self._getRemappedTarget(
                        source_page_id, button_id, target_page
                    )
                    self.GoToPage(remapped)
            elif action == 'next':
                self.NextPage()
            elif action in ('back', 'prev', 'previous'):
                self.PrevPage()
            elif action in ('home', 'start'):
                if self._page_order:
                    self.GoToPage(self._page_order[0])
            elif action == 'reset':
                self._wirePanel('current', self._active_page)
                self._applyBlend(0.0)
        else:
            # ── Non-nav (pulse) → forward to source panel ──
            panel = self.comp.parent().op(f'web_{source_page_id}')
            if panel and hasattr(panel.ext, 'WebUIPanelExt'):
                panel.ext.WebUIPanelExt.OnCefQuery(payload)

    def OnTimer(self, channel, sampleIndex, val, prev):
        if channel.name == 'fraction':
            self._applyBlend(val)
        elif channel.name == 'done' and val == 1 and prev == 0:
            self._finishTransition()

    # ------------------------------------------------------------------ #
    #  DYNAMIC WIRING — changes Select TOP paths (no physical wires)
    # ------------------------------------------------------------------ #

    def _wirePanel(self, slot, page_name):
        """Points a Select TOP at a page panel's web_render_out.
        slot: 'current' or 'next' — maps to select_current / select_next."""
        select_name = f'select_{slot}'
        sel = self.comp.op(select_name)
        if not sel:
            print(f"[Transition] Wire: Select TOP '{select_name}' not found.")
            return

        panel_name = f'web_{page_name}'
        panel = self.comp.parent().op(panel_name)
        if not panel:
            print(f"[Transition] Wire: panel '{panel_name}' not found.")
            return

        # Read the page's web render output — the Null TOP inside the panel
        sel.par.top = f'../{panel_name}/web_render_out'
        print(f"[Transition] Wire: {select_name} → ../{panel_name}/web_render_out")

    # ------------------------------------------------------------------ #
    #  STATE MACHINE
    # ------------------------------------------------------------------ #

    def _startTransition(self, target_page):
        self._pending_attract = False  # Cancel any deferred attract
        self.ResetIdleTimer()          # Active navigation = active user
        self._transitioning = True
        self._target_page   = target_page
        self._claimBackgroundTop()
        self._updateStatus(f"{self._active_page} → {target_page}")

        # Track page change in analytics
        analytics = self._getAnalytics()
        if analytics:
            analytics.TrackPageEnter(target_page)

        # Activate incoming panel
        self._setPanelActive(target_page, True)

        # Rewire select_next ← incoming panel
        self._wirePanel('next', target_page)

        # Activate custom effect if selected
        effect_name = self._getSelectedEffect()
        if effect_name and effect_name != 'none':
            te = self.comp.parent().op('transition_effects')
            if te and hasattr(te.ext, 'TransitionEffectContainerExt'):
                te.ext.TransitionEffectContainerExt.ActivateEffect(effect_name)
                # Update select_effect to point to the right out1
                sel = self.comp.op('select_effect')
                path = te.ext.TransitionEffectContainerExt.GetEffectPath(effect_name)
                if sel:
                    sel.par.top = path or ''

        self._updateEffectSwitch()

        # Start timer
        timer = self.comp.op('timer1')
        if timer:
            dur = self.comp.par.Duration.eval() if hasattr(self.comp.par, 'Duration') else 0.4
            timer.par.length = dur
            timer.par.initialize.pulse()
            timer.par.start.pulse()

    def _finishTransition(self):
        self._applyBlend(1.0)
        old_page = self._active_page

        # Rewire select_current ← new page (now current)
        self._wirePanel('current', self._target_page)
        self._applyBlend(0.0)

        self._active_page   = self._target_page
        self._target_page   = ''
        self._transitioning = False

        # Deactivate old panel
        if old_page and old_page != self._active_page:
            run("args[0]._setPanelActive(args[1], False)",
                self, old_page, delayFrames=3, delayRef=self.comp)

        # Deactivate transition effects (save GPU) — deferred by 2 frames
        # to avoid clearing select_effect before the switch reads the final frame
        run("args[0]._deactivateTransitionEffects()", self,
            delayFrames=2, delayRef=self.comp)

        self._updateActivePage()
        self._updateStatus(f"Idle. Page: {self._active_page}")

        # Ensure attract loop is NOT showing on the new active page
        # (it may have been auto-started by the JS boot sequence)
        if not getattr(self, '_pending_attract', False):
            self._stopAttractOnPage(self._active_page)

        # Hide navigation buttons if the new page is a dead end (Off)
        self._hideDeadEndButtons(self._active_page)

        # Deferred attract trigger (from _onIdleReset — waits for transition)
        if getattr(self, '_pending_attract', False):
            self._pending_attract = False
            self._attract_loop_active = True
            self._attract_start_time = time.time()
            print("[Transition] Showing attract loop (deferred after transition).")
            self._triggerAttractLoopOnAllPanels()

    # ------------------------------------------------------------------ #
    #  PANEL ACTIVE TOGGLING
    # ------------------------------------------------------------------ #

    def _setPanelActive(self, page_name, active):
        panel = self.comp.parent().op(f'web_{page_name}')
        if panel and hasattr(panel.par, 'Active'):
            try: panel.par.Active = active
            except: pass
        # When activating a panel, defer a JS call to stop any attract overlay
        # that may have been auto-started by the page's boot sequence
        if active and not self._attract_loop_active:
            run("args[0]._stopAttractOnPage(args[1])", self, page_name,
                delayFrames=10, delayRef=self.comp)

    def _updateActivePage(self):
        try:
            if hasattr(self.comp.par, 'Activepage'):
                self.comp.par.Activepage = self._active_page
        except: pass

    # ------------------------------------------------------------------ #
    #  BLEND
    # ------------------------------------------------------------------ #

    def _applyBlend(self, raw_t):
        t = self._ease(max(0.0, min(1.0, raw_t)))

        cross = self.comp.op('cross1')
        if cross:
            cross.par.cross = t

        ta = self.comp.op('transform_a')
        tb = self.comp.op('transform_b')
        sel_cur = self.comp.op('select_current')
        if ta and tb:
            w = float(self.comp.parent().width) if self.comp.parent() else 1920.0
            if sel_cur:
                try: w = float(sel_cur.width) if sel_cur.width else w
                except: pass

            tt = self._getType()
            if tt == 'slideleft':
                ta.par.tx = -w * t;       tb.par.tx =  w * (1.0 - t)
            elif tt == 'slideright':
                ta.par.tx =  w * t;       tb.par.tx = -w * (1.0 - t)
            else:
                ta.par.tx = 0; tb.par.tx = 0

    def _updateEffectSwitch(self):
        se  = self.comp.op('switch_effect')
        if not se:
            return
        # If a custom effect is selected, use input 2 (select_effect)
        effect_name = self._getSelectedEffect()
        if effect_name and effect_name != 'none':
            se.par.index = 2
        else:
            # Built-in: fade=0, slide=1
            idx = {'fade': 0, 'slideleft': 1, 'slideright': 1}.get(self._getType(), 0)
            se.par.index = idx

    def _ease(self, t):
        try: mode = self.comp.par.Easing.eval()
        except: mode = 'linear'
        if mode == 'easein':    return t * t
        if mode == 'easeout':   return 1.0 - (1.0 - t) ** 2
        if mode == 'easeinout': return 2*t*t if t < 0.5 else 1-(-2*t+2)**2/2
        return t

    def _getType(self):
        try: return self.comp.par.Transitiontype.eval()
        except: return 'fade'

    # ------------------------------------------------------------------ #
    #  RESOLUTION HELPER
    # ------------------------------------------------------------------ #

    def _setUseInputRes(self, top):
        """Force a TOP to match the plugin container resolution.

        Uses dynamic expressions (parent().parent().width/height) so the
        resolution is always correct — even on the very first cook when
        the Select TOP inputs have not been wired yet.

        Previous approach used 'outputresolution = 0' (Use Input), but
        that fails on initial build because the Select TOPs have no
        path set yet, causing the entire blend chain to fall back to
        the default 256×256.  This produced the severe pixelation
        visible on the first page load."""
        try:
            # Custom resolution mode (index 9 in most TD builds)
            top.par.outputresolution = 9
        except Exception:
            pass

        # Dynamic expressions — always resolve to the plugin container
        try:
            top.par.resolutionw.expr = "parent().parent().width"
            top.par.resolutionh.expr = "parent().parent().height"
        except Exception:
            # Fallback: static value from parent container
            try:
                if self.comp.parent():
                    top.par.resolutionw = self.comp.parent().width
                    top.par.resolutionh = self.comp.parent().height
                else:
                    top.par.resolutionw = 1920
                    top.par.resolutionh = 1080
            except Exception:
                pass

    # ------------------------------------------------------------------ #
    #  NETWORK BUILDER
    # ------------------------------------------------------------------ #

    def _buildBlendNetwork(self):
        comp = self.comp

        # ── Destroy any legacy In TOPs from old architecture ──
        for name in ('in_current', 'in_next', 'in_usercustom', 'in_custom'):
            old = comp.op(name)
            if old:
                old.destroy()

        # ── Select TOPs: read page panels via path (no physical wires) ──
        sel_cur = comp.op('select_current') or comp.create(selectTOP, 'select_current')
        sel_cur.nodeX = 0; sel_cur.nodeY = 0
        # Path is set dynamically by _wirePanel('current', page_name)

        sel_nxt = comp.op('select_next') or comp.create(selectTOP, 'select_next')
        sel_nxt.nodeX = 0; sel_nxt.nodeY = -150
        # Path is set dynamically by _wirePanel('next', page_name)

        # ── Timer ──
        timer = comp.op('timer1') or comp.create(timerCHOP, 'timer1')
        timer.nodeX = 0; timer.nodeY = 450
        timer.par.outfraction = True; timer.par.outdone = True

        # ── CHOP Execute ──
        chop_exec = comp.op('chop_exec1')
        if not chop_exec:
            chop_exec = comp.create(chopexecuteDAT, 'chop_exec1')
        chop_exec.nodeX = 200; chop_exec.nodeY = 450
        chop_exec.par.chops = timer.path
        chop_exec.par.valuechange = True
        chop_exec.text = (
            "def onValueChange(channel, sampleIndex, val, prev):\n"
            "    ext = parent().ext\n"
            "    if hasattr(ext, 'WebUITransitionExt'):\n"
            "        ext.WebUITransitionExt.OnTimer(channel, sampleIndex, val, prev)\n"
        )

        # ── Cross TOP (fade): select_current × select_next ──
        cross = comp.op('cross1') or comp.create(crossTOP, 'cross1')
        cross.nodeX = 200; cross.nodeY = -50; cross.par.cross = 0.0
        try: cross.inputConnectors[0].connect(sel_cur)
        except: pass
        try: cross.inputConnectors[1].connect(sel_nxt)
        except: pass
        self._setUseInputRes(cross)  # AFTER inputs connected

        # ── Transform A (current) for slide ──
        ta = comp.op('transform_a') or comp.create(transformTOP, 'transform_a')
        ta.nodeX = 200; ta.nodeY = -150; ta.par.tx = 0
        try: ta.par.extend = 'black'
        except: pass
        try: ta.inputConnectors[0].connect(sel_cur)
        except: pass
        self._setUseInputRes(ta)  # AFTER input connected

        # ── Transform B (next) for slide ──
        tb = comp.op('transform_b') or comp.create(transformTOP, 'transform_b')
        tb.nodeX = 200; tb.nodeY = -300; tb.par.tx = 0
        try: tb.par.extend = 'black'
        except: pass
        try: tb.inputConnectors[0].connect(sel_nxt)
        except: pass
        self._setUseInputRes(tb)  # AFTER input connected

        # ── Composite (slide merge) ──
        cs = comp.op('comp_slide') or comp.create(compositeTOP, 'comp_slide')
        cs.nodeX = 400; cs.nodeY = -225
        try: cs.par.operand = 'over'
        except: pass
        try: cs.inputConnectors[0].connect(tb)
        except: pass
        try: cs.inputConnectors[1].connect(ta)
        except: pass
        self._setUseInputRes(cs)  # AFTER inputs connected

        # ── Select TOP: reads active effect from transition_effects container ──
        sel_eff = comp.op('select_effect') or comp.create(selectTOP, 'select_effect')
        sel_eff.nodeX = 400; sel_eff.nodeY = -300
        sel_eff.par.top = ''  # Set dynamically in _startTransition()

        # ── Switch Effect: 0=Fade, 1=Slide, 2=Custom (from transition_effects) ──
        se = comp.op('switch_effect') or comp.create(switchTOP, 'switch_effect')
        se.nodeX = 600; se.nodeY = -150; se.par.index = 0
        try: se.inputConnectors[0].connect(cross)
        except: pass
        try: se.inputConnectors[1].connect(cs)
        except: pass
        try: se.inputConnectors[2].connect(sel_eff)
        except: pass
        self._setUseInputRes(se)  # AFTER inputs connected
        # Prevent sub-pixel interpolation blur on the switch
        try: se.par.filtertype = 'nearest'
        except: pass

        # ── Wire to Out TOP (baseCOMP doesn't auto-create out1) ──
        out1 = comp.op('out1')
        if not out1:
            out1 = comp.create(outTOP, 'out1')
        out1.nodeX = 750; out1.nodeY = -150
        try: out1.inputConnectors[0].connect(se)
        except: pass
        self._setUseInputRes(out1)  # AFTER input connected
        try: comp.par.top = './out1'
        except: pass

        # ── Nav Map Table ──
        nd = comp.op('nav_map')
        if not nd:
            nd = comp.create(tableDAT, 'nav_map')
            nd.text = "page_name\tpanel_name\tpage_index"
        nd.nodeX = 0; nd.nodeY = 300

        # ── Last Button Press Table ──
        lb = comp.op('last_button_press')
        if not lb:
            lb = comp.create(tableDAT, 'last_button_press')
            lb.text = "button_id\taction\ttarget_page\tsource\nnone\tnone\tnone\tnone"
        lb.nodeX = 200; lb.nodeY = 300

        # ── Routing Config Table (persists across builds) ──
        rc = comp.op('routing_config')
        if not rc:
            rc = comp.create(tableDAT, 'routing_config')
            rc.appendRow(['page_name', 'next_page'])
        rc.nodeX = 400; rc.nodeY = 300

        # ── Align Script DATs ──
        ext_dat = comp.op('transition_ext')
        if ext_dat:
            ext_dat.nodeX = 0; ext_dat.nodeY = 150
            
        par_exec = comp.op('par_exec')
        if par_exec:
            par_exec.nodeX = 200; par_exec.nodeY = 150

        print("[Transition] Network: select_current/select_next → select_effect → switch_effect → out1")

    # ------------------------------------------------------------------ #
    #  HELPERS
    # ------------------------------------------------------------------ #

    def _claimBackgroundTop(self):
        """Sets the parent container's Background TOP to './transitions_out'
        which is a Null TOP wired to this transition's output.

        Called from _startTransition() and ForcePage() only — NOT from
        SetNavMap() to avoid a race condition where every transition
        tries to claim on startup and the last one wins."""
        try:
            parent = self.comp.parent()
            target = './transitions_out'
            current = ''
            try:
                current = parent.par.top.eval()
            except:
                pass
            if current != target:
                parent.par.top = target
                print(f"[Transition] Background TOP → {target}")
        except Exception as e:
            print(f"[Transition] Could not claim Background TOP: {e}")

    def _updateStatus(self, msg):
        try:
            if hasattr(self.comp.par, 'Status'):
                self.comp.par.Status = msg
        except: pass
        print(f"[Transition] {msg}")

    # ------------------------------------------------------------------ #
    #  PULSE HANDLER
    # ------------------------------------------------------------------ #

    def onPulse(self, par):
        """Handles pulse parameter events from par_exec."""
        if par.name == 'Resetidle':
            self.ResetIdleTimer()
        elif par.name == 'Refresheffects':
            self._refreshEffectsList()

    def onParValueChange(self, par, prev):
        """Called when a Page Manager dropdown changes — auto-saves routing."""
        if par.name.startswith('Pg') and par.name.endswith('next'):
            self._saveRouting()

    # ------------------------------------------------------------------ #
    #  ROUTING PERSISTENCE
    # ------------------------------------------------------------------ #

    def _saveRouting(self):
        """Saves current Page Manager routing to a persistent Table DAT.
        The routing_config DAT lives inside the transitions COMP and
        survives across Build cycles and TD project saves."""
        # Only save if Page Manager params actually exist
        if not self._page_order:
            return
        has_any = False
        for pn in self._page_order:
            safe = self._sanitizePageName(pn)
            if hasattr(self.comp.par, f'Pg{safe}next'):
                has_any = True
                break
        if not has_any:
            return

        rc = self.comp.op('routing_config')
        if not rc:
            rc = self.comp.create(tableDAT, 'routing_config')
            rc.nodeX = 400; rc.nodeY = 300
        rc.clear()
        rc.appendRow(['page_name', 'next_page'])
        for page_name in self._page_order:
            safe = self._sanitizePageName(page_name)
            par_name = f'Pg{safe}next'
            if hasattr(self.comp.par, par_name):
                target = str(getattr(self.comp.par, par_name).eval())
                rc.appendRow([page_name, target])
        print(f"[Transition] Routing saved: {rc.numRows - 1} pages.")

    def _loadRouting(self):
        """Reads saved routing from the routing_config Table DAT.
        Returns dict: {page_name: next_page_name}"""
        rc = self.comp.op('routing_config')
        if not rc or rc.numRows < 2:
            return {}
        routing = {}
        for row in range(1, rc.numRows):
            try:
                routing[rc[row, 'page_name'].val] = rc[row, 'next_page'].val
            except:
                pass
        return routing

    # ------------------------------------------------------------------ #
    #  ATTRACT LOOP & DEAD-END BUTTON HELPERS
    # ------------------------------------------------------------------ #

    def _stopAttractOnPage(self, page_name):
        """Dismisses attract overlay on a specific page.
        Skipped if the attract loop is intentionally active (idle timeout)."""
        if self._attract_loop_active:
            return  # Don't interfere if attract is intentionally active
        wt = self._getPanelWebTop(page_name)
        if wt:
            try:
                wt.executeJavaScript(
                    'if(window.TDAttractLoop && window.TDAttractLoop._active) '
                    'window.TDAttractLoop.dismiss();'
                )
            except:
                pass

    def _hideDeadEndButtons(self, page_name):
        """Hides or shows navigation buttons based on dead-end (Off) status.
        When a page is set to Off in the Page Manager, its button_* elements
        are hidden since they serve no purpose."""
        safe = self._sanitizePageName(page_name)
        par_name = f'Pg{safe}next'
        is_dead_end = False
        if hasattr(self.comp.par, par_name):
            route = str(getattr(self.comp.par, par_name).eval())
            is_dead_end = (route == 'off')

        wt = self._getPanelWebTop(page_name)
        if not wt:
            return

        if is_dead_end:
            js = """(function(){
                document.querySelectorAll('[data-td-id^="button_"]').forEach(
                    function(el){ el.style.display='none'; }
                );
            })();"""
        else:
            js = """(function(){
                document.querySelectorAll('[data-td-id^="button_"]').forEach(
                    function(el){ el.style.display=''; }
                );
            })();"""
        try:
            wt.executeJavaScript(js)
        except:
            pass

    # ------------------------------------------------------------------ #
    #  PAGE MANAGER TAB
    # ------------------------------------------------------------------ #

    def _buildPageManagerTab(self, page_list):
        """Creates the 'Page Manager' tab with per-page Next Page routing.

        Each page gets a dropdown that defines where the 'next' action goes.
        Defaults are auto-populated from the linear page order:
          page[0] → page[1], page[1] → page[2], ..., page[n] → off

        The 'back' action uses reverse lookup of this graph.
        """
        # Remove old tab
        for page in list(self.comp.customPages):
            if page.name == 'Page Manager':
                page.destroy()

        pm = self.comp.appendCustomPage('Page Manager')

        # Load saved routing to restore user's custom configuration
        saved_routing = self._loadRouting()

        for i, page_name in enumerate(page_list):
            safe = self._sanitizePageName(page_name)

            # Build menu: 'off' + all OTHER page names (exclude self)
            menu_names = ['off']
            menu_labels = ['Off']
            for other in page_list:
                if other != page_name:
                    menu_names.append(other)
                    menu_labels.append(other)

            # Restore saved routing if available, else default to linear order
            seq_default = page_list[i + 1] if i + 1 < len(page_list) else 'off'
            default_val = saved_routing.get(page_name, seq_default)
            # Validate: if saved target no longer exists, fall back to sequential
            if default_val != 'off' and default_val not in page_list:
                default_val = seq_default

            # ── Next Page dropdown (starts a new visual section) ──
            par_next = pm.appendMenu(
                f'Pg{safe}next', label=f'{page_name}'
            )
            if len(par_next) > 0:
                par_next[0].menuNames = menu_names
                par_next[0].menuLabels = menu_labels
                par_next[0].val = default_val
                par_next[0].default = default_val
                par_next[0].startSection = True

        print(f"[Transition] Page Manager: {len(page_list)} pages routed.")

    # ------------------------------------------------------------------ #
    #  NAVIGATION BUTTONS TAB (multi-button pages)
    # ------------------------------------------------------------------ #

    def _scanPageButtons(self, page_list):
        """Scans HTML files for menu navigation buttons (data-td-id='menu_*').

        Only buttons whose data-td-id starts with 'menu_' are treated as
        menu navigation buttons. Regular buttons (button_1, button_2, etc.)
        are single-flow back/forward and handled by the Page Manager tab.

        Button ID naming convention:
          menu_*    → Menu navigation (shows in Navigation Buttons tab)
          button_*  → Single-flow back/forward (uses Page Manager routing)

        Returns:
            dict: {page_name: [(button_id, html_target_page), ...], ...}
            Only pages with 1+ menu buttons are included.
        """
        result = {}
        project_path = project.folder
        master = self.comp.parent().op('web_UI')
        if master and hasattr(master.par, 'Projectpath'):
            project_path = master.par.Projectpath.eval() or project_path

        # Pattern: data-td-id="menu_<id>" ... data-td-action="page:<target>"
        btn_pattern = re.compile(
            r'<button[^>]*'
            r'data-td-id="(menu_[^"]+)"[^>]*'
            r'data-td-action="page:([^"]+)"',
            re.IGNORECASE | re.DOTALL
        )
        # Reverse attribute order
        btn_pattern_rev = re.compile(
            r'<button[^>]*'
            r'data-td-action="page:([^"]+)"[^>]*'
            r'data-td-id="(menu_[^"]+)"',
            re.IGNORECASE | re.DOTALL
        )

        for page_name in page_list:
            html_path = os.path.join(
                project_path, 'pages', page_name, 'index.html'
            )
            if not os.path.exists(html_path):
                continue

            try:
                with open(html_path, 'r', encoding='utf-8') as f:
                    html = f.read()
            except Exception:
                continue

            buttons = []
            for m in btn_pattern.finditer(html):
                btn_id = m.group(1)
                target = m.group(2)
                buttons.append((btn_id, target))

            for m in btn_pattern_rev.finditer(html):
                target = m.group(1)
                btn_id = m.group(2)
                if (btn_id, target) not in buttons:
                    buttons.append((btn_id, target))

            # Include pages with any menu buttons
            if buttons:
                result[page_name] = buttons

        return result

    def _buildNavigationButtonsTab(self, page_list):
        """Creates a 'Navigation Buttons' tab for pages with multiple nav buttons.

        Each button gets a remappable dropdown so the user can change where
        a button navigates without editing HTML. Only appears if there are
        pages with 2+ navigation buttons.

        Layout:
          ══ page_one
          button_1 (→ start_page)     [start_page ▼]
          button_2 (→ end_page)       [end_page ▼]
        """
        # Remove old tab
        for page in list(self.comp.customPages):
            if page.name == 'Navigation Buttons':
                page.destroy()

        # Scan HTML for multi-button pages
        multi_button_pages = self._scanPageButtons(page_list)

        if not multi_button_pages:
            print("[Transition] Navigation Buttons: no multi-button pages found.")
            return  # Don't create the tab at all

        nb_tab = self.comp.appendCustomPage('Navigation Buttons')

        for page_name, buttons in multi_button_pages.items():
            safe_page = self._sanitizePageName(page_name)

            for btn_idx, (btn_id, html_target) in enumerate(buttons):
                safe_btn = btn_id.replace(' ', '').replace('-', '').replace('_', '')

                # Menu: all available pages
                menu_names = list(page_list)
                menu_labels = list(page_list)

                par_name = f'Nav{safe_page}{safe_btn}'
                par_label = f'{btn_id} \u2192 {html_target}'

                par_btn = nb_tab.appendMenu(par_name, label=par_label)
                if len(par_btn) > 0:
                    par_btn[0].menuNames = menu_names
                    par_btn[0].menuLabels = menu_labels
                    # Default to the HTML-defined target
                    if html_target in menu_names:
                        par_btn[0].val = html_target
                        par_btn[0].default = html_target
                    else:
                        par_btn[0].val = menu_names[0] if menu_names else ''
                    # Start a new section for first button of each page
                    if btn_idx == 0:
                        par_btn[0].startSection = True

        count = sum(len(b) for b in multi_button_pages.values())
        pages = list(multi_button_pages.keys())
        print(f"[Transition] Navigation Buttons: {count} buttons on {len(pages)} pages: {pages}")

    def _getRemappedTarget(self, source_page, button_id, html_target):
        """Checks if a button's target has been remapped in the Navigation Buttons tab.
        Returns the remapped target if found, otherwise the original HTML target."""
        safe_page = self._sanitizePageName(source_page)
        safe_btn = button_id.replace(' ', '').replace('-', '').replace('_', '')
        par_name = f'Nav{safe_page}{safe_btn}'

        if hasattr(self.comp.par, par_name):
            try:
                remapped = str(getattr(self.comp.par, par_name).eval())
                if remapped and remapped in self._nav_map:
                    if remapped != html_target:
                        print(f"[Transition] Button remap: {button_id} on {source_page}: "
                              f"{html_target} \u2192 {remapped}")
                    return remapped
            except:
                pass

        return html_target

    def _buildTransitionEffectsTab(self, page_list):
        """Creates the 'Transition Effects' tab with global default + per-page overrides.

        Layout:
          ══ Global Default
          Default Effect       [None (Built-in) ▼]
          Refresh Effect List  [Pulse]
          ══ start_page
          Effect Override      [Use Global Default ▼]
          ══ page_one
          Effect Override      [Use Global Default ▼]
        """
        # Remove old tab
        for page in list(self.comp.customPages):
            if page.name == 'Transition Effects':
                page.destroy()

        te_tab = self.comp.appendCustomPage('Transition Effects')

        # ── Get available effect names ──
        container = self.comp.parent().op('transition_effects')
        effect_names = []
        if container and hasattr(container.ext, 'TransitionEffectContainerExt'):
            effect_names = container.ext.TransitionEffectContainerExt.GetEffectNames()

        # ==============================================================
        #  SECTION: Global Default
        # ==============================================================
        te = te_tab.appendMenu('Transitioneffect', label='Default Effect')[0]
        te.menuNames = ['none'] + effect_names
        te.menuLabels = ['None (Built-in)'] + effect_names
        te.val = 'none'
        te.default = 'none'

        te_tab.appendPulse('Refresheffects', label='Refresh Effect List')

        # Per-page effect override menus
        override_names = ['inherit', 'none'] + effect_names
        override_labels = ['Use Global Default', 'None (Built-in)'] + effect_names

        # ==============================================================
        #  SECTIONS: Per-Page Overrides
        # ==============================================================
        for page_name in page_list:
            safe = self._sanitizePageName(page_name)

            par_effect = te_tab.appendMenu(
                f'Pg{safe}effect', label=f'{page_name}'
            )
            if len(par_effect) > 0:
                par_effect[0].menuNames = override_names
                par_effect[0].menuLabels = override_labels
                par_effect[0].val = 'inherit'
                par_effect[0].default = 'inherit'
                par_effect[0].startSection = True

        # Now that Transitioneffect param exists, refresh the menu
        self._refreshEffectsList()

        print(f"[Transition] Transition Effects: {len(page_list)} pages configured.")

    # ------------------------------------------------------------------ #
    #  TRANSITION EFFECT HELPERS
    # ------------------------------------------------------------------ #

    def _refreshEffectsList(self):
        """Re-scans transition_effects container and updates the global menu
        AND all per-page effect override menus.
        Silently skips if Transitioneffect param doesn't exist yet
        (it's created in _buildTransitionEffectsTab, which runs after Build)."""
        if not hasattr(self.comp.par, 'Transitioneffect'):
            return  # Not ready yet — will be called again after SetNavMap

        container = self.comp.parent().op('transition_effects')
        effect_names = []
        if container and hasattr(container.ext, 'TransitionEffectContainerExt'):
            effect_names = container.ext.TransitionEffectContainerExt.GetEffectNames()

        # Update global menu
        global_names = ['none'] + effect_names
        global_labels = ['None (Built-in)'] + effect_names
        try:
            self.comp.par.Transitioneffect.menuNames = global_names
            self.comp.par.Transitioneffect.menuLabels = global_labels
        except Exception as e:
            print(f"[Transition] Could not refresh global effects: {e}")

        # Update per-page override menus
        override_names = ['inherit', 'none'] + effect_names
        override_labels = ['Use Global Default', 'None (Built-in)'] + effect_names
        for page_name in self._page_order:
            safe = self._sanitizePageName(page_name)
            par_name = f'Pg{safe}effect'
            if hasattr(self.comp.par, par_name):
                try:
                    p = getattr(self.comp.par, par_name)
                    p.menuNames = override_names
                    p.menuLabels = override_labels
                except Exception:
                    pass

        print(f"[Transition] Effects list refreshed: {global_names}")

    def _getSelectedEffect(self):
        """Returns the transition effect name to use.
        Priority: per-page override (Transition Effects tab) → global → 'none'."""
        # Check per-page override on the OUTGOING page
        if self._active_page:
            safe = self._sanitizePageName(self._active_page)
            par_name = f'Pg{safe}effect'
            if hasattr(self.comp.par, par_name):
                try:
                    page_effect = str(getattr(self.comp.par, par_name).eval())
                    if page_effect and page_effect != 'inherit':
                        return page_effect
                except:
                    pass
        # Fall back to global setting
        try:
            return str(self.comp.par.Transitioneffect.eval())
        except:
            return 'none'

    def _deactivateTransitionEffects(self):
        """Deactivates all transition effects and clears the select_effect path.
        Called on a 2-frame delay from _finishTransition() to prevent a
        1-frame black flash (the switch needs the last frame before we clear)."""
        te = self.comp.parent().op('transition_effects')
        if te and hasattr(te.ext, 'TransitionEffectContainerExt'):
            te.ext.TransitionEffectContainerExt.DeactivateAll()
        sel = self.comp.op('select_effect')
        if sel:
            sel.par.top = ''

    # ------------------------------------------------------------------ #
    #  IDLE TIMEOUT SYSTEM
    # ------------------------------------------------------------------ #

    def ResetIdleTimer(self):
        """Called on every touch/key/WS event to reset the idle countdown.
        Also starts a new analytics session if none is active.
        IMPORTANT: Does nothing while the attract loop is active — the only
        way to leave that state is OnAttractDismissed()."""
        if self._attract_loop_active:
            return   # Ignore ALL activity while the attract overlay is showing

        self._last_activity = time.time()

        # Hide idle warning if it was showing
        if self._idle_warned:
            self._idle_warned = False
            self._hideIdleWarning()

        # Start analytics session on first interaction
        if not self._session_active:
            self._session_active = True
            analytics = self._getAnalytics()
            if analytics:
                analytics.StartSession(self._active_page)

    def _startIdleCheckLoop(self):
        """Self-rescheduling idle check — runs every ~1 second."""
        self._idle_check_active = True
        self._idleCheck()

    def _idleCheck(self):
        """Called every ~30 frames (~1 second). Checks idle state."""
        if not self._idle_check_active:
            return

        try:
            # Watchdog: if attract has been active for > 5 minutes without
            # a dismiss event, assume it failed and recover
            if self._attract_loop_active:
                attract_elapsed = time.time() - self._attract_start_time
                if attract_elapsed > 300:  # 5 minutes
                    print("[Transition] WARNING: Attract watchdog — no dismiss after 5min. Recovering.")
                    self._attract_loop_active = False
                    self._last_activity = time.time()
                    self._session_active = True

            # Don't re-trigger while the attract loop overlay is showing
            if not self._attract_loop_active:
                try:
                    timeout = self.comp.par.Idletimeout.eval()
                except:
                    timeout = 0

                if timeout > 0 and self._session_active:
                    elapsed = time.time() - self._last_activity

                    try:
                        warning_duration = self.comp.par.Idlewarning.eval()
                    except:
                        warning_duration = 0  # Disabled if par not available

                    # Clamp: prevent negative threshold if warning > timeout
                    warning_start = max(0, timeout - warning_duration)

                    if elapsed >= timeout:
                        # TIMEOUT — reset to home
                        self._onIdleReset()
                    elif elapsed >= warning_start and not self._idle_warned:
                        # WARNING — show overlay
                        self._idle_warned = True
                        self._showIdleWarning()

        except Exception as e:
            print(f"[Transition] Idle check error: {e}")

        # ALWAYS reschedule — even after errors
        run("args[0]._idleCheck()", self, delayFrames=30,
            delayRef=self.comp)

    def _onIdleReset(self):
        """Idle timeout fired.  Two modes:
        - 'home'    → navigate to home page immediately.
        - 'attract' → navigate home first, THEN show the attract loop
                       overlay on the home page.  The overlay is a
                       fullscreen CSS layer; showing it on a known page
                       guarantees we are on a known, initialized page.
                       The overlay stays until the user clicks/touches."""
        print("[Transition] Idle timeout fired.")

        # End analytics session (records drop-off page)
        analytics = self._getAnalytics()
        if analytics and analytics.is_active:
            analytics.EndSession('idle_timeout')

        self._session_active = False
        self._idle_warned = False
        self._last_activity = time.time()

        # Hide warning overlay
        self._hideIdleWarning()

        try:
            idle_action = self.comp.par.Idleaction.eval()
        except:
            idle_action = 'attract'

        # ── Always navigate to home page first ──
        needs_transition = False
        if self._page_order:
            home = self._page_order[0]
            if self._active_page != home:
                needs_transition = True
                self.GoToPage(home)

        # Reset all interactive states on all panels
        self._resetAllPanels()

        if str(idle_action) in ('attract', '1'):
            if needs_transition:
                # Defer attract trigger until transition completes
                # (_finishTransition will check this flag)
                self._pending_attract = True
                print("[Transition] Attract loop deferred — waiting for transition to home.")
            else:
                # Already on home page — show attract immediately
                self._attract_loop_active = True
                self._attract_start_time = time.time()
                self._pending_attract = False
                print(f"[Transition] Showing attract loop overlay.")
                self._triggerAttractLoopOnAllPanels()

    def _resetAllPanels(self):
        """Sends JS to all web panels to reset forms, scroll, tabs, etc."""
        reset_js = """
            (function() {
                // Reset form inputs to defaults
                document.querySelectorAll('input, textarea, select').forEach(function(el) {
                    if (el.type === 'checkbox' || el.type === 'radio') {
                        el.checked = el.defaultChecked;
                    } else {
                        el.value = el.defaultValue || '';
                    }
                });
                // Scroll to top
                window.scrollTo(0, 0);
                // Close all accordions — also clear inline max-height
                document.querySelectorAll('.td-accordion-item.active').forEach(function(el) {
                    el.classList.remove('active');
                    var content = el.querySelector('.td-accordion-content');
                    if (content) content.style.maxHeight = '0px';
                });
                // Reset tabs to first
                document.querySelectorAll('.td-tab-content').forEach(function(el, i) {
                    el.classList.toggle('active', i === 0);
                });
                document.querySelectorAll('.td-tab-btn').forEach(function(el, i) {
                    el.classList.toggle('active', i === 0);
                });
                // Pause all video players
                document.querySelectorAll('.td-video-player video').forEach(function(v) {
                    v.pause(); v.currentTime = 0;
                });
            })();
        """
        parent_comp = self.comp.parent()
        for page_name in self._page_order:
            wt = self._getPanelWebTop(page_name)
            if wt:
                try:
                    wt.executeJavaScript(reset_js)
                except Exception as e:
                    print(f"[Transition] Reset panel {page_name} error: {e}")

    # ------------------------------------------------------------------ #
    #  IDLE WARNING OVERLAY
    # ------------------------------------------------------------------ #

    def _showIdleWarning(self):
        """Injects a fullscreen warning overlay into the active web page."""
        try:
            warning_text = self.comp.par.Idlewarningtext.eval()
        except:
            warning_text = 'Touch the screen to continue...'

        try:
            warning_dur = self.comp.par.Idlewarning.eval()
        except:
            warning_dur = 0

        # Sanitize warning text to prevent HTML injection
        safe_text = (str(warning_text)
                     .replace('&', '&amp;')
                     .replace('<', '&lt;')
                     .replace('>', '&gt;')
                     .replace('"', '&quot;')
                     .replace("'", '&#39;'))

        # JS to inject the overlay with a countdown
        inject_js = f"""
            (function() {{
                if (document.getElementById('td-idle-overlay')) return;
                var overlay = document.createElement('div');
                overlay.id = 'td-idle-overlay';
                overlay.innerHTML = `
                    <div style="
                        position: fixed; top: 0; left: 0; width: 100%; height: 100%;
                        background: rgba(0, 0, 0, 0.85);
                        display: flex; flex-direction: column;
                        justify-content: center; align-items: center;
                        z-index: 999998; cursor: pointer;
                        animation: tdIdleFadeIn 0.5s ease forwards;
                    ">
                        <style>
                            @keyframes tdIdleFadeIn {{
                                from {{ opacity: 0; }}
                                to {{ opacity: 1; }}
                            }}
                            @keyframes tdIdlePulse {{
                                0%, 100% {{ transform: scale(1); opacity: 0.8; }}
                                50% {{ transform: scale(1.05); opacity: 1; }}
                            }}
                            #td-idle-text {{
                                font-family: var(--td-font-heading, 'Orbitron', sans-serif);
                                font-size: clamp(1.5rem, 3vw, 2.5rem);
                                color: var(--td-text-primary, #FFFFFF);
                                text-transform: uppercase;
                                letter-spacing: 3px;
                                text-align: center;
                                animation: tdIdlePulse 2s ease-in-out infinite;
                                margin-bottom: 2rem;
                            }}
                            #td-idle-countdown {{
                                font-family: var(--td-font-body, 'Inter', sans-serif);
                                font-size: clamp(1rem, 2vw, 1.5rem);
                                color: var(--td-text-secondary, #A0A0A0);
                                text-align: center;
                            }}
                            #td-idle-bar {{
                                width: 200px; height: 4px; margin-top: 1.5rem;
                                background: var(--td-accent-secondary, #333);
                                border-radius: 2px; overflow: hidden;
                            }}
                            #td-idle-bar-fill {{
                                height: 100%;
                                background: var(--td-accent-primary, #00A19B);
                                transition: width 1s linear;
                                width: 100%;
                            }}
                        </style>
                        <div id="td-idle-text">{safe_text}</div>
                        <div id="td-idle-countdown">Resetting in <span id="td-idle-secs">{int(warning_dur)}</span> seconds</div>
                        <div id="td-idle-bar"><div id="td-idle-bar-fill"></div></div>
                    </div>
                `;
                document.body.appendChild(overlay);

                // Countdown timer
                var secsLeft = {int(warning_dur)};
                var totalSecs = secsLeft;
                window._tdIdleInterval = setInterval(function() {{
                    secsLeft--;
                    var el = document.getElementById('td-idle-secs');
                    var bar = document.getElementById('td-idle-bar-fill');
                    if (el) el.textContent = Math.max(0, secsLeft);
                    if (bar) bar.style.width = (secsLeft / totalSecs * 100) + '%';
                    if (secsLeft <= 0) clearInterval(window._tdIdleInterval);
                }}, 1000);

                // Touch anywhere to dismiss (will be caught by TD touch handler → ResetIdleTimer)
                overlay.addEventListener('click', function() {{
                    clearInterval(window._tdIdleInterval);
                    overlay.remove();
                }});
                overlay.addEventListener('touchstart', function() {{
                    clearInterval(window._tdIdleInterval);
                    overlay.remove();
                }});
            }})();
        """

        self._execJSOnAllPanels(inject_js)
        print(f"[Transition] Idle warning shown ({int(warning_dur)}s countdown)")

    def _hideIdleWarning(self):
        """Removes the idle warning overlay from all web pages."""
        hide_js = """
            (function() {
                if (window._tdIdleInterval) clearInterval(window._tdIdleInterval);
                var overlay = document.getElementById('td-idle-overlay');
                if (overlay) overlay.remove();
            })();
        """
        self._execJSOnAllPanels(hide_js)

    def _execJSOnActivePanel(self, js_code):
        """Executes JavaScript on the currently active web render TOP."""
        if not self._active_page:
            return
        wt = self._getPanelWebTop(self._active_page)
        if wt:
            try:
                wt.executeJavaScript(js_code)
            except Exception as e:
                print(f"[Transition] JS exec error: {e}")

    def _execJSOnAllPanels(self, js_code):
        """Executes JavaScript on ALL web render TOPs (for overlays
        that must be visible regardless of which page is showing)."""
        for page_name in self._page_order:
            wt = self._getPanelWebTop(page_name)
            if wt:
                try:
                    wt.executeJavaScript(js_code)
                except Exception as e:
                    print(f"[Transition] JS exec error on {page_name}: {e}")

    def _getPanelWebTop(self, page_name):
        """Returns the Web Render TOP for a given page name, using the
        panel's Webrendertop parameter for consistency."""
        panel = self.comp.parent().op(f'web_{page_name}')
        if not panel:
            return None
        wt_name = 'web_page_path'
        if hasattr(panel.par, 'Webrendertop'):
            wt_name = panel.par.Webrendertop.eval() or 'web_page_path'
        return panel.op(wt_name)

    def _triggerAttractLoop(self, target_page=None):
        """Triggers the attract loop on a specific page."""
        page_to_trigger = target_page if target_page else self._active_page
        wt = self._getPanelWebTop(page_to_trigger) if page_to_trigger else None
        if wt:
            try:
                wt.executeJavaScript('if(window.TDAttractLoop) window.TDAttractLoop.start();')
                print(f"[Transition] Attract loop triggered on {page_to_trigger}.")
            except Exception as e:
                print(f"[Transition] Attract loop trigger error: {e}")

    def _triggerAttractLoopOnAllPanels(self):
        """Sends TDAttractLoop.start() to ALL panel web render TOPs.
        This guarantees the overlay appears regardless of which CEF
        instance TouchDesigner is currently rendering."""
        js = 'if(window.TDAttractLoop) window.TDAttractLoop.start();'
        triggered = False
        for page_name in self._page_order:
            wt = self._getPanelWebTop(page_name)
            if wt:
                try:
                    wt.executeJavaScript(js)
                    triggered = True
                    print(f"[Transition] Attract loop started on {page_name}.")
                except Exception as e:
                    print(f"[Transition] Attract loop trigger error on {page_name}: {e}")
        if not triggered:
            # Safety: if we couldn't start on any panel, don't get stuck
            print("[Transition] WARNING: Attract loop failed on all panels — falling back to home.")
            self._attract_loop_active = False

    def OnAttractDismissed(self):
        """Called when the user clicks/touches the attract loop overlay.
        The frontend sends 'attract:dismissed' via WebSocket, which is
        routed here by the ws_callbacks handler.

        Flow:
          1. Clear the attract-active flag (re-enables ResetIdleTimer).
          2. Navigate to the home page.
          3. Reset all interactive panel states.
          4. Reset the idle timer so a new countdown begins.
          5. Start a fresh analytics session.
        """
        if not self._attract_loop_active:
            return   # Not in attract state — nothing to do

        print("[Transition] Attract loop dismissed by user.")
        self._attract_loop_active = False

        # Navigate to home page
        if self._page_order:
            home = self._page_order[0]
            if self._active_page != home:
                self.GoToPage(home)

        # Reset all panels (scroll, forms, tabs, videos)
        self._resetAllPanels()

        # Re-arm the idle system
        self._last_activity = time.time()
        self._session_active = True
        analytics = self._getAnalytics()
        if analytics:
            analytics.StartSession(self._active_page)

    # ------------------------------------------------------------------ #
    #  ANALYTICS HELPER
    # ------------------------------------------------------------------ #

    def _getAnalytics(self):
        """Returns the analytics extension instance, or None."""
        comp = self.comp.parent().op('analytics')
        if comp and hasattr(comp, 'ext'):
            ext = comp.ext
            if hasattr(ext, 'WebUIAnalyticsExt'):
                return ext.WebUIAnalyticsExt
        return None
