"""
============================================================================
TouchDesigner Web UI Plugin - Transition Effect Container Extension
============================================================================
Drop this extension onto the 'transition_effects' baseCOMP that contains
all transition effects (iris wipe, pixelate, user-created, etc.).

Each child baseCOMP with an 'out1' (Out TOP) is considered a valid effect.
Users clone a template, modify the internal TOP chain, and the system
auto-detects it.

COOK MANAGEMENT:
  Effects only cook during active transitions. The transition system calls
  ActivateEffect(name) when a transition starts and DeactivateAll() when
  the transition finishes. This saves GPU cycles between navigations.

RESOLUTION:
  TOPs inside each effect read resolution dynamically from the parent
  container via parent().parent().width/height expressions.
  Hierarchy: TOP → effect_baseCOMP → transition_effects → web_plugIn
  So parent().parent() from the effect_baseCOMP = web_plugIn (dynamic size).

SELECT TOPS:
  Each effect uses Select TOPs to read the current/next page and the
  timer fraction from the transitions COMP:
    select_current  → ../../transitions/select_current
    select_next     → ../../transitions/select_next
    select_fraction → ../../transitions/timer1
============================================================================
"""

import td


class TransitionEffectContainerExt:

    def __init__(self, ownerComp):
        self.comp = ownerComp
        print("[Transition Effects] Container extension initialized.")

    # ------------------------------------------------------------------ #
    #   COOK MANAGEMENT
    # ------------------------------------------------------------------ #

    def ActivateEffect(self, effect_name):
        """Enable cooking ONLY on the named effect. Disable all others.

        Args:
            effect_name (str): Name of the effect baseCOMP to activate.
        """
        activated = False
        for child in self.comp.findChildren(type=baseCOMP, depth=1):
            if child.op('out1'):
                should_cook = (child.name == effect_name)
                child.allowCooking = should_cook
                if should_cook:
                    activated = True
        if activated:
            print(f"[Transition Effects] Activated: '{effect_name}' (all others paused)")
        else:
            print(f"[Transition Effects] Warning: effect '{effect_name}' not found — nothing activated")

    def DeactivateAll(self):
        """Disable cooking on ALL effect COMPs to save resources."""
        for child in self.comp.findChildren(type=baseCOMP, depth=1):
            if child.op('out1'):
                child.allowCooking = False
        print("[Transition Effects] All effects deactivated.")

    # ------------------------------------------------------------------ #
    #   PUBLIC API
    # ------------------------------------------------------------------ #

    def GetEffectNames(self):
        """Returns a sorted list of valid effect names.

        A valid effect is any child baseCOMP that has an 'out1' (Out TOP).

        Returns:
            list[str]: Sorted effect names, e.g. ['iris_wipe_example', 'pixelate_example']
        """
        effects = []
        for child in self.comp.findChildren(type=baseCOMP, depth=1):
            if child.op('out1'):
                effects.append(child.name)
        return sorted(effects)

    def GetEffectPaths(self):
        """Returns a dict mapping effect name → absolute path to its out1 TOP.

        Returns:
            dict[str, str]: e.g. {'iris_wipe_example': '/project1/.../out1'}
        """
        result = {}
        for child in self.comp.findChildren(type=baseCOMP, depth=1):
            out = child.op('out1')
            if out:
                result[child.name] = out.path
        return result

    def GetEffectPath(self, effect_name):
        """Returns the absolute path to a specific effect's out1 TOP.

        Args:
            effect_name (str): Name of the effect COMP.

        Returns:
            str or None: Absolute path to the effect's out1, or None.
        """
        child = self.comp.op(effect_name)
        if child:
            out = child.op('out1')
            if out:
                return out.path
        return None

    # ------------------------------------------------------------------ #
    #   BUILD — Creates example effects inside this COMP.
    #   Called by bootstrap_ext.py after extension init:
    #     te.ext.TransitionEffectContainerExt.BuildExamples()
    # ------------------------------------------------------------------ #

    def _setRes(self, top):
        """Bind a TOP's resolution to the web_plugIn container dimensions.

        Hierarchy: TOP → effect_baseCOMP → transition_effects → web_plugIn
        From a TOP inside the effect baseCOMP:
          parent()          = effect baseCOMP (e.g. iris_wipe_example)
          parent().parent()  = transition_effects
          parent().parent().parent() = web_plugIn
        """
        try:
            top.par.resolutionw.expr = "parent().parent().parent().width"
            top.par.resolutionh.expr = "parent().parent().parent().height"
        except Exception:
            pass

    def BuildExamples(self):
        """Creates the default example effects if they don't already exist."""
        self._buildIrisWipe()
        self._buildPixelate()

    def _buildIrisWipe(self):
        """Creates the iris_wipe_example transition effect.

        Chain:
          [select_current] ──────────────────→ [iris_matte] → [out1]
          [select_next]    ──────────────────→/
          [circle_mask]    (radius by frac) →/

        Resolution: All TOPs use parent().parent().parent().width/height
        (web_plugIn) for dynamic sizing.
        """
        if self.comp.op('iris_wipe_example'):
            return

        effect = self.comp.create(baseCOMP, 'iris_wipe_example')
        effect.nodeX = 0; effect.nodeY = 0

        # ── Select TOPs: read pages from transitions COMP ──
        sel_cur = effect.create(selectTOP, 'select_current')
        sel_cur.nodeX = 0; sel_cur.nodeY = 0
        sel_cur.par.top = '../../transitions/select_current'

        sel_nxt = effect.create(selectTOP, 'select_next')
        sel_nxt.nodeX = 0; sel_nxt.nodeY = -150
        sel_nxt.par.top = '../../transitions/select_next'

        # ── Select CHOP: read timer fraction ──
        sel_frac = effect.create(selectCHOP, 'select_fraction')
        sel_frac.nodeX = 0; sel_frac.nodeY = -300
        sel_frac.par.chop = '../../transitions/timer1'

        # ── Circle TOP: iris mask ──
        circle = effect.create(circleTOP, 'circle_mask')
        circle.nodeX = 200; circle.nodeY = -300
        circle.par.softness = 0.1
        try:
            _expr = ("(op('select_fraction')[0] * 1.5) "
                     "if op('select_fraction') and op('select_fraction').numChans > 0 else 0")
            circle.par.radius1.expr = _expr
            circle.par.radius2.expr = _expr
        except Exception: pass
        self._setRes(circle)

        # ── Matte TOP ──
        matte = effect.create(matteTOP, 'iris_matte')
        matte.nodeX = 400; matte.nodeY = -150
        self._setRes(matte)
        try: matte.inputConnectors[0].connect(sel_nxt)
        except: pass
        try: matte.inputConnectors[1].connect(sel_cur)
        except: pass
        try: matte.inputConnectors[2].connect(circle)
        except: pass

        # ── Out TOP ──
        out = effect.create(outTOP, 'out1')
        out.nodeX = 600; out.nodeY = -150
        self._setRes(out)
        try: out.inputConnectors[0].connect(matte)
        except: pass

        print("[Transition Effects] Built 'iris_wipe_example'.")

    def _buildPixelate(self):
        """Creates the pixelate_example dissolve transition effect.

        Chain:
          [select_current] → [pixelate_cur] ─→ [crossfade] → [out1]
          [select_next]    → [pixelate_nxt] ─→/

        Resolution: Base resolution from parent().parent().parent() (web_plugIn).
        Pixelation achieved by scaling resolution down by timer fraction.
        """
        if self.comp.op('pixelate_example'):
            return

        effect = self.comp.create(baseCOMP, 'pixelate_example')
        effect.nodeX = 250; effect.nodeY = 0

        # ── Select TOPs ──
        sel_cur = effect.create(selectTOP, 'select_current')
        sel_cur.nodeX = 0; sel_cur.nodeY = 0
        sel_cur.par.top = '../../transitions/select_current'

        sel_nxt = effect.create(selectTOP, 'select_next')
        sel_nxt.nodeX = 0; sel_nxt.nodeY = -150
        sel_nxt.par.top = '../../transitions/select_next'

        # ── Select CHOP ──
        sel_frac = effect.create(selectCHOP, 'select_fraction')
        sel_frac.nodeX = 0; sel_frac.nodeY = -300
        sel_frac.par.chop = '../../transitions/timer1'

        _frac = ("op('select_fraction')[0] if op('select_fraction') "
                 "and op('select_fraction').numChans > 0 else 0")

        # ── Resolution TOP (current page — shrinks by fraction) ──
        # Uses parent().parent().parent() = web_plugIn for dynamic base resolution
        res_cur = effect.create(resolutionTOP, 'pixelate_cur')
        res_cur.nodeX = 200; res_cur.nodeY = 0
        res_cur.par.outputresolution = 9
        try:
            res_cur.par.resolutionw.expr = (
                f"max(10, int(parent().parent().parent().width "
                f"* (1.0 - ({_frac}))))")
            res_cur.par.resolutionh.expr = (
                f"max(10, int(parent().parent().parent().height "
                f"* (1.0 - ({_frac}))))")
        except Exception: pass
        try: res_cur.inputConnectors[0].connect(sel_cur)
        except: pass

        # ── Resolution TOP (next page — grows by fraction) ──
        res_nxt = effect.create(resolutionTOP, 'pixelate_nxt')
        res_nxt.nodeX = 200; res_nxt.nodeY = -150
        res_nxt.par.outputresolution = 9
        try:
            res_nxt.par.resolutionw.expr = (
                f"max(10, int(parent().parent().parent().width "
                f"* ({_frac})))")
            res_nxt.par.resolutionh.expr = (
                f"max(10, int(parent().parent().parent().height "
                f"* ({_frac})))")
        except Exception: pass
        try: res_nxt.inputConnectors[0].connect(sel_nxt)
        except: pass

        # ── Cross TOP ──
        cross = effect.create(crossTOP, 'crossfade')
        cross.nodeX = 400; cross.nodeY = -75
        self._setRes(cross)
        try: cross.par.cross.expr = _frac
        except Exception: pass
        try: cross.inputConnectors[0].connect(res_cur)
        except: pass
        try: cross.inputConnectors[1].connect(res_nxt)
        except: pass

        # ── Out TOP ──
        out = effect.create(outTOP, 'out1')
        out.nodeX = 600; out.nodeY = -75
        self._setRes(out)
        try: out.inputConnectors[0].connect(cross)
        except: pass

        print("[Transition Effects] Built 'pixelate_example'.")
