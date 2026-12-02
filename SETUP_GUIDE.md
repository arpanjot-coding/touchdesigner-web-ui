# Set up TouchDesigner Web UI

[README](README.md) · [Visual builder workflow](docs/VISUAL_BUILDER_GUIDE.md) · [Operate the Web UI](docs/OPERATING_GUIDE.md) · [Build a dashboard](docs/DASHBOARD_GUIDE.md)

Start with the supplied demo if this is your first time using the project. Use the manual setup when you want to add the Web UI to an existing `.toe`.

## Before you start

1. Install a desktop build of TouchDesigner with **Web Render TOP** and **Web Server DAT**. With the pointer over a network pane, press **Tab** to check that both operators are available. [TouchDesigner downloads](https://derivative.ca/download)
2. On the [GitHub repository](https://github.com/arpanjot-coding/touchdesigner-web-ui), click **Code → Download ZIP**. Extract the ZIP to a folder you can write to. If you use Git, clone the repository instead.
3. Open the extracted folder and make sure it contains `TouchDesigner-Web-UI.toe`, `core/`, `pages/`, and `td_python/` together. Keep your working copy in this folder or point TouchDesigner back to it using **Project Path**. The standard setup uses a local WebSocket on port `9980` and needs no API key.

## Option A with the demo project

1. In TouchDesigner, choose **File → Open**, select [TouchDesigner-Web-UI.toe](TouchDesigner-Web-UI.toe), and open it. Use **File → Save As** to make a working copy before rebuilding.
2. Open the main project network, usually `/project1`. Enter the Web UI container, typically `web_plugIn`, by selecting it and pressing **Enter** with the pointer over the network. Look for the bootstrap COMP inside. The manual setup below names it `WebUI_Bootstrap`. You can select the COMP and press **P** to open its parameters.
3. On the bootstrap COMP, click **Settings**. Set **Project Path** to the full path of the extracted folder that contains `core/`, `pages/`, and `td_python/`. Use forward slashes, for example `C:/Projects/touchdesigner-web-ui`. Leave off the `.toe` filename and the `pages/` suffix.
4. If the Bootstrap COMP has no generated sibling operators yet, click **Build**. If the project already contains a generated `web_UI` or `web_start_page` from a different folder, click **Rebuild** in your demo copy after setting the new path. Wait for **Settings → Status** to report success. If **Settings** is missing, pulse **Extensions → Re-Init Extensions** with the timeline playing.
5. Follow [Test the demo](#test-the-demo) below. If your copy does not contain a usable bootstrap COMP, use [the manual setup](#option-b-for-an-existing-project).

## Option B for an existing project

1. Save a working copy of your `.toe`. In its main network, press **Tab**, choose **COMP → Container**, and click to place it. Name it `web_plugIn`. The builder creates and owns named operators inside this container and can set the **Background TOP** of its parent. If the parent already has a background, note its value so you can restore it.
2. Select `web_plugIn` and press **Enter** to go inside. Press **Tab**, choose **COMP → Base**, place it, and name it `WebUI_Bootstrap`.
3. Enter `WebUI_Bootstrap`. Press **Tab**, choose **DAT → Text**, place it, and name the node `bootstrap_ext`. Right-click it, choose **Edit Contents…**, and paste the entire contents of [td_python/bootstrap_ext.py](td_python/bootstrap_ext.py). Save the DAT text and return to TouchDesigner.
4. Go back up one level, select `WebUI_Bootstrap`, and press **P**. Open **Extensions**. In the first extension row, enter the following expression in **Object**. Set **Name** to `WebUIBootstrapExt`, enable **Promote**, and pulse **Re-Init Extensions**. [Derivative’s extension parameter reference](https://docs.derivative.ca/COMP_Extensions_Page)

   ```python
   me.op('bootstrap_ext').module.WebUIBootstrapExt(me)
   ```

5. With the timeline playing, wait for the **Settings** tab to appear. Set **Project Path** to the folder from [Before you start](#before-you-start), then pulse **Build**.
6. Look for `web_UI`, `web_start_page`, `web_page_one`, `web_end_page`, `transitions`, `transitions_out`, and `analytics` beside the bootstrap COMP. The builder creates the Web Render TOPs, the shared Web Server DAT, and the pointer and keyboard routing.

## Test the demo

1. Inside `web_plugIn`, inspect the `transitions_out` TOP. Once the pages have loaded, it should show **INTERACTIVE SHOWCASE**. This TOP is the image output you can reference from the rest of your TouchDesigner network.
2. Go up one level to the network that contains `web_plugIn`. Enable **Viewer** on the Container COMP if its preview is hidden, then click the **Viewer Active** plus at the lower right of the node. Click inside the Container COMP’s viewer to interact. [Derivative’s Viewer Active guide](https://docs.derivative.ca/Viewer_Active)
3. If an idle overlay says **Touch to Begin**, click it to dismiss it. Click **START EXPLORING**, then **NEXT**, then **RESTART EXPERIENCE**. The expected flow is `start_page` → `page_one` → `end_page` → `start_page`. Select **transitions → Settings** to check **Active Page** after each click.
4. Verify parameter sync as well. Return to `start_page`, select `web_start_page` beside the bootstrap COMP, and open **Page Content**. Change **Title 1** temporarily and confirm the displayed heading updates. Restore the original text when you finish. This edit is saved to `pages/start_page/content.json`.

## Scan, build, and rebuild

Keep at least two pages enabled for the stock transition output and interactive viewer.

| Bootstrap control | What it does |
| --- | --- |
| **Settings → Scan Pages** | Discovers folders under `pages/` that contain `index.html` and repopulates **Pages**. A rescan resets the page list to its disk-derived defaults. |
| **Pages → Navigation Order** | Shows the order used for the build. Use the page toggles, **Select Page**, and **Move Up** or **Move Down** to prepare a build. |
| **Settings → Build** | Builds enabled pages and reuses many existing operators. Use it for the initial build. |
| **Settings → Rebuild** | Removes generated page, navigation, analytics, and input operators, scans from disk, and builds again. Save your project first and keep custom operators outside the generated components. Recheck page order and routing after the rebuild. |
| **Settings → Save Layout** | Records generated node positions for the next build or rebuild. |

Continue with the [operator and troubleshooting guide](docs/OPERATING_GUIDE.md) for display and connection checks, or [build your first dashboard](docs/DASHBOARD_GUIDE.md).
