"""
TouchDesigner Web UI - Transition Extension
===========================================
Simple crossfade/slide transition between N page TOPs.

INPUT SLOTS (created immediately on load — visible as connectors on the COMP):
  TOP 0..4  → page frames (connect your pages here)
  DAT 0..4  → button data from each page's out_buttons DAT
  TOP 5     → custom external transition (optional)

OUTPUT:
  out1 → composited transition result
"""


MAX_SLOTS = 5  # Number of TOP + DAT input slots pre-created


class WebUITransitionExt:

    def __init__(self, ownerComp):
        self.comp          = ownerComp
        self._from_page    = 0
        self._to_page      = 0
        self._transitioning = False
        print("[Transition] Initializing...")

        # Create input slots IMMEDIATELY so connectors are visible on the COMP
        self._createInputSlots()

        # Deferred: custom pars + full network build
        run("args[0]._ensureCustomPars()", self, delayFrames=5,  delayRef=ownerComp)
        run("args[0]._SetupParExec()",     self, delayFrames=8,  delayRef=ownerComp)
        run("args[0].Build()",             self, delayFrames=15, delayRef=ownerComp)

    # ------------------------------------------------------------------ #
    #  SLOT CREATION — runs synchronously on init
    # ------------------------------------------------------------------ #

    def _createInputSlots(self):
        """
        Pre-creates In TOPs and In DATs so the COMP shows input connectors
        immediately, without needing to pulse Build first.
        """
        comp = self.comp
        for i in range(MAX_SLOTS):
            # TOP input slot — TD assigns input index automatically by creation order
            name = f'in{i+1}'
            if not comp.op(name):
                t = comp.create(inTOP, name)
                t.nodeX = -800
                t.nodeY = -i * 100  # Y: 0 to -400

            # DAT input slot — same: TD assigns order automatically
            name = f'in_dat{i+1}'
            if not comp.op(name):
                d = comp.create(inDAT, name)
                d.nodeX = -650
                d.nodeY = -500 - (i * 100)  # Y: -500 to -900

        # Custom effect slot (after all page slots)
        if not comp.op('in_custom'):
            c = comp.create(inTOP, 'in_custom')
            c.nodeX = -800
            c.nodeY = -1000  # Y: -1000 (lowest, so it appears at the bottom of the COMP)
            c.comment = "Optional: plug your own custom transition TOP here"

        print(f"[Transition] Created {MAX_SLOTS} TOP + {MAX_SLOTS} DAT input slots.")

    # ------------------------------------------------------------------ #
    #  CUSTOM PARAMETERS
    # ------------------------------------------------------------------ #

    def _ensureCustomPars(self):
        if any(p.name == 'Setup' for p in self.comp.customPages):
            return

        setup = self.comp.appendCustomPage('Setup')

        tt = setup.appendMenu('Transitiontype', label='Transition Type')[0]
        tt.menuNames  = ['fade', 'slideleft', 'slideright', 'custom']
        tt.menuLabels = ['Fade', 'Slide Left', 'Slide Right', 'Custom (external)']
        tt.val = 'fade'

        dur = setup.appendFloat('Duration', label='Duration')[0]
        dur.val = 0.4; dur.min = 0.05; dur.max = 5.0; dur.default = 0.4

        ea = setup.appendMenu('Easing', label='Easing')[0]
        ea.menuNames  = ['linear', 'easein', 'easeout', 'easeinout']
        ea.menuLabels = ['Linear', 'Ease-In', 'Ease-Out', 'Ease-In-Out']
        ea.val = 'linear'

        setup.appendStr('Pageorder', label='Page Order')[0].val = ''
        setup.appendPulse('Build', label='Rebuild Network')

        cur = setup.appendInt('Currentpage', label='Current Page')[0]
        cur.readOnly = True; cur.val = 0

        st = setup.appendStr('Status', label='Status')[0]
        st.readOnly = True; st.val = 'Initializing...'

        self.comp.appendCustomPage('Pages')

        dbg = self.comp.appendCustomPage('Debug')
        dbg.appendInt('Forcepage', label='Force To Page')[0].val = 0
        dbg.appendPulse('Forceswitch', label='Force Switch (instant)')

    def _SetupParExec(self):
        par_exec = self.comp.op('par_exec')
        if not par_exec:
            try:
                par_exec = self.comp.create(parameterexecuteDAT, 'par_exec')
                par_exec.nodeX = 400; par_exec.nodeY = 200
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

        try: par_exec.par.op   = self.comp.path
        except: pass
        try: par_exec.par.pars = 'Build Forceswitch'
        except: pass
        try: par_exec.par.pulse = True
        except AttributeError: pass

    def onPulse(self, par):
        if par.name == 'Build':       self.Build()
        elif par.name == 'Forceswitch': self.ForcePage()

    # ------------------------------------------------------------------ #
    #  PUBLIC API
    # ------------------------------------------------------------------ #

    def Build(self):
        self._updateStatus("Building...")
        try:
            self._buildNetwork()
            self._rebuildPagePars()
            self._updateStatus(f"Ready. Page {self._from_page}")
            print("[Transition] Build complete.")
        except Exception as e:
            self._updateStatus(f"Build error: {e}")
            import traceback; traceback.print_exc()

    def GoToPage(self, logical_index):
        if self._transitioning:
            return
        phys = self._logicalToPhysical(logical_index)
        if phys < 0 or phys == self._from_page:
            return
        self._startTransition(phys)

    def ForcePage(self):
        try:
            page = int(self.comp.par.Forcepage.eval())
            phys = self._logicalToPhysical(page)
            if phys < 0: phys = page
            self._snapToPage(phys)
        except Exception as e:
            print(f"[Transition] ForcePage error: {e}")

    def OnButtonData(self, dat):
        """Legacy: called from the internal button_execute DAT watching merged DAT inputs."""
        try:
            if dat.numRows < 2 or dat.getCell(0, 'action') is None:
                return
            action  = dat[1, 'action'].val
            idx_str = dat[1, 'page_index'].val if dat.getCell(1, 'page_index') else '-1'
            if action == 'page' and idx_str.isdigit():
                self.GoToPage(int(idx_str))
        except Exception as e:
            print(f"[Transition] OnButtonData error: {e}")

    def OnButtonEvent(self, payload, source_page_id=''):
        """
        Called directly from ws_callbacks when a button: message arrives
        via WebSocket. This is the primary button handler.

        payload format: "button:<button_id>:<action>[:<target_page>]"
        """
        parts = payload.split(':')
        button_id   = parts[1] if len(parts) > 1 else 'unknown'
        action      = parts[2] if len(parts) > 2 else 'pulse'
        target_page = parts[3] if len(parts) > 3 and action == 'page' else ''

        # Resolve page_index for backward compatibility with legacy OnButtonData
        page_index = -1
        if action == 'page' and target_page:
            panels = sorted([
                c for c in self.comp.parent().findChildren(type=containerCOMP, depth=1)
                if c.name.startswith('web_') and c.name != 'web_UI'
            ], key=lambda c: c.name)
            page_names = [c.name.replace('web_', '') for c in panels]
            if target_page in page_names:
                page_index = page_names.index(target_page)

        # Write to the transition COMP's own button event table
        # Columns match the legacy format so button_execute DAT still works
        b_dat = self.comp.op('last_button_press')
        if b_dat:
            b_dat.clear()
            b_dat.appendRow(['button_id', 'action', 'target_page', 'page_index'])
            b_dat.appendRow([button_id, action, target_page, page_index])

        print(f'[Transition] Button: id={button_id} action={action} '
              f'target={target_page} from={source_page_id}')

        # Trigger page navigation if it's a page-switch button
        if action == 'page' and page_index >= 0:
            self.GoToPage(page_index)
        elif action == 'page' and target_page:
            print(f'[Transition] Warning: target page "{target_page}" not found.')

    def OnTimer(self, channel, sampleIndex, val, prev):
        if channel.name == 'fraction':
            self._applyBlend(val)
        elif channel.name == 'done' and val == 1 and prev == 0:
            self._finishTransition()

    # ------------------------------------------------------------------ #
    #  STATE MACHINE
    # ------------------------------------------------------------------ #

    def _startTransition(self, to_page):
        self._transitioning = True
        self._to_page = to_page
        self._updateStatus(f"{self._from_page} → {to_page}")

        sw_b = self.comp.op('switch_b')
        if sw_b: sw_b.par.index = to_page

        self._updateEffectSwitch()

        timer = self.comp.op('timer1')
        if timer:
            dur = self.comp.par.Duration.eval() if hasattr(self.comp.par, 'Duration') else 0.4
            timer.par.length = dur
            timer.par.initialize.pulse()
            timer.par.start.pulse()

        try: self.comp.par.Currentpage = to_page
        except: pass

    def _finishTransition(self):
        self._applyBlend(1.0)
        sw_a = self.comp.op('switch_a')
        if sw_a: sw_a.par.index = self._to_page
        self._from_page    = self._to_page
        self._transitioning = False
        self._updateStatus(f"Idle. Page {self._from_page}")
        run("args[0]._applyBlend(0.0)", self, delayFrames=2, delayRef=self.comp)

    def _snapToPage(self, phys):
        for name in ('switch_a', 'switch_b'):
            sw = self.comp.op(name)
            if sw: sw.par.index = phys
        self._from_page    = phys
        self._to_page      = phys
        self._transitioning = False
        self._applyBlend(0.0)
        try: self.comp.par.Currentpage = phys
        except: pass
        self._updateStatus(f"Snapped to page {phys}.")

    # ------------------------------------------------------------------ #
    #  BLEND
    # ------------------------------------------------------------------ #

    def _applyBlend(self, raw_t):
        t = self._ease(max(0.0, min(1.0, raw_t)))

        cross = self.comp.op('cross1')
        if cross: cross.par.crossfade = t

        ta = self.comp.op('transform_a')
        tb = self.comp.op('transform_b')
        if ta and tb:
            in1 = self.comp.op('in1')
            w   = float(in1.width) if (in1 and in1.width) else 1920.0
            tt  = self._getType()
            if tt == 'slideleft':
                ta.par.tx = -w * t;       tb.par.tx =  w * (1.0 - t)
            elif tt == 'slideright':
                ta.par.tx =  w * t;       tb.par.tx = -w * (1.0 - t)
            else:
                ta.par.tx = 0.0;          tb.par.tx = 0.0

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
    #  PAGE ORDER / VISIBILITY
    # ------------------------------------------------------------------ #

    def _countConnected(self):
        """Count connected TOP input slots (excluding in_custom)."""
        count = 0
        for i in range(MAX_SLOTS):
            slot = self.comp.op(f'in{i+1}')
            if slot and slot.inputs:
                count += 1
        return max(count, 1)

    def _logicalToPhysical(self, idx):
        order   = self._getOrder()
        enabled = {i: self._isEnabled(i) for i in range(self._countConnected())}
        active  = [p for p in order if enabled.get(p, True)]
        if idx < 0 or idx >= len(active): return -1
        return active[idx]

    def _getOrder(self):
        n = self._countConnected()
        try:
            s = self.comp.par.Pageorder.eval().strip()
            if s:
                parsed  = [int(x) for x in s.split() if x.isdigit()]
                missing = [i for i in range(n) if i not in parsed]
                return parsed + missing
        except: pass
        return list(range(n))

    def _isEnabled(self, i):
        try: return bool(self.comp.par[f'Page{i}enabled'].eval())
        except: return True

    def _rebuildPagePars(self):
        n = self._countConnected()
        for page in list(self.comp.customPages):
            if page.name == 'Pages': page.destroy()
        pp = self.comp.appendCustomPage('Pages')
        for i in range(n):
            lbl = pp.appendStr(f'Page{i}label', label=f'Page {i} Label')[0]
            # Try to get the label from the connected panel's name
            slot = self.comp.op(f'in{i+1}')
            connected_name = ''
            if slot and slot.inputs:
                try: connected_name = slot.inputs[0].name
                except: pass
            lbl.val = connected_name or f'Page {i}'
            pp.appendToggle(f'Page{i}enabled', label=f'Page {i} Enabled')[0].val = True

    # ------------------------------------------------------------------ #
    #  NETWORK BUILDER
    # ------------------------------------------------------------------ #

    def _buildNetwork(self):
        comp = self.comp
        n    = self._countConnected()

        # ── Button In DATs ────────────────────────────────────────────
        # (In DATs already exist from _createInputSlots — just use them)

        # ── Merge DAT: combines all connected button DAT inputs ───────
        merge = comp.op('button_merge')
        if not merge:
            merge = comp.create(mergeDAT, 'button_merge')
            merge.nodeX = -450; merge.nodeY = -900
        # Always rewire so it picks up newly connected DATs
        merge.inputConnectors[0].disconnect()
        connected_dats = []
        for i in range(MAX_SLOTS):
            d = comp.op(f'in_dat{i+1}')
            if d and d.inputs:
                connected_dats.append(d)
        for j, d in enumerate(connected_dats):
            try: merge.inputConnectors[j].connect(d)
            except: pass

        # ── Last Button Press table (internal) ───────────────────────
        lbp = comp.op('last_button_press')
        if not lbp:
            lbp = comp.create(tableDAT, 'last_button_press')
            lbp.nodeX = -200; lbp.nodeY = -900
            lbp.text = "button_id\taction\ttarget_page\tpage_index\nnone\tnone\tnone\t-1"

        # ── Button Execute DAT ────────────────────────────────────────
        btn_exec = comp.op('button_execute')
        if not btn_exec:
            btn_exec = comp.create(datexecuteDAT, 'button_execute')
            btn_exec.nodeX = -300; btn_exec.nodeY = -1050
            btn_exec.par.dats        = merge.path
            btn_exec.par.tablechange = True
            btn_exec.text = (
                "def onTableChange(dat):\n"
                "    lbp = parent().op('last_button_press')\n"
                "    if lbp and dat.numRows > 1:\n"
                "        lbp.clear()\n"
                "        lbp.appendRow(['button_id','action','target_page','page_index'])\n"
                "        lbp.appendRow([dat[1,0].val,dat[1,1].val,dat[1,2].val,dat[1,3].val])\n"
                "    ext = parent().ext\n"
                "    if hasattr(ext, 'WebUITransitionExt'):\n"
                "        ext.WebUITransitionExt.OnButtonData(dat)\n"
            )

        # ── Switch A: Frame A — CURRENT page ─────────────────────────
        sw_a = comp.op('switch_a')
        if not sw_a:
            sw_a = comp.create(switchTOP, 'switch_a')
            sw_a.nodeX = -350; sw_a.nodeY = 0
            sw_a.par.index = 0
        # Rewire to all connected In TOPs
        for i in range(n):
            try: sw_a.inputConnectors[i].connect(comp.op(f'in{i+1}'))
            except: pass

        # ── Switch B: Frame B — NEXT page ────────────────────────────
        sw_b = comp.op('switch_b')
        if not sw_b:
            sw_b = comp.create(switchTOP, 'switch_b')
            sw_b.nodeX = -350; sw_b.nodeY = -200
            sw_b.par.index = 0
        for i in range(n):
            try: sw_b.inputConnectors[i].connect(comp.op(f'in{i+1}'))
            except: pass

        # ── Timer CHOP ────────────────────────────────────────────────
        timer = comp.op('timer1')
        if not timer:
            timer = comp.create(timerCHOP, 'timer1')
            timer.nodeX = -350; timer.nodeY = -450
            timer.par.outfraction = True
            timer.par.outdone     = True

        # ── CHOP Execute ──────────────────────────────────────────────
        chop_exec = comp.op('chop_exec1')
        if not chop_exec:
            chop_exec = comp.create(chopexecuteDAT, 'chop_exec1')
            chop_exec.nodeX = -100; chop_exec.nodeY = -450
            chop_exec.par.chops       = timer.path
            chop_exec.par.valuechange = True
            chop_exec.text = (
                "def onValueChange(channel, sampleIndex, val, prev):\n"
                "    ext = parent().ext\n"
                "    if hasattr(ext, 'WebUITransitionExt'):\n"
                "        ext.WebUITransitionExt.OnTimer(channel, sampleIndex, val, prev)\n"
            )

        # ── Cross TOP: Fade blend ─────────────────────────────────────
        cross = comp.op('cross1')
        if not cross:
            cross = comp.create(crossTOP, 'cross1')
            cross.nodeX = 100; cross.nodeY = 0
            cross.inputConnectors[0].connect(sw_a)
            cross.inputConnectors[1].connect(sw_b)
            cross.par.crossfade = 0.0

        # ── Transform TOPs: Slide ─────────────────────────────────────
        ta = comp.op('transform_a')
        if not ta:
            ta = comp.create(transformTOP, 'transform_a')
            ta.nodeX = 100; ta.nodeY = -200
            ta.inputConnectors[0].connect(sw_a)
            ta.par.tx = 0.0; ta.par.extend = 'black'

        tb = comp.op('transform_b')
        if not tb:
            tb = comp.create(transformTOP, 'transform_b')
            tb.nodeX = 100; tb.nodeY = -360
            tb.inputConnectors[0].connect(sw_b)
            tb.par.tx = 0.0; tb.par.extend = 'black'

        # ── Composite TOP: Slide merge ────────────────────────────────
        comp_slide = comp.op('comp_slide')
        if not comp_slide:
            comp_slide = comp.create(compositeTOP, 'comp_slide')
            comp_slide.nodeX = 350; comp_slide.nodeY = -280
            comp_slide.inputConnectors[0].connect(tb)
            comp_slide.inputConnectors[1].connect(ta)
            try: comp_slide.par.operand = 'over'
            except: pass

        # ── Switch Effect: 0=Fade, 1=Slide, 2=Custom ─────────────────
        sw_eff = comp.op('switch_effect')
        if not sw_eff:
            sw_eff = comp.create(switchTOP, 'switch_effect')
            sw_eff.nodeX = 600; sw_eff.nodeY = 0
            sw_eff.inputConnectors[0].connect(cross)
            sw_eff.inputConnectors[1].connect(comp_slide)
            sw_eff.inputConnectors[2].connect(comp.op('in_custom'))
            sw_eff.par.index = 0

        # ── Out TOP ───────────────────────────────────────────────────
        out1 = comp.op('out1')
        if not out1:
            out1 = comp.create(outTOP, 'out1')
            out1.nodeX = 800; out1.nodeY = 0
            out1.inputConnectors[0].connect(sw_eff)

        try: comp.par.top = './out1'
        except: pass

        print(f"[Transition] Network built — {n} pages connected. Frame A=switch_a, B=switch_b.")

    # ------------------------------------------------------------------ #
    #  HELPERS
    # ------------------------------------------------------------------ #

    def _updateStatus(self, msg):
        try:
            if hasattr(self.comp.par, 'Status'):
                self.comp.par.Status = msg
        except: pass
        print(f"[Transition] {msg}")
