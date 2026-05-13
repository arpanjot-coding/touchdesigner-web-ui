"""
============================================================================
TouchDesigner Web UI Plugin - Mouse Router
============================================================================
Injected into the 'touch_exec' CHOP Execute DAT by bootstrap_ext.py on Build.
Routes mouse events from out_touch to the active Web Render TOP.

Channels listened to (from out_touch Null CHOP):
  insideu / insidev  — normalised mouse UV position
  select             — left click state (lselect renamed via touch_filter)
  rollu              — scroll wheel accumulator

To edit: modify this file and press Build in the bootstrap COMP.
============================================================================
"""


def _get_web_top():
    trans = parent().op('transitions')
    if trans and hasattr(trans.ext, 'WebUITransitionExt'):
        return trans.ext.WebUITransitionExt.GetActiveWebTop()
    return None


def _reset_idle():
    trans = parent().op('transitions')
    if trans and hasattr(trans.ext, 'WebUITransitionExt'):
        trans.ext.WebUITransitionExt.ResetIdleTimer()


def _get_click():
    """Read current click state from the select channel."""
    try:
        return int(op('out_touch')['select'][0])
    except:
        return 0


def onValueChange(channel, sampleIndex, val, prev):
    if channel.name == 'select':
        wt = _get_web_top()
        if wt:
            wt.interactMouse(op('out_touch')['insideu'][0],
                             op('out_touch')['insidev'][0],
                             left=int(val))
        if val:
            _reset_idle()
        # Haptic Feedback
        hf = parent().op('haptic_feedback')
        if hf:
            web_ui = parent().op('web_UI')
            if web_ui and hasattr(web_ui.par, 'Hapticenabled') and web_ui.par.Hapticenabled.eval():
                try:
                    hf.par.value0 = int(val)
                except:
                    pass
            elif val == 0:
                try:
                    hf.par.value0 = 0
                except:
                    pass
    elif channel.name in ('insideu', 'insidev'):
        wt = _get_web_top()
        if wt:
            wt.interactMouse(op('out_touch')['insideu'][0],
                             op('out_touch')['insidev'][0],
                             left=_get_click())
    elif channel.name == 'rollu':
        wt = _get_web_top()
        if wt and val != prev:
            delta = int((val - prev) * 120)
            wt.interactMouse(op('out_touch')['insideu'][0],
                             op('out_touch')['insidev'][0],
                             left=_get_click(), wheel=delta)
        _reset_idle()
    return


# Backup callbacks — onValueChange handles clicks above,
# but these fire too if the offtoon/ontooff flags are set.
def onOffToOn(channel, sampleIndex, val, prev):
    if channel.name == 'select':
        wt = _get_web_top()
        if wt:
            wt.interactMouse(op('out_touch')['insideu'][0],
                             op('out_touch')['insidev'][0], left=1)
        _reset_idle()
        hf = parent().op('haptic_feedback')
        if hf:
            web_ui = parent().op('web_UI')
            if web_ui and hasattr(web_ui.par, 'Hapticenabled') and web_ui.par.Hapticenabled.eval():
                try:
                    hf.par.value0 = 1
                except:
                    pass
    return


def onOnToOff(channel, sampleIndex, val, prev):
    if channel.name == 'select':
        wt = _get_web_top()
        if wt:
            wt.interactMouse(op('out_touch')['insideu'][0],
                             op('out_touch')['insidev'][0], left=0)
        hf = parent().op('haptic_feedback')
        if hf:
            try:
                hf.par.value0 = 0
            except:
                pass
    return
