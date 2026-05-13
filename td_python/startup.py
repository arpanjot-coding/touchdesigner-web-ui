"""
============================================================================
TouchDesigner Web UI Plugin - Project Startup
============================================================================
Injected into the 'execute1' Execute DAT by bootstrap_ext.py on Build.
Runs onStart() when the TouchDesigner project is opened.

Responsibilities:
  1. Triggers WebUIMasterExt.BuildParameters() to refresh the master COMP.
  2. Auto-registers all web_ panel Web Render TOPs with the master.
  3. Calls PushAllToWeb() to push the initial theme/config to every page.

To edit: modify this file and press Build in the bootstrap COMP.
============================================================================
"""


def onStart():
    """Registers all Web Render TOPs with the master on startup."""
    master = op('web_UI')
    if not master or not hasattr(master.ext, 'WebUIMasterExt'):
        print('[WebUI Startup] Master extension not ready.')
        return

    master.ext.WebUIMasterExt.BuildParameters()

    # Auto-register all web_ panels with the master
    for comp in parent().findChildren(depth=1):
        if comp.name.startswith('web_') and comp.name != 'web_UI':
            webtop_name = comp.par.Webrendertop.eval() if hasattr(comp.par, 'Webrendertop') else None
            if webtop_name:
                webtop = comp.op(webtop_name)
                if webtop:
                    master.ext.WebUIMasterExt.RegisterWebRenderTop(webtop.path)

    master.ext.WebUIMasterExt.PushAllToWeb()
    print('[WebUI Startup] Initialization complete.')
