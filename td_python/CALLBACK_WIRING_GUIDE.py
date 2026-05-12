"""
============================================================================
TouchDesigner Web UI Plugin - Wiring Guide  (v3 — Fully Automated)
============================================================================
ONLY 1 CODE TO PASTE  +  2 EXTENSIONS TO CONNECT.
Everything else is created automatically.

NETWORK LAYOUT:
  execute1 DAT  ──  (project-level, startup registration)
  master_ext.py ──► web_UI COMP    (extension source file)
  panel_ext.py  ──► web_page COMP  (extension source file)
  ─────────────────────────────────────────────────────────────────
  Both COMPs auto-create all internal operators (parexec1, ws_bridge,
  ws_callbacks, CHOP chain, chopexec1) when you click Re-Init Extensions.
============================================================================


STEP 1 — web_UI COMP (Master: global theme, cursor, scrollbar, etc.)
─────────────────────────────────────────────────────────────────────
  1. Create a Container COMP, name it  web_UI
  2. Set Customize > Extensions:
       Ext 1 Object:  mod.master_ext.WebUIMasterExt(me)
       Ext 1 Name:    WebUIMasterExt
  3. Set Custom Parameters:
       Projectpath (Str) → C:/Users/sarpa/Desktop/WEB Template
  4. Click Re-Init Extensions

  → Textport will show:
      [WebUI Master] Extension initialized.
      [WebUI Master] Setup: parexec1 (Parameter Execute DAT) created.
      [WebUI Master] Setup: parexec1 callbacks written.
      [WebUI Master] Parameters built from master.json.

  → All theme/cursor/scrollbar/transition/background parameter pages
    appear automatically. parexec1 is auto-created inside web_UI.


STEP 2 — web_page COMP (Panel: per-page content, positions, mouse)
──────────────────────────────────────────────────────────────────
  1. Create a Container COMP, name it  web_page
  2. Inside web_page, create a Web Render TOP (e.g. web_page_path)
     Set its URL to your start page:
       file:///C:/Users/sarpa/Desktop/WEB Template/pages/start_page/index.html
  3. Set Customize > Extensions:
       Ext 1 Object:  mod.panel_ext.WebUIPanelExt(me)
       Ext 1 Name:    WebUIPanelExt
  4. Set Custom Parameters:
       Projectpath  (Str) → C:/Users/sarpa/Desktop/WEB Template
       Selectpage   (Str) → start_page
       Webrendertop (Str) → web_page_path  (name of your Web Render TOP)
  5. Click Re-Init Extensions

  → After ~5 frames, Setup() creates ALL of these inside web_page:
      ws_bridge           (WebSocket DAT     — JS→TD communication server)
      ws_callbacks        (Text DAT          — Routes messages to OnCefQuery)
      parexec1            (ParExec DAT       — parameter change routing)
      panel_interactions  (Panel CHOP        — mouse insideu/insidev/lselect)
      filter              (Filter CHOP       — smooth mouse data)
      out_web             (Out CHOP          — named output for chopexec1)
      chopexec1           (CHOP Execute DAT  — interactMouse() bridge)

  → Textport summary:
      [WebUI Panel] Setup complete:
        1. Web Render TOP : web_page_path
        2. ws_bridge      : ws_bridge (WebSocket Server)
        3. parexec1       : parexec1
        4. Panel CHOP     : panel_interactions
        5. Filter CHOP    : filter
        6. Out CHOP       : out_web
        7. chopexec1      : chopexec1


STEP 3 — execute1 DAT (Startup: register Web Render TOP with master)
─────────────────────────────────────────────────────────────────────
Create a project-level Execute DAT (execute1).
Enable its "Start" callback. Paste ONLY this code:
"""

# ── PASTE THIS INTO execute1 ──
def onStart():
    """Registers the Web Render TOP with the master so global theme changes broadcast."""
    MASTER_PATH  = '/web_UI'          # Path to your Master COMP
    PANEL_PATH   = '/web_page'        # Path to your Panel COMP
    WEBRENDER    = 'web_page_path'    # Name of Web Render TOP inside the panel

    master = op(MASTER_PATH)
    panel  = op(PANEL_PATH)

    if master and hasattr(master.ext, 'WebUIMasterExt'):
        web_top = panel.op(WEBRENDER) if panel else None
        if web_top:
            master.ext.WebUIMasterExt.RegisterWebRenderTop(web_top.path)
            master.ext.WebUIMasterExt.PushAllToWeb()
            print("[WebUI] Startup: Web Render TOP registered and settings pushed.")
        else:
            print("[WebUI] Startup: Web Render TOP not found.")
    else:
        print("[WebUI] Startup: Master extension not ready.")


"""
============================================================================
SUMMARY — What you do vs what auto-creates
============================================================================

  YOU DO (3 things total):
    1.  Connect master_ext.py → web_UI COMP   (set as extension)
    2.  Connect panel_ext.py  → web_page COMP (set as extension)
    3.  Paste execute1 code   → execute1 DAT  (startup registration)

  AUTO-CREATED by master_ext.py:
    parexec1 DAT         parameter change routing (inside web_UI)
    6 parameter pages    Themecolors, Typography, Cursor, Scrollbar,
                         Transition, Background

  AUTO-CREATED by panel_ext.py:
    ws_bridge DAT        WebSocket server bridge (JS→TD)
    ws_callbacks DAT     WebSocket callbacks
    parexec1 DAT         parameter change routing (inside web_page)
    panel_interactions   Panel CHOP (insideu, insidev, lselect)
    filter               Filter CHOP (mouse smoothing)
    out_web              Out CHOP (named output)
    chopexec1 DAT        interactMouse() bridge

============================================================================
QUICK-FIX COMMANDS (textport)
============================================================================
# Re-run full Panel Setup (recreates any missing operators):
op('/web_page').ext.WebUIPanelExt.Setup()

# Re-run Master parexec setup:
op('/web_UI').ext.WebUIMasterExt._SetupParExec()

# Manually request schema (rebuilds content parameters from page):
op('/web_page').ext.WebUIPanelExt.Refresh()

# Rebuild master parameters from master.json:
op('/web_UI').ext.WebUIMasterExt.BuildParameters()

# Push all master settings to the web page:
op('/web_UI').ext.WebUIMasterExt.PushAllToWeb()
"""
