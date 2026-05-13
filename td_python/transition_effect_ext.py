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
  TOPs inside each effect read resolution from the plugin container via
  parent().parent().parent().width/height expressions (same as bg_effects).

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
        # Cook management is driven by the transition lifecycle:
        #   _startTransition() → ActivateEffect(name)
        #   _finishTransition() → DeactivateAll()
        # Effects cook freely until a transition takes control.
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
            list[str]: Sorted effect names, e.g. ['iris_wipe', 'pixelate']
        """
        effects = []
        for child in self.comp.findChildren(type=baseCOMP, depth=1):
            if child.op('out1'):
                effects.append(child.name)
        return sorted(effects)

    def GetEffectPaths(self):
        """Returns a dict mapping effect name → absolute path to its out1 TOP.

        Returns:
            dict[str, str]: e.g. {'iris_wipe': '/project1/.../out1'}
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
