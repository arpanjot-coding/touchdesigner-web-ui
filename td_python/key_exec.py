"""
============================================================================
TouchDesigner Web UI Plugin - Keyboard Router
============================================================================
Injected into the 'key_exec' DAT Execute DAT by bootstrap_ext.py on Build.
Routes keyboard events from key_in (Keyboard In DAT) to the active Web
Render TOP.

To edit: modify this file and press Build in the bootstrap COMP.
============================================================================
"""


def _get_web_top():
    trans = parent().op('transitions')
    if trans and hasattr(trans.ext, 'WebUITransitionExt'):
        return trans.ext.WebUITransitionExt.GetActiveWebTop()
    return None


def onTableChange(dat):
    """Forward the most recent key event to the active Web Render TOP."""
    wt = _get_web_top()
    if not wt or dat.numRows < 2:
        return
    try:
        row   = dat.numRows - 1
        key   = dat[row, 'key'].val       if dat.cell(row, 'key')       else ''
        char  = dat[row, 'character'].val if dat.cell(row, 'character') else ''
        shift = int(dat[row, 'shift'].val) if dat.cell(row, 'shift')   else 0
        alt   = int(dat[row, 'alt'].val)   if dat.cell(row, 'alt')     else 0
        ctrl  = int(dat[row, 'ctrl'].val)  if dat.cell(row, 'ctrl')    else 0
        if key:
            wt.sendKey(key, char=char,
                       shift=bool(shift), alt=bool(alt), ctrl=bool(ctrl))
    except Exception as e:
        print(f'[Touch] Key forward error: {e}')
    return
