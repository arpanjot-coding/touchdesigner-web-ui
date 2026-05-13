"""
TouchDesigner Web UI - Transition Extension (Ping-Pong)
=======================================================
3-input transition engine:

  Input 0 (TOP) = in_current     → page being shown NOW
  Input 1 (TOP) = in_next        → page transitioning TO
  Input 2 (TOP) = in_usercustom  → optional external custom transition

When GoToPage("page_one") is called:
  1. Rewire Input 1 ← web_page_one (panel COMP output)
  2. Blend from in_current → in_next
  3. When done: rewire Input 0 ← web_page_one, reset blend

NAVIGATION ACTIONS (from HTML data-td-action):
  page:<name>  → go to specific page
  next         → next page in order
  back / prev  → previous page
  home / start → first page
  reset        → reload current
  pulse        → non-nav (forwarded to panel)

TOUCH INPUT:
  Mouse/keyboard does NOT flow through this COMP.
  The touch_exec at project1 level calls GetActiveWebTop()
  which returns the Web Render TOP inside the active panel.
  Input goes DIRECTLY to the CEF browser instance.
"""

import time


class WebUITransitionExt:

    def __init__(self, ownerComp):
        self.comp = ownerComp

        self._active_page   = ''
        self._target_page   = ''
        self._transitioning = False
        self._nav_map       = {}
        self._page_order    = []

        # Idle timeout state
        self._last_activity    = time.time()
        self._idle_warned      = False
        self._idle_check_active = False
        self._session_active   = False

        self.NAV_ACTIONS = ('page', 'next', 'back', 'prev', 'previous',
                           'home', 'start', 'reset')

        print("[Transition] Initializing (3-input ping-pong)...")
        self._createInputOutputSlots()

        run("args[0]._ensureCustomPars()", self, delayFrames=5,  delayRef=ownerComp)
        run("args[0]._SetupParExec()",     self, delayFrames=8,  delayRef=ownerComp)
        run("args[0].Build()",             self, delayFrames=15, delayRef=ownerComp)
        # Start idle check loop after everything is built
        run("args[0]._startIdleCheckLoop()", self, delayFrames=20, delayRef=ownerComp)

    # ------------------------------------------------------------------ #
    #  INPUT / OUTPUT SLOTS — created on init
    # ------------------------------------------------------------------ #

    def _createInputOutputSlots(self):
        """Creates exactly 3 In TOPs (current, next, custom) and 1 Out TOP."""
        comp = self.comp

        # DESTROY old In TOPs first — TD orders inputConnectors[]
        # ALPHABETICALLY by In TOP name.  We must ensure:
        #   in_current < in_next < in_usercustom  (c < n < u)
        for name in ('in_current', 'in_next', 'in_custom', 'in_usercustom'):
            old = comp.op(name)
            if old:
                old.destroy()

        # Recreate — alphabetical order determines connector index:
        #   inputConnectors[0] = in_current     (top)    ← current page
        #   inputConnectors[1] = in_next        (middle) ← next page
        #   inputConnectors[2] = in_usercustom  (bottom) ← empty (user custom)
        for name, y in [('in_current', 0), ('in_next', -150), ('in_usercustom', -300)]:
            t = comp.create(inTOP, name)
            t.nodeX = 0; t.nodeY = y

        # Out TOP
        if not comp.op('out1'):
            o = comp.create(outTOP, 'out1')
            o.nodeX = 750; o.nodeY = -150

    # ------------------------------------------------------------------ #
    #  CUSTOM PARAMETERS
    # ------------------------------------------------------------------ #

    def _ensureCustomPars(self):
        if any(p.name == 'Settings' for p in self.comp.customPages):
            return

        # Also clean up legacy tab names from previous versions
        for page in list(self.comp.customPages):
            if page.name in ('Setup', 'Debug', 'Operations'):
                page.destroy()

        s = self.comp.appendCustomPage('Settings')

        # ── Section: Transition ──
        tt = s.appendMenu('Transitiontype', label='Transition Type')[0]
        tt.menuNames  = ['fade', 'slideleft', 'slideright', 'custom']
        tt.menuLabels = ['Fade', 'Slide Left', 'Slide Right', 'Custom']
        tt.val = 'fade'

        dur = s.appendFloat('Duration', label='Duration (sec)')[0]
        dur.val = 0.4; dur.min = 0.05; dur.max = 5.0; dur.default = 0.4

        ea = s.appendMenu('Easing', label='Easing')[0]
        ea.menuNames  = ['linear', 'easein', 'easeout', 'easeinout']
        ea.menuLabels = ['Linear', 'Ease-In', 'Ease-Out', 'Ease-In-Out']
        ea.val = 'linear'

        # ── Section: Idle Timeout ──
        idle = s.appendFloat('Idletimeout', label='Idle Timeout (sec)')[0]
        idle.val = 60; idle.min = 0; idle.max = 600; idle.default = 60
        idle.startSection = True

        warn = s.appendFloat('Idlewarning', label='Warning Duration (sec)')[0]
        warn.val = 10; warn.min = 0; warn.max = 60; warn.default = 10

        wt = s.appendStr('Idlewarningtext', label='Warning Message')[0]
        wt.val = 'Touch the screen to continue...'

        ri = s.appendPulse('Resetidle', label='Reset Idle Timer')

        # ── Section: Actions ──
        build = s.appendPulse('Build', label='Build')[0]
        build.startSection = True

        fp = s.appendStr('Forcepage', label='Force To Page')[0]
        fp.val = ''

        s.appendPulse('Forceswitch', label='Force Switch')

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
        )
        if 'WebUITransitionExt' not in (par_exec.text or ''):
            par_exec.text = code
        try: par_exec.par.op = self.comp.path
        except: pass
        try: par_exec.par.pars = 'Build Forceswitch Resetidle'
        except: pass
        try: par_exec.par.pulse = True
        except AttributeError: pass

    # ------------------------------------------------------------------ #
    #  PUBLIC API
    # ------------------------------------------------------------------ #

    def Build(self):
        """Builds the internal blend network."""
        self._updateStatus("Building...")
        try:
            self._buildBlendNetwork()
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
            self._applyBlend(0.0)
            self._updateActivePage()
            self._updateStatus(f"Ready. Page: {first}")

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
        if not self._page_order or not self._active_page:
            return
        try:
            idx = self._page_order.index(self._active_page)
            if idx + 1 < len(self._page_order):
                self.GoToPage(self._page_order[idx + 1])
        except ValueError:
            pass

    def PrevPage(self):
        if not self._page_order or not self._active_page:
            return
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

    def ForcePage(self):
        try:
            page = self.comp.par.Forcepage.eval().strip()
            if page and page in self._nav_map:
                self._wirePanel(0, page)
                self._wirePanel(1, page)
                self._active_page = page
                self._claimBackgroundTop()
                self._applyBlend(0.0)
                self._updateActivePage()
                self._updateStatus(f"Forced to: {page}")
        except Exception as e:
            print(f"[Transition] ForcePage error: {e}")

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
                self.GoToPage(target_page)
            elif action == 'next':
                self.NextPage()
            elif action in ('back', 'prev', 'previous'):
                self.PrevPage()
            elif action in ('home', 'start'):
                if self._page_order:
                    self.GoToPage(self._page_order[0])
            elif action == 'reset':
                self._wirePanel(0, self._active_page)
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
    #  DYNAMIC WIRING — connects panel COMPs to our 3 inputs
    # ------------------------------------------------------------------ #

    def _wirePanel(self, input_index, page_name):
        """Wires a panel COMP's output to one of our input connectors.
        input_index: 0 = in_current, 1 = in_next, 2 = in_usercustom"""
        panel = self.comp.parent().op(f'web_{page_name}')
        if not panel:
            print(f"[Transition] Wire: panel 'web_{page_name}' not found.")
            return

        try:
            conn = self.comp.inputConnectors[input_index]
            conn.disconnect()
            conn.connect(panel.outputConnectors[0])
            print(f"[Transition] Wire: Input {input_index} ← {panel.name}")
        except Exception as e:
            print(f"[Transition] Wire error (input {input_index}, {page_name}): {e}")

    # ------------------------------------------------------------------ #
    #  STATE MACHINE
    # ------------------------------------------------------------------ #

    def _startTransition(self, target_page):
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

        # Rewire Input 1 ← incoming panel
        self._wirePanel(1, target_page)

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

        # Rewire Input 0 ← new page (now current)
        self._wirePanel(0, self._target_page)
        self._applyBlend(0.0)

        self._active_page   = self._target_page
        self._target_page   = ''
        self._transitioning = False

        # Deactivate old panel
        if old_page and old_page != self._active_page:
            run("args[0]._setPanelActive(args[1], False)",
                self, old_page, delayFrames=3, delayRef=self.comp)

        self._updateActivePage()
        self._updateStatus(f"Idle. Page: {self._active_page}")

    # ------------------------------------------------------------------ #
    #  PANEL ACTIVE TOGGLING
    # ------------------------------------------------------------------ #

    def _setPanelActive(self, page_name, active):
        panel = self.comp.parent().op(f'web_{page_name}')
        if panel and hasattr(panel.par, 'Active'):
            try: panel.par.Active = active
            except: pass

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
        in_cur = self.comp.op('in_current')
        if ta and tb:
            w = 1920.0
            if in_cur:
                try: w = float(in_cur.width) if in_cur.width else 1920.0
                except: w = 1920.0

            tt = self._getType()
            if tt == 'slideleft':
                ta.par.tx = -w * t;       tb.par.tx =  w * (1.0 - t)
            elif tt == 'slideright':
                ta.par.tx =  w * t;       tb.par.tx = -w * (1.0 - t)
            else:
                ta.par.tx = 0; tb.par.tx = 0

    def _updateEffectSwitch(self):
        se  = self.comp.op('switch_effect')
        idx = {'fade': 0, 'slideleft': 1, 'slideright': 1, 'custom': 2}.get(self._getType(), 0)
        if se: se.par.index = idx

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
        """Force a TOP to use input resolution (not default 256×256).
        Tries multiple approaches for TD version compatibility.
        IMPORTANT: Call this AFTER connecting inputs to the TOP,
        otherwise there's no input to inherit from."""
        # Try index 0 first — "Use Input" in most TD versions
        try:
            top.par.outputresolution = 0
            return
        except:
            pass
        # Try string menu name (works in some TD builds)
        try:
            top.par.outputresolution = 'useinput'
            return
        except:
            pass
        # Fallback: set explicit resolution matching web render output
        try:
            # Try to read from our input In TOPs
            in_cur = self.comp.op('in_current')
            if in_cur and in_cur.width > 0 and in_cur.height > 0:
                top.par.resolutionw = in_cur.width
                top.par.resolutionh = in_cur.height
            else:
                top.par.resolutionw = 1920
                top.par.resolutionh = 1080
        except:
            pass

    # ------------------------------------------------------------------ #
    #  NETWORK BUILDER
    # ------------------------------------------------------------------ #

    def _buildBlendNetwork(self):
        comp = self.comp

        # ── Ensure In TOPs exist (baseCOMP doesn't auto-create these) ──
        in_cur = comp.op('in_current')
        if not in_cur:
            in_cur = comp.create(inTOP, 'in_current')
        in_cur.nodeX = 0; in_cur.nodeY = 0

        in_nxt = comp.op('in_next')
        if not in_nxt:
            in_nxt = comp.create(inTOP, 'in_next')
        in_nxt.nodeX = 0; in_nxt.nodeY = -150

        in_cus = comp.op('in_usercustom')
        if not in_cus:
            in_cus = comp.create(inTOP, 'in_usercustom')
        in_cus.nodeX = 0; in_cus.nodeY = -300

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

        # ── Cross TOP (fade): in_current × in_next ──
        cross = comp.op('cross1') or comp.create(crossTOP, 'cross1')
        cross.nodeX = 200; cross.nodeY = -50; cross.par.cross = 0.0
        try: cross.inputConnectors[0].connect(in_cur)
        except: pass
        try: cross.inputConnectors[1].connect(in_nxt)
        except: pass
        self._setUseInputRes(cross)  # AFTER inputs connected

        # ── Transform A (current) for slide ──
        ta = comp.op('transform_a') or comp.create(transformTOP, 'transform_a')
        ta.nodeX = 200; ta.nodeY = -150; ta.par.tx = 0
        try: ta.par.extend = 'black'
        except: pass
        try: ta.inputConnectors[0].connect(in_cur)
        except: pass
        self._setUseInputRes(ta)  # AFTER input connected

        # ── Transform B (next) for slide ──
        tb = comp.op('transform_b') or comp.create(transformTOP, 'transform_b')
        tb.nodeX = 200; tb.nodeY = -300; tb.par.tx = 0
        try: tb.par.extend = 'black'
        except: pass
        try: tb.inputConnectors[0].connect(in_nxt)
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

        # ── Switch Effect: 0=Fade, 1=Slide, 2=Custom ──
        se = comp.op('switch_effect') or comp.create(switchTOP, 'switch_effect')
        se.nodeX = 600; se.nodeY = -150; se.par.index = 0
        try: se.inputConnectors[0].connect(cross)
        except: pass
        try: se.inputConnectors[1].connect(cs)
        except: pass
        try: se.inputConnectors[2].connect(in_cus)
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

        # ── Align Script DATs ──
        ext_dat = comp.op('transition_ext')
        if ext_dat:
            ext_dat.nodeX = 0; ext_dat.nodeY = 150
            
        par_exec = comp.op('par_exec')
        if par_exec:
            par_exec.nodeX = 200; par_exec.nodeY = 150

        print("[Transition] Network: in_current/in_next/in_usercustom → switch_effect → out1")

    # ------------------------------------------------------------------ #
    #  HELPERS
    # ------------------------------------------------------------------ #

    def _claimBackgroundTop(self):
        """Sets the parent container's Background TOP to './transition_0_out'
        which is a Null TOP wired to this transition's output.

        Called from _startTransition() and ForcePage() only — NOT from
        SetNavMap() to avoid a race condition where every transition
        tries to claim on startup and the last one wins."""
        try:
            parent = self.comp.parent()
            target = './transition_0_out'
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
        if par.name == 'Build':
            self.Build()
        elif par.name == 'Forceswitch':
            self.ForcePage()
        elif par.name == 'Resetidle':
            self.ResetIdleTimer()

    # ------------------------------------------------------------------ #
    #  IDLE TIMEOUT SYSTEM
    # ------------------------------------------------------------------ #

    def ResetIdleTimer(self):
        """Called on every touch/key/WS event to reset the idle countdown.
        Also starts a new analytics session if none is active."""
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
            timeout = self.comp.par.Idletimeout.eval()
        except:
            timeout = 0

        if timeout > 0 and self._session_active:
            elapsed = time.time() - self._last_activity

            try:
                warning_duration = self.comp.par.Idlewarning.eval()
            except:
                warning_duration = 10

            warning_start = timeout - warning_duration

            if elapsed >= timeout:
                # TIMEOUT — reset to home
                self._onIdleReset()
            elif elapsed >= warning_start and not self._idle_warned:
                # WARNING — show overlay
                self._idle_warned = True
                self._showIdleWarning()

        # Reschedule (runs every ~1 second)
        run("args[0]._idleCheck()", self, delayFrames=30,
            delayRef=self.comp)

    def _onIdleReset(self):
        """Navigate to start page, end analytics session, and trigger attract loop."""
        print("[Transition] Idle timeout — resetting to home page.")

        # End analytics session (records drop-off page)
        analytics = self._getAnalytics()
        if analytics and analytics.is_active:
            analytics.EndSession('idle_timeout')

        self._session_active = False
        self._idle_warned = False
        self._last_activity = time.time()

        # Hide warning overlay
        self._hideIdleWarning()

        # Navigate to first page
        if self._page_order:
            home = self._page_order[0]
            if self._active_page != home:
                self.GoToPage(home)

        # Reset all interactive states on all panels
        self._resetAllPanels()

        # Trigger attract loop on the home page (after a short delay
        # to let the page transition finish)
        run("args[0]._triggerAttractLoop()", self, delayFrames=20,
            delayRef=self.comp)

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
            warning_dur = 10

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
                        <div id="td-idle-text">{warning_text}</div>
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

        self._execJSOnActivePanel(inject_js)
        print(f"[Transition] Idle warning shown ({int(warning_dur)}s countdown)")

    def _hideIdleWarning(self):
        """Removes the idle warning overlay from the active web page."""
        hide_js = """
            (function() {
                if (window._tdIdleInterval) clearInterval(window._tdIdleInterval);
                var overlay = document.getElementById('td-idle-overlay');
                if (overlay) overlay.remove();
            })();
        """
        self._execJSOnActivePanel(hide_js)

    def _execJSOnActivePanel(self, js_code):
        """Executes JavaScript on the currently active web render TOP."""
        if not self._active_page:
            return
        wt = self._getPanelWebTop(self._active_page)
        if wt:
            try:
                wt.executeJavaScript(js_code)
            except Exception as e:
                print(f"[Transition] JS exec error: {e}"
                      )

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

    def _triggerAttractLoop(self):
        """Triggers the attract loop on the active home page."""
        wt = self._getPanelWebTop(self._active_page) if self._active_page else None
        if wt:
            try:
                wt.executeJavaScript('if(window.TDAttractLoop) window.TDAttractLoop.start();')
                print("[Transition] Attract loop triggered on home page.")
            except Exception as e:
                print(f"[Transition] Attract loop trigger error: {e}")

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
