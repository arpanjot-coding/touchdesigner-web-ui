"""
============================================================================
TouchDesigner Web UI Plugin - Transition Extension (transition_ext.py)
============================================================================
Drop onto a Container COMP named 'transition' to create a self-contained
animated page-transition engine.

HOW TO USE:
  1. Create a Container COMP (name it 'transition')
  2. Go inside, create a Text DAT named 'transition_ext', paste this code
  3. On the COMP → Extensions → Ext 1 Object:
         me.op('transition_ext').module.WebUITransitionExt(me)
  4. Re-Init Extensions
  5. Wire page TOPs into the COMP's TOP input connectors (in1, in2, ...)
  6. Wire the button press Table DAT into the COMP's DAT input connector
  7. Pulse the 'Build' parameter to build the internal network

CUSTOM / USER-DESIGNED TRANSITIONS:
  You can design your own transition entirely inside TouchDesigner:
  1. Go inside this COMP after building
  2. The build creates three helper operators for you:
       - from_null  (Null TOP)   — the frozen "from" page
       - to_null    (Null TOP)   — the live "to" page
       - blend_null (Constant CHOP, channel 'blend') — 0→1 blend value
  3. Build any network using these as sources (wipers, shaders, filters)
  4. Name your final output TOP: 'custom_out'
  5. Set Transition Type → 'Custom (build inside)' on the COMP parameters
  The extension auto-discovers 'custom_out' and routes through it.

BUGS FIXED vs v1:
  - Timer CHOP done channel was 'done_pulse' → corrected to 'done'
  - Slide tx values were 0→1 fractions (pixels required) → now reads input width
  - switch_effect index for custom was missing → added as index 2
  - blend_null/from_null/to_null were missing → now created in Build()
  - _applyBlend set switch_effect index every frame → moved to transition start
  - bootstrap run() DAT wiring used wrong context → fixed with full paths
============================================================================

SIGNAL FLOW (inside the COMP):
  [Page TOP 0] ──┐
  [Page TOP N] ──┼──→ [switch_from] → [freeze_from] → [from_null] ──┐
                 │                                                     ├──→ [cross_fade]  (Fade)
                 └──→ [switch_to]   → [to_null]   ───────────────────┤
                                                                       ├──→ [comp_slide] (Slide)
                                                                       └──→ [custom_out] (Custom, user-built)
                                          [switch_effect idx 0/1/2] ──→ [out1]
  [Button DAT] ──→ [button_data_in] → [dat_exec1] → GoToPage()
  [timer1 CHOP: fraction + done] → [chop_exec1] → _applyBlend() / _finishTransition()
"""


class WebUITransitionExt:

    def __init__(self, ownerComp):
        self.comp = ownerComp
        self._is_transitioning = False
        self._from_page = 0
        self._to_page   = 0
        print("[Transition] Extension initialized.")

        run("args[0]._SetupParExec()",   self, delayFrames=5,  delayRef=ownerComp)
        run("args[0]._ensureCustomPars()", self, delayFrames=8, delayRef=ownerComp)

    # ================================================================ #
    #  PARAMETER / PULSE WIRING
    # ================================================================ #

    def _SetupParExec(self):
        par_exec = self.comp.op('par_exec')
        if not par_exec:
            try:
                par_exec = self.comp.create(parameterexecuteDAT, 'par_exec')
                par_exec.nodeX = 300; par_exec.nodeY = -200
            except Exception as e:
                print(f"[Transition] Could not create par_exec: {e}")
                return

        code = (
            "def onPulse(par):\n"
            "    ext = par.owner.ext\n"
            "    if hasattr(ext, 'WebUITransitionExt'):\n"
            "        ext.WebUITransitionExt.onPulse(par)\n"
            "    return\n"
        )
        if 'WebUITransitionExt' not in (par_exec.text or ''):
            par_exec.text = code
        try:
            par_exec.par.op   = self.comp.path
            par_exec.par.pars = 'Build Forceswitch'
        except Exception as e:
            print(f"[Transition] par_exec op/pars error: {e}")
        try:
            # 'pulse' toggle enables onPulse callbacks — not available in all TD versions
            par_exec.par.pulse = True
        except AttributeError:
            pass  # Safe to ignore — onPulse still fires for pulse parameters
        except Exception as e:
            print(f"[Transition] par_exec pulse toggle error: {e}")

    def _ensureCustomPars(self):
        existing = [p.name for p in self.comp.customPages]
        if 'Setup' in existing:
            return

        # ── Setup page ─────────────────────────────────────────────
        setup = self.comp.appendCustomPage('Setup')

        tt = setup.appendMenu('Transitiontype', label='Transition Type')[0]
        tt.menuNames  = ['fade', 'slideleft', 'slideright', 'custom']
        tt.menuLabels = ['Fade', 'Slide Left', 'Slide Right', 'Custom (build inside)']
        tt.val        = 'fade'

        dur = setup.appendFloat('Duration', label='Duration')[0]
        dur.val = 0.4; dur.min = 0.05; dur.max = 5.0; dur.default = 0.4

        ea = setup.appendMenu('Easing', label='Easing')[0]
        ea.menuNames  = ['linear', 'easein', 'easeout', 'easeinout']
        ea.menuLabels = ['Linear', 'Ease-In', 'Ease-Out', 'Ease-In-Out']
        ea.val        = 'linear'

        po = setup.appendStr('Pageorder', label='Page Order (space-separated indices)')[0]
        po.val = ''

        setup.appendPulse('Build', label='Build Internal Network')

        cur = setup.appendInt('Currentpage', label='Current Page')[0]
        cur.readOnly = True; cur.val = 0

        st = setup.appendStr('Status', label='Status')[0]
        st.readOnly = True; st.val = 'Not built. Pulse Build.'

        # ── Pages page ─────────────────────────────────────────────
        self.comp.appendCustomPage('Pages')  # populated by _rebuildPageParameters()

        # ── Debug page ─────────────────────────────────────────────
        dbg = self.comp.appendCustomPage('Debug')
        dbg.appendInt('Forcepage', label='Force To Page')[0].val = 0
        dbg.appendPulse('Forceswitch', label='Force Switch (instant)')

    def onPulse(self, par):
        if par.name == 'Build':
            self.Build()
        elif par.name == 'Forceswitch':
            self.ForcePage()

    # ================================================================ #
    #  PUBLIC API
    # ================================================================ #

    def Build(self):
        """Builds (or rebuilds) the entire internal network."""
        self._updateStatus("Building...")
        try:
            self._buildInternalNetwork()
            self._rebuildPageParameters()
            self._connectCustomOut()       # wire custom_out if it already exists
            self._updateStatus(f"Idle. Page {self._from_page}")
            print("[Transition] Build complete.")
        except Exception as e:
            self._updateStatus(f"Build error: {e}")
            print(f"[Transition] Build error: {e}")
            import traceback; traceback.print_exc()

    def GoToPage(self, logical_index):
        """
        Trigger an animated transition to the given logical page index.
        Logical index is resolved through Pageorder and per-page Enabled state.
        """
        if self._is_transitioning:
            print(f"[Transition] Busy — ignoring GoToPage({logical_index})")
            return
        physical = self._logicalToPhysical(logical_index)
        if physical < 0:
            print(f"[Transition] Page {logical_index} is disabled or out of range.")
            return
        if physical == self._from_page:
            print(f"[Transition] Already on page {logical_index}.")
            return
        self._startTransition(physical)

    def ForcePage(self):
        """Instantly snap to page set in Forcepage par (no animation)."""
        try:
            page     = int(self.comp.par.Forcepage.eval())
            physical = self._logicalToPhysical(page)
            if physical < 0:
                physical = page  # fallback: use as physical index
            self._snapToPage(physical)
        except Exception as e:
            print(f"[Transition] ForcePage error: {e}")

    def OnButtonData(self, dat):
        """
        Called by dat_exec1 when button_data_in changes.
        Expects columns: button_id, action, target_page, page_index
        """
        try:
            if dat.numRows < 2:
                return
            if dat.getCell(0, 'action') is None:
                return
            action  = dat[1, 'action'].val
            idx_str = dat[1, 'page_index'].val if dat.getCell(1, 'page_index') else '-1'
            if action == 'page' and idx_str.isdigit():
                self.GoToPage(int(idx_str))
        except Exception as e:
            print(f"[Transition] OnButtonData error: {e}")

    def OnTimerCook(self, channel, sampleIndex, val, prev):
        """
        CHOP Execute callback — fired whenever the timer's channels change.
        BUG FIX: Timer done channel is 'done', NOT 'done_pulse'.
        """
        if channel.name == 'fraction':
            self._applyBlend(val)
        elif channel.name == 'done' and val == 1 and prev == 0:
            self._finishTransition()

    # ================================================================ #
    #  STATE MACHINE
    # ================================================================ #

    def _startTransition(self, physical_to_idx):
        self._is_transitioning = True
        self._to_page = physical_to_idx
        self._updateStatus(f"Transitioning {self._from_page} → {self._to_page}")

        # Set switch_effect index NOW so it's correct throughout the transition
        # (not per-frame inside _applyBlend which was wasteful)
        self._updateEffectSwitch()

        # Wire custom_out if user just built one
        self._connectCustomOut()

        # 1. Point switch_to at the new target
        sw_to = self.comp.op('switch_to')
        if sw_to:
            sw_to.par.index = physical_to_idx

        # 2. Freeze the current "from" frame before anything changes
        frz = self.comp.op('freeze_from')
        if frz:
            frz.par.freeze = True

        # 3. Start the timer (initialize resets it first)
        timer = self.comp.op('timer1')
        if timer:
            dur = self.comp.par.Duration.eval() if hasattr(self.comp.par, 'Duration') else 0.4
            timer.par.length = dur
            timer.par.initialize.pulse()
            timer.par.start.pulse()

        try:
            self.comp.par.Currentpage = self._to_page
        except Exception:
            pass

    def _finishTransition(self):
        # Drive to exactly 1.0 to ensure last frame is clean
        self._applyBlend(1.0)

        # Snap switch_from to the new page
        sw_from = self.comp.op('switch_from')
        if sw_from:
            sw_from.par.index = self._to_page

        # Unfreeze — freeze_from now passes through switch_from (new page)
        frz = self.comp.op('freeze_from')
        if frz:
            frz.par.freeze = False

        self._from_page = self._to_page
        self._is_transitioning = False
        self._updateStatus(f"Idle. Page {self._from_page}")

        # Reset blend to 0 after 2 frames — from_null now shows the new page at blend=0
        run("args[0]._resetBlend()", self, delayFrames=2, delayRef=self.comp)

    def _resetBlend(self):
        self._applyBlend(0.0)

    def _snapToPage(self, physical_idx):
        """Instant page change with no animation."""
        for op_name in ('switch_from', 'switch_to'):
            sw = self.comp.op(op_name)
            if sw:
                sw.par.index = physical_idx
        frz = self.comp.op('freeze_from')
        if frz:
            frz.par.freeze = False
        self._from_page = physical_idx
        self._to_page   = physical_idx
        self._applyBlend(0.0)
        try:
            self.comp.par.Currentpage = physical_idx
        except Exception:
            pass
        self._updateStatus(f"Snapped to page {physical_idx}.")

    # ================================================================ #
    #  BLEND / EASING
    # ================================================================ #

    def _applyBlend(self, raw_t):
        """Applies easing and drives all transition effect operators."""
        t = self._ease(max(0.0, min(1.0, raw_t)))

        # ── Fade ────────────────────────────────────────────────────
        cross = self.comp.op('cross_fade')
        if cross:
            cross.par.crossfade = t

        # ── Slide — BUG FIX: tx must be in PIXELS, not 0-1 ─────────
        #    Read input resolution so slides scale correctly regardless of res
        ta = self.comp.op('transform_from_slide')
        tb = self.comp.op('transform_to_slide')
        if ta and tb:
            in1  = self.comp.op('in1')
            w    = float(in1.width) if in1 else 1920.0
            ttype = self._getTransitionType()
            if ttype == 'slideleft':
                ta.par.tx = -w * t          # from exits left
                tb.par.tx =  w * (1.0 - t)  # to enters from right
            elif ttype == 'slideright':
                ta.par.tx =  w * t           # from exits right
                tb.par.tx = -w * (1.0 - t)  # to enters from left

        # ── Custom — update the blend_null Constant CHOP ────────────
        #    User's custom network reads this to drive its effect
        bn = self.comp.op('blend_null')
        if bn:
            bn.par.value0 = t

    def _updateEffectSwitch(self):
        """Sets switch_effect to the correct index for current transition type."""
        se    = self.comp.op('switch_effect')
        ttype = self._getTransitionType()
        idx   = {'fade': 0, 'slideleft': 1, 'slideright': 1, 'custom': 2}.get(ttype, 0)
        if se:
            se.par.index = idx

    def _ease(self, t):
        try:
            mode = self.comp.par.Easing.eval() if hasattr(self.comp.par, 'Easing') else 'linear'
        except Exception:
            mode = 'linear'

        if   mode == 'easein':    return t * t
        elif mode == 'easeout':   return 1.0 - (1.0 - t) ** 2
        elif mode == 'easeinout': return 2*t*t if t < 0.5 else 1 - (-2*t + 2)**2 / 2
        return t

    def _getTransitionType(self):
        try:
            return self.comp.par.Transitiontype.eval()
        except Exception:
            return 'fade'

    # ================================================================ #
    #  CUSTOM USER TRANSITION SUPPORT
    # ================================================================ #

    def _connectCustomOut(self):
        """
        Checks if the user has created a 'custom_out' TOP inside this COMP.
        If found, wires it into switch_effect input 2 (the Custom slot).
        Safe to call multiple times — skips if already wired.
        """
        custom_out = self.comp.op('custom_out')
        sw_effect  = self.comp.op('switch_effect')
        if not custom_out or not sw_effect:
            return

        conn = sw_effect.inputConnectors[2]
        if not conn.connections:
            conn.connect(custom_out)
            print("[Transition] Connected 'custom_out' → switch_effect[2].")

    # ================================================================ #
    #  PAGE ORDER & VISIBILITY
    # ================================================================ #

    def _logicalToPhysical(self, logical_index):
        """
        Maps logical page index → physical input index.
        Respects Pageorder and per-page Enabled toggles.
        Returns -1 if invalid or disabled.
        """
        order   = self._getPageOrder()
        enabled = self._getPageEnabled()
        active  = [p for p in order if enabled.get(p, True)]

        if logical_index < 0 or logical_index >= len(active):
            return -1
        return active[logical_index]

    def _getPageOrder(self):
        """Returns list of physical input indices in desired order."""
        n = self._countInputs()
        try:
            s = self.comp.par.Pageorder.eval().strip()
            if s:
                parsed  = [int(x) for x in s.split() if x.isdigit()]
                missing = [i for i in range(n) if i not in parsed]
                return parsed + missing
        except Exception:
            pass
        return list(range(n))

    def _getPageEnabled(self):
        """Returns dict {physical_idx: bool} for enabled state per page."""
        result = {}
        n = self._countInputs()
        for i in range(n):
            par_name = f'Page{i}enabled'
            try:
                result[i] = bool(self.comp.par[par_name].eval())
            except Exception:
                result[i] = True
        return result

    def _countInputs(self):
        """Counts connected TOP inputs on the COMP."""
        count = sum(1 for c in self.comp.inputConnectors if c.connections)
        return max(count, 1)

    def _rebuildPageParameters(self):
        """Creates per-page label + enabled parameters on the 'Pages' custom page."""
        n = self._countInputs()

        # Remove old Pages page and recreate fresh
        for page in list(self.comp.customPages):
            if page.name == 'Pages':
                page.destroy()

        pages_page = self.comp.appendCustomPage('Pages')
        for i in range(n):
            lbl    = pages_page.appendStr(f'Page{i}label',   label=f'Page {i} Label')[0]
            lbl.val = f'Page {i}'
            en     = pages_page.appendToggle(f'Page{i}enabled', label=f'Page {i} Enabled')[0]
            en.val = True

        print(f"[Transition] Created parameters for {n} pages.")

    # ================================================================ #
    #  INTERNAL NETWORK BUILDER
    # ================================================================ #

    def _buildInternalNetwork(self):
        """
        Creates all internal TOPs, CHOPs, and DATs.
        Safe to call multiple times — skips already-existing operators.
        """
        comp = self.comp
        n    = self._countInputs()

        # ── In TOPs ─────────────────────────────────────────────────
        for i in range(n):
            name = f'in{i+1}'
            if not comp.op(name):
                in_top = comp.create(inTOP, name)
                in_top.par.inputindex = i
                in_top.nodeX = -700; in_top.nodeY = -i * 180
                print(f"[Transition] Created {name}")

        # ── In DAT (button press table — DAT input connector 0) ─────
        btn_in = comp.op('button_data_in')
        if not btn_in:
            btn_in = comp.create(inDAT, 'button_data_in')
            btn_in.par.inputindex = 0
            btn_in.nodeX = -700; btn_in.nodeY = -700

        # ── Switch TOPs ─────────────────────────────────────────────
        sw_from = comp.op('switch_from')
        if not sw_from:
            sw_from = comp.create(switchTOP, 'switch_from')
            sw_from.nodeX = -400; sw_from.nodeY = 0
            sw_from.par.index = 0
            for i in range(n):
                sw_from.inputConnectors[i].connect(comp.op(f'in{i+1}'))

        sw_to = comp.op('switch_to')
        if not sw_to:
            sw_to = comp.create(switchTOP, 'switch_to')
            sw_to.nodeX = -400; sw_to.nodeY = -220
            sw_to.par.index = 0
            for i in range(n):
                sw_to.inputConnectors[i].connect(comp.op(f'in{i+1}'))

        # ── Freeze TOP ──────────────────────────────────────────────
        frz = comp.op('freeze_from')
        if not frz:
            frz = comp.create(freezeTOP, 'freeze_from')
            frz.nodeX = -150; frz.nodeY = 0
            frz.inputConnectors[0].connect(sw_from)
            frz.par.freeze = False

        # ── Null TOPs: expose from/to for user's custom transition ──
        #   These are the source operators the user should wire from
        #   when building a custom transition inside this COMP.
        from_null = comp.op('from_null')
        if not from_null:
            from_null = comp.create(nullTOP, 'from_null')
            from_null.nodeX = -150; from_null.nodeY = -550
            from_null.inputConnectors[0].connect(frz)
            from_null.comment = "FROM frame — wire into your custom transition"

        to_null = comp.op('to_null')
        if not to_null:
            to_null = comp.create(nullTOP, 'to_null')
            to_null.nodeX = -150; to_null.nodeY = -730
            to_null.inputConnectors[0].connect(sw_to)
            to_null.comment = "TO frame — wire into your custom transition"

        # ── blend_null: Constant CHOP — the 0→1 blend value ─────────
        #   User's custom transition should read op('blend_null')['blend']
        blend_null = comp.op('blend_null')
        if not blend_null:
            blend_null = comp.create(constantCHOP, 'blend_null')
            blend_null.nodeX = -150; blend_null.nodeY = -900
            blend_null.par.name0  = 'blend'
            blend_null.par.value0 = 0.0
            blend_null.comment    = "Blend 0→1 — read this in your custom transition"

        # ── Timer CHOP ──────────────────────────────────────────────
        timer = comp.op('timer1')
        if not timer:
            timer = comp.create(timerCHOP, 'timer1')
            timer.nodeX = -400; timer.nodeY = -600
            timer.par.length      = 0.4
            timer.par.outready    = True
            timer.par.outdone     = True     # outputs 'done' channel (BUG FIX: was 'done_pulse')
            timer.par.outfraction = True     # outputs 'fraction' channel 0→1

        # ── CHOP Execute — drives blend every frame ──────────────────
        chop_exec = comp.op('chop_exec1')
        if not chop_exec:
            chop_exec = comp.create(chopexecuteDAT, 'chop_exec1')
            chop_exec.nodeX = -150; chop_exec.nodeY = -600
            chop_exec.par.chops       = timer.path
            chop_exec.par.valuechange = True
            code = (
                "def onValueChange(channel, sampleIndex, val, prev):\n"
                "    ext = parent().ext\n"
                "    if hasattr(ext, 'WebUITransitionExt'):\n"
                "        ext.WebUITransitionExt.OnTimerCook(channel, sampleIndex, val, prev)\n"
                "    return\n"
            )
            chop_exec.text = code

        # ── Cross TOP (Fade effect) ───────────────────────────────────
        cross = comp.op('cross_fade')
        if not cross:
            cross = comp.create(crossTOP, 'cross_fade')
            cross.nodeX = 100; cross.nodeY = 0
            cross.inputConnectors[0].connect(frz)     # input 0 = from (frozen)
            cross.inputConnectors[1].connect(sw_to)   # input 1 = to (live)
            cross.par.crossfade = 0.0

        # ── Transform TOPs (Slide effects) ───────────────────────────
        #   BUG FIX: tx is in PIXELS, set at runtime via _applyBlend()
        ta = comp.op('transform_from_slide')
        if not ta:
            ta = comp.create(transformTOP, 'transform_from_slide')
            ta.nodeX = 100; ta.nodeY = -200
            ta.inputConnectors[0].connect(frz)
            ta.par.tx = 0.0
            ta.par.extend = 'black'  # fill empty space with black when sliding out

        tb = comp.op('transform_to_slide')
        if not tb:
            tb = comp.create(transformTOP, 'transform_to_slide')
            tb.nodeX = 100; tb.nodeY = -380
            tb.inputConnectors[0].connect(sw_to)
            tb.par.tx = 0.0
            tb.par.extend = 'black'

        # ── Composite TOP (merges the two slide frames) ──────────────
        comp_slide = comp.op('comp_slide')
        if not comp_slide:
            comp_slide = comp.create(compositeTOP, 'comp_slide')
            comp_slide.nodeX = 350; comp_slide.nodeY = -280
            comp_slide.inputConnectors[0].connect(tb)  # to (incoming) on top
            comp_slide.inputConnectors[1].connect(ta)  # from (outgoing) underneath
            try:
                comp_slide.par.operand = 'over'
            except Exception:
                pass

        # ── Switch Effect: selects Fade / Slide / Custom ─────────────
        sw_effect = comp.op('switch_effect')
        if not sw_effect:
            sw_effect = comp.create(switchTOP, 'switch_effect')
            sw_effect.nodeX = 600; sw_effect.nodeY = 0
            sw_effect.inputConnectors[0].connect(cross)      # 0 = Fade
            sw_effect.inputConnectors[1].connect(comp_slide) # 1 = Slide (both directions)
            # input 2 = Custom (connected later by _connectCustomOut if custom_out exists)
            sw_effect.par.index = 0

        # ── DAT Execute — watches button_data_in for changes ─────────
        dat_exec = comp.op('dat_exec1')
        if not dat_exec:
            dat_exec = comp.create(datexecuteDAT, 'dat_exec1')
            dat_exec.nodeX = -400; dat_exec.nodeY = -800
            dat_exec.par.dats        = btn_in.path
            dat_exec.par.tablechange = True
            code = (
                "def onTableChange(dat):\n"
                "    ext = parent().ext\n"
                "    if hasattr(ext, 'WebUITransitionExt'):\n"
                "        ext.WebUITransitionExt.OnButtonData(dat)\n"
                "    return\n"
            )
            dat_exec.text = code

        # ── Out TOP — the COMP's external output ──────────────────────
        out1 = comp.op('out1')
        if not out1:
            out1 = comp.create(outTOP, 'out1')
            out1.nodeX = 800; out1.nodeY = 0
            out1.inputConnectors[0].connect(sw_effect)
            out1.viewer = True

        # Set COMP thumbnail to its own output
        try:
            comp.par.top = './out1'
        except Exception:
            pass

        print(f"[Transition] Internal network built ({n} page inputs).")
        print("[Transition] Custom transition sources: from_null, to_null, blend_null")
        print("[Transition] Name your custom output TOP 'custom_out' to activate it.")

    # ================================================================ #
    #  HELPERS
    # ================================================================ #

    def _updateStatus(self, msg):
        try:
            if hasattr(self.comp.par, 'Status'):
                self.comp.par.Status = msg
        except Exception:
            pass
        print(f"[Transition] {msg}")
