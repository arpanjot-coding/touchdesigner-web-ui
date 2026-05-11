"""
============================================================================
TouchDesigner Web UI Plugin - Callback Wiring Template
============================================================================
This file documents the EXACT callbacks you need to set up in TouchDesigner
to make the panel_ext and master_ext work.

Copy-paste these into the appropriate places in your .toe project.
============================================================================
"""

# =========================================================================
# 1. PANEL COMP — Parameter Change Callback
# =========================================================================
# Location: The Container COMP's "Callbacks DAT" (or the Extension itself)
# In TouchDesigner, right-click the COMP → Customize Component → Parameters
# → Under "Ext 1", point to panel_ext and set Extension Name to "WebUIPanelExt"
#
# Then in the COMP's parameter callback DAT:

def onParValueChange(par, prev):
    """Auto-routes parameter changes to the Panel Extension."""
    if hasattr(par.owner.ext, 'WebUIPanelExt'):
        par.owner.ext.WebUIPanelExt.onParValueChange(par, prev)
    return


# =========================================================================
# 2. WEB CLIENT DAT — cefQuery Handler  
# =========================================================================
# Location: The Web Client DAT inside your Panel COMP
# (This DAT is automatically created when you add a Web Render TOP)
#
# In its callbacks:

def onQuery(webClientDAT, id, request, response):
    """
    Receives messages from the web page's cefQuery calls.
    Routes them to the Panel Extension for processing.
    """
    # Find the parent COMP that has the extension
    panel_comp = webClientDAT.parent()
    
    if hasattr(panel_comp.ext, 'WebUIPanelExt'):
        panel_comp.ext.WebUIPanelExt.OnCefQuery(request)
    
    # Always respond so the web page doesn't hang
    response.default = True
    return


# =========================================================================
# 3. MASTER COMP — Parameter Change Callback
# =========================================================================
# Location: The Master COMP's parameter callback DAT
# Set Extension Name to "WebUIMasterExt"

def onParValueChange(par, prev):
    """Auto-routes parameter changes to the Master Extension."""
    if hasattr(par.owner.ext, 'WebUIMasterExt'):
        par.owner.ext.WebUIMasterExt.onParValueChange(par, prev)
    return


# =========================================================================
# 4. STARTUP SCRIPT (Run once when the project opens)
# =========================================================================
# Location: A Text DAT set to run on project start, or in an Execute DAT

def onStart():
    """
    Initialize the WebUI system when the TouchDesigner project opens.
    """
    # 1. Build the master parameters from master.json
    master = op('WebUI_Master')  # <-- Replace with your actual Master COMP path
    if master and hasattr(master.ext, 'WebUIMasterExt'):
        master.ext.WebUIMasterExt.BuildParameters()
    
    # 2. Register each Web Render TOP with the master
    #    (So global changes broadcast to all pages)
    panel = op('WebUI_Panel')  # <-- Replace with your actual Panel COMP path
    if panel and master:
        web_top = panel.op('webrender1')  # <-- Replace with your Web Render TOP name
        if web_top and hasattr(master.ext, 'WebUIMasterExt'):
            master.ext.WebUIMasterExt.RegisterWebRenderTop(web_top.path)
    
    # 3. Push current settings to the web page
    if master and hasattr(master.ext, 'WebUIMasterExt'):
        master.ext.WebUIMasterExt.PushAllToWeb()
    
    print("[WebUI] Startup complete.")


# =========================================================================
# 5. SELECTPAGE PARAMETER CALLBACK (Optional)
# =========================================================================
# If you want the Panel COMP to auto-navigate when Selectpage changes:

def onSelectpageChange(par, prev):
    """
    Trigger page navigation when the Selectpage dropdown changes.
    Add this logic inside the Panel COMP's onParValueChange callback.
    """
    if par.name == 'Selectpage':
        if hasattr(par.owner.ext, 'WebUIPanelExt'):
            par.owner.ext.WebUIPanelExt.OnPageChanged()
