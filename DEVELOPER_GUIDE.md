# TouchDesigner WEB Template Developer Guide
*Version 2.0 (Component Builder Edition)*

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
│   │   ├── td-core-api.js      # The JSON Loader and Bridge
│   │   ├── td-transitions.js   # 15 Page Transition effects
│   │   └── td-backgrounds.js   # 6 Background rendering types
│   ├── components/             # Pre-built Component Library (CSS/JS)
│   └── cursor/                 # Visual TouchDesigner cursor module
├── pages/
│   ├── start_page/             # Example page implementation
│   └── ...                     
└── td_python/                  # TouchDesigner backend logic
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
- `data-td-id`: The exact JSON key this element looks for. Must be unique per page.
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

### Transition System
```json
"transition": {
    "type": "fade",       // Options: fade, slide-left, zoom-in, flip-x, blur, wipe-up, glitch... (15 total)
    "duration": "0.4s",
    "easing": "ease-in-out"
}
```

### Background System
```json
"background": {
    "type": "animated-gradient",  // Options: solid, gradient, image, video, particles
    "config": {
        "colors": ["#050505", "#0a1628", "#050505"],
        "speed": "15s"
    }
}
```
*Note: A page's `content.json` can define its own `"background"` block to override the master.*

---

## 4. How to Create a New Page

1. Duplicate an existing folder in `pages/` (e.g., `start_page`).
2. Rename the folder.
3. Edit `index.html`. Add `td-comp` elements to the `.td-container`. Remember to link component scripts if using complex components (e.g., `<script src="../../core/components/td-stat-counter.js"></script>`).
4. Edit `content.json` so the keys match your `data-td-id` attributes.
5. In TouchDesigner, point your Web Render TOP to this folder.

### Testing Locally
Due to CORS security, `fetch()`ing JSON files via the `file://` protocol fails in modern browsers. 
- **In TouchDesigner**: It works fine natively.
- **In Chrome (Local)**: The `td-core-api.js` has a fallback `XMLHttpRequest` loader, but for best results, run `npx serve` in the project root.
