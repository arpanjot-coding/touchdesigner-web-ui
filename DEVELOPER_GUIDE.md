# TouchDesigner WEB Template Developer Guide
*Version 4.0 (Kiosk OS Edition)*

## 🚨 PRIME DIRECTIVE: Strict Component & JSON Separation 🚨

This project uses a **Server-Driven UI architecture**. Do not treat this like a standard web project.
The frontend is a "dumb" renderer. All content, configuration, themes, transitions, and backgrounds are driven by JSON files. TouchDesigner acts as the backend server reading/writing these JSONs.

### The 3 Rules
1. **Never hardcode styles** in CSS (Colors, fonts). Always use the CSS variables mapped from `master.json`.
2. **Never put content in HTML**. Text, images, and video URLs must be injected via `content.json`.
3. **Use the `td-comp` convention**. All structural elements must be wrapped in components so TouchDesigner can discover them via `getSchema()`.

---

## 1. Directory Structure

```text
WEB Template/
├── assets/                     # Shared images, videos, fonts, QR codes
│   └── fonts/                  # Bundled offline fonts (Inter, Orbitron)
├── core/
│   ├── master.json             # Global Theme, Transitions, Backgrounds, Attract Loop, Media, Language
│   ├── css/
│   │   └── td-core-theme.css   # Base tokens, layout system, accent opacity utilities
│   ├── js/
│   │   ├── td-core-api.js      # The JSON Loader, Schema Discovery, and Bridge API
│   │   ├── td-transitions.js   # 15 Page Transition effects
│   │   └── td-backgrounds.js   # 6 Background rendering types
│   ├── components/             # Pre-built Component Library (CSS/JS)
│   │   ├── _components.css     # Master import file (auto-loads all below)
│   │   ├── td-hero.css         # Hero section layout
│   │   ├── td-content-card.css # Glassmorphic info card
│   │   ├── td-stat-counter.*   # Animated count-up stats (CSS + JS)
│   │   ├── td-btn-group.css    # Button group layout
│   │   ├── td-image-gallery.css# Responsive image grid
│   │   ├── td-navbar.css       # Sticky navigation bar
│   │   ├── td-tab-panel.*      # Tabbed content switcher (CSS + JS)
│   │   ├── td-accordion.*      # Collapsible sections (CSS + JS)
│   │   ├── td-progress.*       # Animated progress bar (CSS + JS)
│   │   ├── td-quote.css        # Styled blockquote
│   │   ├── td-logo-grid.css    # Partner/sponsor logo grid
│   │   ├── td-timeline.css     # Vertical timeline
│   │   ├── td-divider.css      # Section separator with optional label
│   │   ├── td-footer.css       # Bottom bar for credits/branding
│   │   ├── td-qr-code.css      # Styled QR code container
│   │   ├── td-video-player.*   # Touch-optimized video player (CSS + JS)
│   │   ├── td-attract-loop.*   # Screen saver overlay (CSS + JS)
│   │   ├── td-lang-switcher.*  # Language selector pills (CSS + JS)
│   │   └── td-toast.*          # Notification system (CSS + JS)
│   └── cursor/                 # Visual TouchDesigner cursor module
├── pages/
│   ├── start_page/             # Start page (hero + enter button)
│   ├── page_one/               # Content page (stats, cards, nav)
│   └── end_page/               # Thank you page (hero + restart)
├── td_python/                  # TouchDesigner Python extensions
│   ├── bootstrap_ext.py        # Network builder & layout manager
│   ├── panel_ext.py            # Page-level auto-parameter bridge
│   ├── master_ext.py           # Global settings bridge
│   ├── transition_ext.py       # Ping-pong transition chain manager
│   └── analytics_ext.py        # Session tracking & CSV export
└── .gitignore                  # Excludes CSV exports, TD temps, layout JSON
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
- `data-td-component`: Tells TD what this whole block is (e.g., `hero`, `stat-counter`, `video-player`).
- `data-td-id`: The exact JSON key this element looks for. **Must be unique per page.**
- `data-td-type`: The grouping for TouchDesigner (`headers`, `bodies`, `media`, `buttons`).

### Available Pre-Built Components (19 total)

| # | Component | Has JS? | Description |
|---|-----------|---------|-------------|
| 1 | `td-hero` | No | Full-width hero section with alignment variants |
| 2 | `td-content-card` | No | Glassmorphic info panel with hover lift |
| 3 | `td-stat-counter` | Yes | Animated count-up number display |
| 4 | `td-btn-group` | No | Flexbox button container with layout variants |
| 5 | `td-image-gallery` | No | Responsive grid with caption reveal on hover |
| 6 | `td-navbar` | No | Sticky glassmorphic navigation bar |
| 7 | `td-tab-panel` | Yes | Tabbed content switcher |
| 8 | `td-accordion` | Yes | Collapsible sections with auto-close option |
| 9 | `td-progress` | Yes | Animated progress bar with shine effect |
| 10 | `td-quote` | No | Styled blockquote with decorative mark |
| 11 | `td-logo-grid` | No | Greyscale-to-color logo grid |
| 12 | `td-timeline` | No | Vertical left/right timeline |
| 13 | `td-divider` | No | Section separator with optional center label |
| 14 | `td-footer` | No | Bottom credits/branding bar |
| 15 | `td-qr-code` | No | White-background QR code container |
| 16 | `td-video-player` | Yes | Custom touch-optimized video player |
| 17 | `td-attract-loop` | Yes | Fullscreen screen saver / attract mode |
| 18 | `td-lang-switcher` | Yes | Multi-language pill selector |
| 19 | `td-toast` | Yes | Stackable notification system |

---

## 3. The `master.json` Configuration

The `core/master.json` file controls the entire look and feel globally. All settings are editable from TD Custom Parameters on the `web_UI` master COMP.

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

### Attract Loop (Screen Saver)
```json
"attractLoop": {
    "enabled": true,
    "type": "gradient",
    "src": "",
    "ctaText": "Touch to Begin",
    "delay": 3,
    "muted": true
}
```
The attract loop activates after the idle timeout fires and the system resets to the home page. Types: `gradient` (animated CSS gradient) or `video` (fullscreen muted MP4). Dismissed on first touch/click.

### Media (Global Audio/Video Settings)
```json
"media": {
    "volume": 1.0,
    "muted": false,
    "autoplay": false
}
```
These settings apply to all `td-video-player` instances across all pages.

### Language
```json
"language": {
    "active": "en",
    "showSwitcher": true
}
```
Controls the active language and whether the on-screen pill switcher is visible.

---

## 4. Multi-Language (i18n) System

Translations are stored per-page in `content.json` alongside the default content:

```json
{
    "content": {
        "title_1": "WELCOME",
        "button_1": "ENTER"
    },
    "translations": {
        "de": { "title_1": "WILLKOMMEN", "button_1": "EINTRETEN" },
        "ja": { "title_1": "ようこそ", "button_1": "入る" }
    },
    "languages": ["en", "de", "ja"],
    "positions": { ... }
}
```

**Rules:**
- `"content"` is always the default/English text (backwards compatible with existing projects).
- `"translations"` is optional — if absent, i18n is disabled for that page.
- `"languages"` drives the Language dropdown in TD and the on-screen switcher.
- Missing translation key → falls back to the default `"content"` value.

---

## 5. How to Create a New Page

1. Duplicate an existing folder in `pages/` (e.g., `start_page`).
2. Rename the folder (e.g., `my_new_page`).
3. Edit `index.html`:
   - Add `td-comp` elements inside the `.td-container`.
   - Give every text element a unique `data-td-id` and `data-td-type`.
   - If using interactive components, link their JS in `<head>`:
     ```html
     <script src="../../core/components/td-video-player.js"></script>
     <script src="../../core/components/td-toast.js"></script>
     ```
4. Edit `content.json` — ensure the keys match your `data-td-id` attributes **exactly**.
5. Add the page name to the `pages` list in your Bootstrap settings and click **Build**.

### Script Loading Order
```html
<head>
    <!-- 1. CSS -->
    <link rel="stylesheet" href="../../core/css/td-core-theme.css">
    <link rel="stylesheet" href="../../core/cursor/td-cursor.css">
    <link rel="stylesheet" href="your-page-style.css">

    <!-- 2. Core JS (order matters: transitions & backgrounds before core-api) -->
    <script src="../../core/js/td-transitions.js"></script>
    <script src="../../core/js/td-backgrounds.js"></script>

    <!-- 3. Component JS (before core-api so they're available at boot) -->
    <script src="../../core/components/td-attract-loop.js"></script>
    <script src="../../core/components/td-lang-switcher.js"></script>
    <script src="../../core/components/td-toast.js"></script>
    <script src="../../core/components/td-video-player.js"></script>

    <!-- 4. Core API (MUST be last — runs boot sequence) -->
    <script src="../../core/js/td-core-api.js"></script>
</head>
<body>
    <!-- ... your content ... -->
    <script src="../../core/cursor/td-cursor.js"></script>
</body>
```

---

## 6. TouchDesigner Architecture

### The Bootstrapper Workflow (Recommended)

1. Create a fresh Container COMP and name it `WebUI_Bootstrap`.
2. Set `bootstrap_ext.py` as its extension.
3. Set the `Projectpath` custom parameter to your WEB Template folder.
4. Click the **Build** pulse button.

### COMP Architecture
```text
/project1/
├── WebUI_Bootstrap (Container COMP)     ← The Bootstrapper Tool
│   ├── Extension: bootstrap_ext.py
│   └── Custom Pars: Projectpath, Build, Rebuild, SaveLayout
│
├── web_UI (Container COMP)              ← The Master
│   ├── Extension: master_ext.py
│   ├── ws_bridge (WebSocket DAT)        ← WebSocket server (port 9980)
│   ├── ws_callbacks (Text DAT)          ← Routes incoming messages to panels
│   └── Custom Par Pages: Theme Colors, Theme Typography, Cursor,
│         Scrollbar, Transition, Background, Attract Loop, Media, Language
│
├── analytics (Container COMP)           ← Session Analytics
│   ├── Extension: analytics_ext.py
│   └── CSV export → {project}/analytical_data/
│
├── transition_0 (Container COMP)        ← Ping-pong Transition Chain
│   ├── Extension: transition_ext.py
│   ├── Idle timeout & auto-reset logic
│   └── Inputs wired from page Web Render TOPs
│
├── execute1 (Execute DAT)               ← Startup Script
│
├── web_start_page (Container COMP)      ← Panel for start_page
│   ├── Extension: panel_ext.py
│   ├── web_start_page (Web Render TOP)
│   ├── out1 (Out TOP)                   ← Output connector
│   └── Custom Par Pages: Page Content, Element Position, Page Animations
│
└── web_page_one (Container COMP)        ← Panel for page_one
    └── (same internals as above)
```

### The Element Position System

Instead of showing X/Y sliders for every element simultaneously, the UI uses a clean dropdown approach:

1. Select a panel COMP and go to the **Element Position** parameter page.
2. Use the **Target Element** dropdown to select which element to transform.
3. Adjust **Position X**, **Position Y**, **Rotation** (degrees), and **Scale** (0.1–3.0).
4. Changes are saved to `content.json` and pushed live to the web page.

---

## 7. New Components: Usage Examples

### QR Code
```html
<div class="td-comp td-qr-code" data-td-component="qr-code" data-td-id="qr_1">
    <img data-td-id="qr_image_1" data-td-type="media"
         src="../../assets/qr-code.svg" alt="QR Code">
    <p data-td-id="qr_label_1" data-td-type="bodies">Scan for more info</p>
</div>
```
TD auto-discovers `qr_image_1` (media param) and `qr_label_1` (text param). Upload your SVG to `assets/`.

### Video Player
```html
<div class="td-comp td-video-player" data-td-component="video-player" data-td-id="demo_video">
    <video data-td-id="video_src_1" data-td-type="media"
           src="../../assets/demo.mp4" playsinline></video>
</div>
```
Custom controls are auto-generated. Global volume/mute is on the master COMP's **Media** page.

### Divider
```html
<div class="td-divider"><span data-td-id="section_label" data-td-type="bodies">Section</span></div>
<div class="td-divider td-divider--glow"></div>  <!-- Glowing line, no text -->
```

### Toast Notifications (from JS or TD)
```javascript
window.TDUI.showToast("Settings saved!", "success", 3000);
window.TDUI.showToast("Connection lost", "error", 0); // Persistent
```
TD can push toasts via WebSocket: `toast:success:Your message here`

---

## 8. Common Pitfalls & Cautions

### ⚠️ content.json Keys Must Match HTML
If you rename a `data-td-id` in HTML, you **must** update the corresponding key in `content.json`. Mismatched keys silently fail — the fallback text shows instead.

### ⚠️ Do Not Edit JSON While TD Is Running
The Python extensions read/write JSON files. If you edit `content.json` or `master.json` in a text editor while TouchDesigner is running, your changes may be overwritten. Always edit through TD's Custom Parameters.

### ⚠️ Schema Only Fires on Page Load
The `getSchema()` function runs once when the HTML page finishes loading. If you dynamically add components, call `window.TDUI.getSchema()` manually.

### ⚠️ Web Render TOP URL Must Use Forward Slashes
Always use forward slashes (`/`) in paths, even on Windows.

### ⚠️ Particle Background Performance
Keep particle count under 80 for smooth 60FPS. `connected: true` with >100 particles causes significant CPU usage.

### ⚠️ Hardcoded Colors Will Break Theming
Never use raw color values like `rgba(0, 161, 155, 0.3)`. Use the accent opacity utility variables:
```css
var(--td-accent-primary-10)  /* 10% opacity */
var(--td-accent-primary-20)  /* 20% opacity */
var(--td-accent-primary-30)  /* 30% opacity */
var(--td-accent-primary-50)  /* 50% opacity */
```

### Testing Locally
- **In TouchDesigner**: Works natively via the CEF renderer.
- **In Chrome**: Run `npx serve .` in the project root to avoid CORS issues with `fetch()`.
