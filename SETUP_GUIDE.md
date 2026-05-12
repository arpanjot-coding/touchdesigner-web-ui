# TouchDesigner WebUI: Quick Setup Guide

Setting up your TouchDesigner network for the WebUI template is now completely automated! You only need to configure one "CEO" component, and it will build everything else for you.

## The 1-Minute Setup

### Step 1: Create the Bootstrapper
1. Open your TouchDesigner project.
2. In the root of your network, create a new **Container COMP**.
3. Name it **`WebUI_Bootstrap`**.

### Step 2: Attach the Script
1. Go **inside** your new `WebUI_Bootstrap` component.
2. Create a new **Text DAT** and name it `bootstrap_ext`.
3. Paste the code from `td_python/bootstrap_ext.py` into this Text DAT.
4. Go back up, select your `WebUI_Bootstrap` component, and go to the **Customize** parameter page.
5. Under **Extensions**, set the following:
   - **Ext 1 Object**: `me.op('bootstrap_ext').module.WebUIBootstrapExt(me)`
   - **Ext 1 Name**: `WebUIBootstrapExt`
   - **Promote Ext 1**: `On`
6. Re-init extensions or pulse the re-init button.

### Step 3: Add the Parameters
1. Right click the component and select **Customize Component...**
2. Add a new page called **`Settings`**.
3. Add the following parameters:
   - **`Projectpath`** (Type: `String`)
   - **`Build`** (Type: `Pulse`)
   - **`Rebuild`** (Type: `Pulse`)
   - **`Status`** (Type: `String`)

### Step 4: Build!
1. Set the **`Projectpath`** parameter to the absolute path of your WEB Template folder (e.g., `C:/Users/sarpa/Desktop/WEB Template`). Use forward slashes!
2. Click the **`Build`** pulse button.

---

## What Just Happened?

If you check your network, the Bootstrapper just acted as a project CEO. It scanned your `/pages/` directory and automatically created:

1. **`web_UI` (The Master)**: This component houses your global theme parameters, backgrounds, and the central WebSocket server.
2. **`web_{page_name}` (The Panels)**: For every folder it found in `/pages/`, it created a dedicated panel. Each panel comes fully wired with a Web Render TOP, mouse interaction CHOPs, and dynamic parameter pages.
3. **`execute1` (Startup Script)**: A script that runs every time TouchDesigner starts to register your panels with the master component.

## Adding New Pages Later

If you decide to duplicate a folder in `/pages/` to create a new page:
1. Make your new folder in `/pages/`.
2. Go back to your `WebUI_Bootstrap` component.
3. Click the **`Rebuild`** pulse button. 

It will safely delete the auto-generated network and rebuild it from scratch, instantly incorporating your new page.
