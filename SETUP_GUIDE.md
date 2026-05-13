# TouchDesigner WebUI: Quick Setup Guide

Setting up your TouchDesigner network for the WebUI template is now completely automated! You only need to configure one "CEO" component, and it will build everything else for you.

## The 1-Minute Setup

### Step 1: Create the Bootstrapper
1. Open your TouchDesigner project.
2. In the root of your network, create a new **Base COMP**.
3. Name it **`webUI_Bootstrap`**.

### Step 2: Attach the Script
1. Go **inside** your new `webUI_Bootstrap` component.
2. Create a new **Text DAT** and name it `bootstrap_ext`.
3. Paste the code from `td_python/bootstrap_ext.py` into this Text DAT.
4. Go back up, select your `webUI_Bootstrap` component, and go to the **Customize** parameter page.
5. Under **Extensions**, set the following:
   - **Ext 1 Object**: `me.op('bootstrap_ext').module.WebUIBootstrapExt(me)`
   - **Ext 1 Name**: `WebUIBootstrapExt`
   - **Promote Ext 1**: `On`
6. Click **Re-init extensions** (or pulse the re-init button).

### Step 3: Build!
When you Re-Init the extensions, the Bootstrapper will automatically create a **Settings** tab with the following custom parameters:

- **Project Path (String):** The absolute path to your WEB Template folder (e.g., `C:/Users/sarpa/Desktop/WEB Template`). Use forward slashes!
- **Build (Pulse):** Generates the entire TouchDesigner network based on your scanned pages.
- **Rebuild (Pulse):** Safely destroys the existing network and builds it fresh from scratch.
- **Scan Pages (Pulse):** Scans the `/pages/` directory on your drive and updates the Page Manager without building the network.
- **Save Layout (Pulse):** Saves the current position of nodes in your network so they are restored perfectly upon Rebuild.
- **Status (String):** A read-only field that displays what the bootstrapper is currently doing (e.g., "Ready", "Processing", "Success", "Error").

1. Set the **`Project Path`** parameter.
2. Click the **`Build`** pulse button.

---

## What Just Happened?

The Bootstrapper scanned your `/pages/` directory and automatically created:

1. **`web_UI` (The Master)**: Global theme, cursor, scrollbar, transitions, backgrounds, attract loop, media, and language settings — all with auto-generated Custom Parameters.
2. **`web_{page_name}` (The Panels)**: A dedicated panel for each page with a Web Render TOP, mouse interaction CHOPs, and dynamic parameter pages (Page Content, Element Position, Page Animations).
3. **`transition_0` (Transition Chain)**: A ping-pong transition system connecting sequential page pairs. Handles page switching with animated transitions.
4. **`analytics` (Session Tracker)**: Records session times, page durations, and drop-off points. Exports to CSV in `{project}/analytical_data/`.
5. **`execute1` (Startup Script)**: Registers all panels with the master on project start.

## Network Layout

Use the **Save Layout** pulse on the Bootstrap component to persist your node positions. They are restored on every Build/Rebuild so your network stays organized.

## Adding New Pages

1. Create a new folder in `/pages/` with `index.html` and `content.json`.
2. Click the **`Rebuild`** pulse button on the Bootstrap component.

It will safely rebuild the network from scratch, incorporating your new page and extending the transition chain.

## Adding Translations

To enable multi-language for a page, add `translations` and `languages` to its `content.json`:

```json
{
    "content": { "title_1": "Welcome", "button_1": "Enter" },
    "translations": {
        "de": { "title_1": "Willkommen", "button_1": "Eintreten" }
    },
    "languages": ["en", "de"]
}
```

The language switcher appears automatically. Change the active language from the **Language** page on the `web_UI` master COMP.
