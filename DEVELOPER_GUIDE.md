# TouchDesigner WEB Template Developer Guide
*Version 3.0 (Full Bridge Edition)*

## 🚨 PRIME DIRECTIVE: Strict Component & JSON Separation 🚨

This project uses a **Server-Driven UI architecture**. Do not treat this like a standard web project.
The frontend is a "dumb" renderer. All content, configuration, themes, transitions, and backgrounds are driven by JSON files. TouchDesigner acts as the backend server reading/writing these JSONs.

### The 3 Rules
1. **Never hardcode styles** in `style.css` (Colors, fonts). Always use the CSS variables mapped from `master.json`.
2. **Never put content in HTML**. Text, images, and video URLs must be injected via `content.json`.
3. **Use the `td-comp` convention**. All structural elements must be wrapped in components so TouchDesigner can discover them via `getSchema()`.

---

## 1. Directory Structure

```text
WEB Template/
├── assets/                     # Shared images, videos, and fonts
├── core/
│   ├── master.json             # Global Theme, Transitions, Backgrounds
│   ├── css/
│   │   └── td-core-theme.css   # Base tokens and layout system
│   ├── js/
│   │   ├── td-core-api.js      # The JSON Loader and Bridge API
│   │   ├── td-transitions.js   # 15 Page Transition effects
│   │   └── td-backgrounds.js   # 6 Background rendering types
│   ├── components/             # Pre-built Component Library (CSS/JS)
│   └── cursor/                 # Visual TouchDesigner cursor module
├── pages/
│   ├── start_page/             # Start page (hero + enter button)
│   ├── page_one/               # Content page (stats, cards, nav)
│   └── end_page/               # Thank you page (hero + restart)
└── td_python/                  # TouchDesigner Python extensions
    ├── panel_ext.py            # Page-level auto-parameter bridge
    ├── master_ext.py           # Global settings bridge
    └── CALLBACK_WIRING_GUIDE.py # TD callback snippets
```

---

## 2. Component System

Every piece of the UI must use the component convention. This allows TouchDesigner to automatically parse the page, find the components, and generate sliders/text fields for them.

### HTML Structure
```html
<section class="td-comp td-hero" data-td-component="hero" data-td-id="main_hero">
    <h1 data-td-id="hero_title" data-td-type="headers" class="glow-text">Fallback Title</h1>
    <p data-td-id="hero_body" data-td-type="bodies">Fallback body text</p>
</section>
```

- `class="td-comp {component_name}"`: Required for transitions and styling.
- `data-td-component`: Tells TD what this whole block is (e.g., `hero`, `stat-counter`).
- `data-td-id`: The exact JSON key this element looks for. **Must be unique per page.**
- `data-td-type`: The grouping for TouchDesigner (`headers`, `bodies`, `media`, `buttons`).

### Available Pre-Built Components
You can compose pages rapidly using these 12 available components (styles are auto-imported):
1. `td-hero`
2. `td-content-card`
3. `td-stat-counter` (includes auto count-up JS)
4. `td-btn-group`
5. `td-image-gallery`
6. `td-navbar`
7. `td-tab-panel` (includes tab switching JS)
8. `td-accordion` (includes open/close JS)
9. `td-progress`
10. `td-quote`
11. `td-logo-grid`
12. `td-timeline`

---

## 3. The `master.json` Configuration

The `core/master.json` file controls the entire look and feel of the app globally.

### Theme Colors
```json
"theme": {
    "colors": {
        "textPrimary": "#FFFFFF",
        "accentPrimary": "#00A19B",
        "bgBase": "#050505",
        "bgSurface": "rgba(20, 20, 20, 0.7)"
    }
}
```
These are automatically mapped to CSS variables: `textPrimary` → `--td-text-primary`

### Transition System
```json
"transition": {
    "type": "fade",
    "duration": "0.4s",
    "easing": "ease-in-out"
}
```
Available types: `none`, `fade`, `slide-left`, `slide-right`, `slide-up`, `slide-down`, `zoom-in`, `zoom-out`, `flip-x`, `flip-y`, `blur`, `wipe-left`, `wipe-up`, `glitch`, `curtain` (15 total)

### Background System
```json
"background": {
    "type": "animated-gradient",
    "config": {
        "colors": ["#050505", "#0a1628", "#050505"],
        "speed": "15s"
    }
}
```
Available types: `solid`, `gradient`, `animated-gradient`, `image`, `video`, `particles`

*Note: A page's `content.json` can define its own `"background"` block to override the master.*

---

## 4. How to Create a New Page

1. Duplicate an existing folder in `pages/` (e.g., `start_page`).
2. Rename the folder (e.g., `my_new_page`).
3. Edit `index.html`:
   - Add `td-comp` elements inside the `.td-container`.
   - Give every text element a unique `data-td-id` and `data-td-type`.
   - If using interactive components (stats, tabs, accordions), link their JS:
     `<script src="../../core/components/td-stat-counter.js" defer></script>`
4. Edit `content.json` — ensure the keys match your `data-td-id` attributes **exactly**.
5. In TouchDesigner, point your Web Render TOP to this folder.

### ⚠️ CRITICAL: content.json ↔ HTML Key Alignment

The `data-td-id` attribute in HTML **must exactly match** the key in `content.json`.

```html
<!-- HTML -->
<h1 data-td-id="section_1_body" data-td-type="bodies">Fallback</h1>
```
```json
// content.json — key MUST be "section_1_body", NOT "body_1"
"content": {
    "section_1_body": "The actual text..."
}
```

If these don't match, the text will show the HTML fallback value and TouchDesigner won't be able to control it.

---

## 5. Script Loading Rules

### ⚠️ CAUTION: Never Load Scripts Twice

Each HTML page should load scripts **once** using this exact pattern:

```html
<head>
    <!-- CSS first -->
    <link rel="stylesheet" href="../../core/css/td-core-theme.css">
    <link rel="stylesheet" href="../../core/cursor/td-cursor.css">
    <link rel="stylesheet" href="your-page-style.css">
    
    <!-- JS with defer (loads after DOM, executes in order) -->
    <script src="../../core/js/td-transitions.js" defer></script>
    <script src="../../core/js/td-backgrounds.js" defer></script>
    <script src="../../core/js/td-core-api.js" defer></script>
</head>
<body>
    <!-- ... your content ... -->
    
    <!-- Only cursor.js at the bottom (it needs its own DOMContentLoaded) -->
    <script src="../../core/cursor/td-cursor.js"></script>
</body>
```

**Do NOT** add `td-core-api.js` twice (once in `<head>` with defer AND once in `<body>`). This causes the boot sequence to run twice, sending duplicate schemas to TouchDesigner.

---

## 6. TouchDesigner Setup Guide

### COMP Architecture
```text
/project1/
├── WebUI_Master (Container COMP)
│   ├── Extension: master_ext.py → Class: WebUIMasterExt
│   └── Custom Pars: Projectpath (Str)
│
└── WebUI_Panel (Container COMP)
    ├── Extension: panel_ext.py → Class: WebUIPanelExt
    ├── Custom Pars: Projectpath (Str), Selectpage (Str), Webrendertop (Str)
    ├── webrender1 (Web Render TOP)
    ├── ws_bridge (WebSocket DAT) — JS→TD bridge
    ├── ws_callbacks (Text DAT) — routes WebSocket messages
    ├── panel1 (Panel CHOP) — captures mouse input
    ├── select1 (Select CHOP) — extracts insideu, insidev
    └── chopexec2 (CHOP Execute DAT) — sends interactMouse()
```

### Required Parameters

**On WebUI_Master COMP:**
| Parameter | Type | Example |
|-----------|------|---------|
| `Projectpath` | String | `C:/Users/sarpa/Desktop/WEB Template` |

**On WebUI_Panel COMP:**
| Parameter | Type | Example |
|-----------|------|---------|
| `Projectpath` | String | `C:/Users/sarpa/Desktop/WEB Template` |
| `Selectpage` | String | `start_page` |
| `Webrendertop` | String | `webrender1` |

### Callback Wiring

**1. Panel COMP — Parameter Callback:**
```python
def onParValueChange(par, prev):
    if hasattr(par.owner.ext, 'WebUIPanelExt'):
        par.owner.ext.WebUIPanelExt.onParValueChange(par, prev)
```

**2. WebSocket DAT — onReceiveText Callback:**
```python
def onReceiveText(dat, rowIndex, message, bytes):
    panel_comp = dat.parent()
    if hasattr(panel_comp.ext, 'WebUIPanelExt'):
        panel_comp.ext.WebUIPanelExt.OnCefQuery(message)
```

**3. Master COMP — Parameter Callback:**
```python
def onParValueChange(par, prev):
    if hasattr(par.owner.ext, 'WebUIMasterExt'):
        par.owner.ext.WebUIMasterExt.onParValueChange(par, prev)
```

**4. Startup Script (Execute DAT):**
```python
def onStart():
    master = op('WebUI_Master')
    if master and hasattr(master.ext, 'WebUIMasterExt'):
        master.ext.WebUIMasterExt.BuildParameters()
    
    panel = op('WebUI_Panel')
    if panel and master:
        web_top = panel.op('webrender1')
        if web_top:
            master.ext.WebUIMasterExt.RegisterWebRenderTop(web_top.path)
    
    if master and hasattr(master.ext, 'WebUIMasterExt'):
        master.ext.WebUIMasterExt.PushAllToWeb()
```

---

## 7. Navigation System

Navigation uses a **pulse-based handoff** instead of direct browser navigation.

### Flow
```
User clicks button → JS sends WebSocket message → TD receives pulse → TD navigates when ready
```

### How It Works
1. Web page button calls `window.TDUI.navigateToPage('../page_one/index.html')`
2. Inside TD, this **does NOT navigate** — it only sends a `"button:<id>:page:<name>"` WebSocket message
3. `panel_ext.py` receives it and:
   - Sets `Navtarget` (read-only) = the target URL
   - Sets `Navtargetfolder` (read-only) = the extracted folder name
   - Pulses `Navnext` or `Navprev` (momentary True→False)
   - Pulses `Navbtnpressed` (always, regardless of direction)
4. TD user can:
   - Wire a CHOP Execute to `Navnext` pulse → call `GoToTarget()`
   - Press the `Navgo` pulse button manually
   - Run custom logic (transitions, data saves) before navigating

### Auto-Navigation (Simplest Setup)
If you just want buttons to navigate immediately without custom logic:
```python
# In the Panel COMP's CHOP Execute, watching the Navnext/Navprev channels:
def onOffToOn(channel, sampleIndex, val, prev):
    if channel.name in ['Navnext', 'Navprev', 'Navbtnpressed']:
        op('WebUI_Panel').ext.WebUIPanelExt.GoToTarget()
```

### Local Browser Testing
When testing locally in Chrome (no `cefQuery` available), `navigateToPage()` falls back to standard browser navigation automatically.

---

## 8. Common Pitfalls & Cautions

### ⚠️ content.json Keys Must Match HTML
If you rename a `data-td-id` in HTML, you **must** update the corresponding key in `content.json` and `positions` block. Mismatched keys silently fail — the fallback text shows instead.

### ⚠️ Do Not Edit JSON While TD Is Running
The Python extensions read/write JSON files. If you edit `content.json` or `master.json` in a text editor while TouchDesigner is running, your changes may be overwritten on the next parameter change in TD. Always edit through TD's Custom Parameters.

### ⚠️ Schema Only Fires on Page Load
The `getSchema()` function runs once when the HTML page finishes loading. If you dynamically add components via JavaScript after boot, call `window.TDUI.getSchema()` manually — or press `Refresh()` in the Panel extension.

### ⚠️ Web Render TOP URL Must Use Forward Slashes
When setting the URL in TouchDesigner, always use forward slashes (`/`), even on Windows. The `OnPageChanged()` method handles this automatically, but if you set URLs manually, use:
```python
web.par.url = "C:/Users/sarpa/Desktop/WEB Template/pages/start_page/index.html"
```

### ⚠️ Particle Background Performance
The particle system uses `requestAnimationFrame` with a canvas. For more than 100 particles with `connected: true` (line drawing), expect significant CPU usage. Keep particle count under 80 for smooth 60FPS.

### ⚠️ Cursor Module Requires Explicit interactMouse
The custom cursor only works when you send `interactMouse(u, v)` from a Panel CHOP → CHOP Execute. It does not work from standard mouse input inside TD — you must route through the Panel CHOP.

### Testing Locally
Due to CORS security, `fetch()`ing JSON files via the `file://` protocol fails in modern browsers.
- **In TouchDesigner**: Works fine natively (CEF renderer).
- **In Chrome (Local)**: The `td-core-api.js` has a fallback `XMLHttpRequest` loader, but for best results, run `npx serve .` in the project root.
