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
    <h1 data-td-id="title_1" data-td-type="headers" class="glow-text">Fallback Title</h1>
    <p data-td-id="main_text_1" data-td-type="bodies">Fallback body text</p>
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
   - **Key Dictionary Convention:** Use standard names like `title_1`, `title_2`, `main_text_1`, `value_1`, `button_1`, etc., so TouchDesigner generates perfectly formatted UI labels.
5. In TouchDesigner, point your Web Render TOP to this folder (or use the Bootstrapper to do it automatically).

### ⚠️ CRITICAL: content.json ↔ HTML Key Alignment

The `data-td-id` attribute in HTML **must exactly match** the key in `content.json`.

```html
<!-- HTML -->
<h1 data-td-id="main_text_1" data-td-type="bodies">Fallback</h1>
```
```json
// content.json — key MUST be "main_text_1", NOT "text_one"
"content": {
    "main_text_1": "The actual text..."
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

### The Bootstrapper Workflow (Recommended)

To completely set up the TouchDesigner project, you no longer need to wire callbacks manually.

1. Create a fresh Container COMP in the root of your project and name it `WebUI_Bootstrap`.
2. Drop `bootstrap_ext.py` onto it to set it as an extension.
3. Set the `Projectpath` custom parameter to your WEB Template folder.
4. Click the **Build** pulse button.

**What happens next?**
The bootstrapper automatically:
- Scans your `/pages/` directory for folders containing an `index.html`.
- Creates the `web_UI` Master COMP and wires `master_ext.py`.
- Creates the shared `ws_bridge` WebSocket server inside the master.
- Creates individual `web_{page_name}` Panel COMPs for every page it found.
- Wires `panel_ext.py` to each panel, creates the Web Render TOP, and builds the CHOP interaction chains.
- Creates the `execute1` startup script to register all panels.

### COMP Architecture
```text
/project1/
├── WebUI_Bootstrap (Container COMP)     ← The Bootstrapper Tool
│   ├── Extension: bootstrap_ext.py
│   └── Custom Pars: Projectpath, Build, Rebuild, Status
│
├── web_UI (Container COMP)              ← The Master
│   ├── Extension: master_ext.py
│   └── ws_callbacks (Text DAT)          ← Routes WebSocket messages
│
├── button_execute (DAT Execute)         ← GLOBAL Button Press Handler
├── Web_Output (Switch TOP)              ← GLOBAL Render Output
├── execute1 (Execute DAT)               ← Startup Initialization Script
│
├── web_start_page (Container COMP)      ← Panel for start_page
│   ├── Extension: panel_ext.py
│   ├── web_page_path (Web Render TOP)
│   ├── button_event_data (Table DAT)    ← Stores last button press info
│   ├── out_buttons (Out DAT)            ← Pink output connector
│   └── out1 (Out TOP)                   ← Purple output connector
│
└── web_page_one (Container COMP)        ← Panel for page_one
    └── (same internals as above)
```

### Manual Setup / Internals

If you prefer to build the network manually or need to debug:

**1. WebSocket Routing (ws_callbacks)**
All pages connect to `ws://localhost:9980`. When a page sends a message, `td-core-api.js` automatically prefixes it with the page ID (e.g., `start_page|schema:{...}`). The master COMP receives this and calls `op('web_start_page').ext.WebUIPanelExt.OnCefQuery()`.

**2. Startup Script (execute1)**
All Web Render TOPs must be registered with the master so they receive global broadcast updates (like theme changes).
```python
def onStart():
    master = op('web_UI')
    if master and hasattr(master.ext, 'WebUIMasterExt'):
        master.ext.WebUIMasterExt.BuildParameters()
        
        # Register panels
        for comp in parent().findChildren(type=containerCOMP, depth=1):
            if comp.name.startswith('web_') and comp.name != 'web_UI':
                webtop_name = comp.par.Webrendertop.eval()
                webtop = comp.op(webtop_name)
                if webtop:
                    master.ext.WebUIMasterExt.RegisterWebRenderTop(webtop.path)
                    
        master.ext.WebUIMasterExt.PushAllToWeb()
```

---

## 7. Global Button & Navigation System

Navigation and button clicks use a centralized, wire-free **Table DAT** architecture.

### Flow
```
User clicks button → JS sends WebSocket message → Panel updates Table DAT → Global DAT Execute fires → TD switches pages
```

### How It Works
1. A web page button calls `window.TDUI.buttonPressed(this)`. It reads its `data-td-id` and `data-td-action`.
   - Actions can be `"pulse"` or `"page:page_name"`.
2. Inside TouchDesigner, the panel receives the WebSocket message and instantly writes a single row to its internal `button_event_data` Table DAT.
   - The row contains: `button_id`, `action`, `target_page`, and the calculated `page_index`.
3. The global `button_execute` DAT Execute script (created automatically by the Bootstrapper) listens to ALL `out_buttons` DATs across the project using the wildcard `web_*/out_buttons`.
4. When `button_execute` triggers:
   - If the action is `page`, it automatically tells the global `Web_Output` Switch TOP to change its index to the correct `page_index`.
   - If the action is `pulse`, you can add your own custom logic to the `button_execute` script to handle it!

### UI Coordinate Management (Clean Parameter Dropdowns)
Instead of a massively cluttered parameter window showing X/Y coordinates for every single element simultaneously, the UI uses a clean dropdown approach:
- Select a web panel component and go to the **Text** parameter page.
- At the bottom, beneath the visual divider line, use the **Target Element (Pos)** dropdown to select which element you want to move.
- Adjust the **X Coordinate** and **Y Coordinate** sliders beneath it. 
- The sliders dynamically update to show the current position of whatever element you selected, and moving them instantly saves the new position to `content.json`.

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
