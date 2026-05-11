# TouchDesigner WEB PlugIn - "Hello World" Project Template
## STRICT DEVELOPER & LLM AGENT GUIDE

> [!WARNING]
> **PRIME DIRECTIVE FOR LLM AGENTS & DEVELOPERS:**
> Do **NOT** hardcode colors, font families, or font sizes into any CSS file. 
> You MUST use the `var(--td-...)` variables injected by the JSON architecture. 
> If you hardcode a hex color like `#FF0000` or a font size like `24px` directly into a `.css` file, you will permanently break TouchDesigner's ability to theme the UI dynamically.

This project is a modular "Hello World" boilerplate designed exclusively to be controlled via TouchDesigner's Web Render TOP. The golden rule of this architecture is **Strict Separation of Concerns**.

---

## 1. Separation of Concerns (JSON vs CSS)

To prevent messy, random values from destroying the dynamic template, you must strictly respect what each file is responsible for.

### 📄 The `.json` File (DATA & TOKENS)
The `content.json` file dictates *what* the UI looks like at a high level. It is the absolute source of truth. TouchDesigner edits this file.
- **Theme Variables**: Defines the 6 core colors (`textPrimary`, `accentPrimary`, etc.).
- **Typography Tokens**: Defines the exact font families and sizes.
- **Content**: The literal strings of text and paths to images/videos.
- **Animations**: Dynamic overrides for animation speeds or toggles.

### 🎨 The `.css` File (LAYOUT & SHAPES)
Local `.css` files (e.g., `start-style.css`) dictate *where* things go, but NEVER what color or font they are.
- **DO USE CSS FOR:** `display: grid`, `flexbox`, `padding`, `margin`, `border-radius`.
- **DO USE CSS FOR:** Defining complex `@keyframes` animations (e.g., a rotating circle).
- **NEVER USE CSS FOR:** `color: red;` or `font-size: 14px;`. You must use `color: var(--td-accent-primary);` and `font-size: var(--td-base-font-size);`.

---

## 2. Adding New Elements (The `data-td` System)

TouchDesigner cannot read standard HTML tags. It relies entirely on specific data attributes to map the UI to the JSON file.

If you add a new element to a page, you must follow this exact format:
```html
<h2 data-td-id="new_subtitle" data-td-type="headers">Fallback Text</h2>
```

1. **`data-td-id`**: Must perfectly match the key in `content.json` (e.g., `"new_subtitle": "My Text"`).
2. **`data-td-type`**: Must be one of `headers`, `bodies`, `buttons`, or `media`. The JS API uses this to group elements so TouchDesigner can build its custom UI panels.

---

## 3. The Animation Strategy ("Hello World" Example)

Pages often require animations (e.g., a spinning logo or a fading panel).

**How to animate correctly:**
1. Write the raw animation in your local CSS file:
```css
@keyframes spinLogo {
    from { transform: rotate(0deg); }
    to { transform: rotate(360deg); }
}

.my-logo {
    /* Use a CSS variable for the duration, with a fallback */
    animation: spinLogo var(--td-anim-spin-speed, 5s) linear infinite;
}
```

2. If you want TouchDesigner to be able to control that speed dynamically, leave the `"animations"` block empty by default, but you can override it in the `content.json`:
```json
"animations": {
    "spinSpeed": "2s"
}
```
*The `td-core-api.js` will automatically convert `"spinSpeed"` into `--td-anim-spin-speed` and inject it into the CSS.*

---

## 4. Expanding the Template

If an LLM or Developer is asked to "create a new page":
1. Duplicate an existing page folder (e.g., `pages/page_two/`).
2. Rename the local CSS file (e.g., `page_two-style.css`) and link it in the `<head>`.
3. Build the layout in CSS using Grid/Flexbox.
4. Style the layout using ONLY `var(--td-...)` color and typography tokens.
5. Add the `data-td-id` tracking to every text node and image.
6. Populate the local `content.json` with the default text values.
