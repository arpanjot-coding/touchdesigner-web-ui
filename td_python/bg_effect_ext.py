"""
============================================================================
TouchDesigner Web UI Plugin - Background Effect Container Extension
============================================================================
Drop this extension onto the 'bg_effects' baseCOMP that contains all
user-created background effects.

Each child baseCOMP with an 'out1' (Out TOP) is considered a valid effect.
Users clone an example template, modify the internal TOP chain, and the
system auto-detects it.

COOK MANAGEMENT:
  Effects only cook when they are the active selection. The streaming system
  calls ActivateEffect(name) to enable cooking on exactly one effect and
  disable all others. DeactivateAll() is called when streaming stops.

RESOLUTION:
  TOPs inside each effect read resolution directly from the plugin container
  (web_plugIn) via parent().parent().parent().width/height expressions.
  No custom resolution parameters are needed on this COMP.
============================================================================
"""

import td


class BgEffectContainerExt:

    def __init__(self, ownerComp):
        self.comp = ownerComp
        print("[BG Effects] Container extension initialized.")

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
            print(f"[BG Effects] Activated: '{effect_name}' (all others paused)")
        else:
            print(f"[BG Effects] Warning: effect '{effect_name}' not found — nothing activated")

    def DeactivateAll(self):
        """Disable cooking on ALL effect COMPs to save resources."""
        for child in self.comp.findChildren(type=baseCOMP, depth=1):
            if child.op('out1'):
                child.allowCooking = False
        print("[BG Effects] All effects deactivated.")

    # ------------------------------------------------------------------ #
    #   PUBLIC API
    # ------------------------------------------------------------------ #

    def GetEffectNames(self):
        """Returns a sorted list of valid effect names.

        A valid effect is any child baseCOMP that has an 'out1' (Out TOP).

        Returns:
            list[str]: Sorted effect names, e.g. ['animated_circle', 'example_gradient']
        """
        effects = []
        for child in self.comp.findChildren(type=baseCOMP, depth=1):
            if child.op('out1'):
                effects.append(child.name)
        return sorted(effects)

    def GetEffectPaths(self):
        """Returns a dict mapping effect name → absolute path to its out1 TOP.

        Returns:
            dict[str, str]: e.g. {'example_gradient': '/project1/.../out1'}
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
    #     bg_effects.ext.BgEffectContainerExt.BuildExamples()
    # ------------------------------------------------------------------ #

    def _setRes(self, top):
        """Bind a TOP's resolution to the web_plugIn container dimensions."""
        try:
            top.par.resolutionw.expr = "parent().parent().parent().width"
            top.par.resolutionh.expr = "parent().parent().parent().height"
        except Exception:
            pass

    def BuildExamples(self):
        """Creates the default example effects if they don't already exist."""
        self._buildExampleGradient()
        self._buildAnimatedCircle()

    def _buildExampleGradient(self):
        """Creates the example_gradient effect.

        Chain: [ramp1] → [level1] → [out1]
        Gradient: vibrant red → deep purple.
        """
        if self.comp.op('example_gradient'):
            return

        example = self.comp.create(baseCOMP, 'example_gradient')
        example.nodeX = 0; example.nodeY = 0

        # ── Ramp TOP ──
        ramp = example.create(rampTOP, 'ramp1')
        ramp.nodeX = 0; ramp.nodeY = 0
        self._setRes(ramp)
        try: ramp.par.type = 'diagonal'
        except Exception: pass
        try:
            ramp.par.color1r = 0.9;  ramp.par.color1g = 0.22; ramp.par.color1b = 0.27
            ramp.par.color2r = 0.42; ramp.par.color2g = 0.02; ramp.par.color2b = 0.45
        except Exception: pass

        # ── Level TOP ──
        level = example.create(levelTOP, 'level1')
        level.nodeX = 200; level.nodeY = 0
        self._setRes(level)
        try: level.inputConnectors[0].connect(ramp)
        except Exception: pass

        # ── Out TOP ──
        out = example.create(outTOP, 'out1')
        out.nodeX = 400; out.nodeY = 0
        self._setRes(out)
        try: out.inputConnectors[0].connect(level)
        except Exception: pass

        print("[BG Effects] Built 'example_gradient'.")

    def _buildAnimatedCircle(self):
        """Creates the animated_circle effect.

        Chain:
          [lfo1]    (animates radius) ─→ circle1.radius
          [circle1] ──────────────────→ [displace1] → [edge1] → [level1] → [out1]
          [noise1]  (animated noise) ─→/
        """
        if self.comp.op('animated_circle'):
            return

        effect = self.comp.create(baseCOMP, 'animated_circle')
        effect.nodeX = 250; effect.nodeY = 0

        # ── LFO CHOP ──
        lfo = effect.create(lfoCHOP, 'lfo1')
        lfo.nodeX = 200; lfo.nodeY = -200
        try:
            lfo.par.type = 0; lfo.par.amp = 0.05
            lfo.par.offset = 0.35; lfo.par.freq = 0.5
        except Exception: pass

        # ── Circle TOP ──
        circle = effect.create(circleTOP, 'circle1')
        circle.nodeX = 0; circle.nodeY = 0
        try:
            circle.par.fillr = 1.0; circle.par.fillg = 1.0
            circle.par.fillb = 1.0; circle.par.filla = 1.0
        except Exception: pass
        # LFO drives both radius axes
        try:
            circle.par.radiusx.expr = "op('lfo1')['chan1']"
            circle.par.radiusy.expr = "op('lfo1')['chan1']"
        except Exception: pass
        self._setRes(circle)

        # ── Noise TOP ──
        noise = effect.create(noiseTOP, 'noise1')
        noise.nodeX = 0; noise.nodeY = -200
        try:
            noise.par.period = 0.4; noise.par.harmonics = 4
            noise.par.t.expr = "absTime.seconds * 0.3"
        except Exception: pass
        self._setRes(noise)

        # ── Displace TOP ──
        displace = effect.create(displaceTOP, 'displace1')
        displace.nodeX = 200; displace.nodeY = 0
        self._setRes(displace)
        try: displace.par.displacex = 0.04; displace.par.displacey = 0.04
        except Exception: pass
        try:
            displace.inputConnectors[0].connect(circle)
            displace.inputConnectors[1].connect(noise)
        except Exception: pass

        # ── Edge TOP ──
        edge = effect.create(edgeTOP, 'edge1')
        edge.nodeX = 400; edge.nodeY = 0
        self._setRes(edge)
        try:
            edge.par.edgewidth = 0.012
            edge.par.edger = 1.0; edge.par.edgeg = 0.2; edge.par.edgeb = 0.1
        except Exception: pass
        try: edge.inputConnectors[0].connect(displace)
        except Exception: pass

        # ── Level TOP ──
        level = effect.create(levelTOP, 'level1')
        level.nodeX = 600; level.nodeY = 0
        self._setRes(level)
        try: level.par.opacity = 1.0; level.par.brightness = 1.0
        except Exception: pass
        try: level.inputConnectors[0].connect(edge)
        except Exception: pass

        # ── Out TOP ──
        out = effect.create(outTOP, 'out1')
        out.nodeX = 800; out.nodeY = 0
        self._setRes(out)
        try: out.inputConnectors[0].connect(level)
        except Exception: pass

        print("[BG Effects] Built 'animated_circle'.")
