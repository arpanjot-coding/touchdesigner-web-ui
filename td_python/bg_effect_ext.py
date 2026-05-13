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
        # Cook management is driven by the panel streaming lifecycle:
        #   _startEffectStream() → ActivateEffect(name)
        #   _stopEffectStream()  → DeactivateAll()
        # Effects cook freely until a stream takes control.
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
