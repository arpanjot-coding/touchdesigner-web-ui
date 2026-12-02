# Operate the Web UI in TouchDesigner

[Setup Guide](../SETUP_GUIDE.md) · [Build a dashboard](DASHBOARD_GUIDE.md) · [Developer Guide](../DEVELOPER_GUIDE.md)

Paths below are relative to the Web UI container, typically `/project1/web_plugIn`. Open it in the Network Editor to find the generated operators.

## Find the right controls

| Task | Select in TouchDesigner | Open |
| --- | --- | --- |
| Pick the pages and build order | `WebUI_Bootstrap` | **Settings → Scan Pages**, then **Pages** |
| Change shared colors or fonts | `web_UI` | **Theme Colors** or **Typography** |
| Change the cursor, background, or idle overlay | `web_UI` | **Cursor**, **Background**, or **Attract Loop** |
| Edit the content of one screen | `web_<page_name>` | **Page Content** |
| Move or resize a page element | `web_<page_name>` | **Element Position → Target Element**, then adjust its position, rotation, or scale |
| Route buttons or change transitions | `transitions` | **Page Manager**, **Navigation Buttons**, or **Settings** |
| See which page is live | `transitions` | **Settings → Active Page** |
| See the image output | `transitions_out` | TOP viewer |
| See session activity and exports | `analytics` | **Analytics** or **Export** |

**Try a live edit.** Open the start page in the Web UI container’s interactive viewer. Select `web_UI`, open **Theme Colors**, and change **Accent Primary**. The visible page should update. Select `web_start_page` and change **Page Content → Title 1** to verify a page-specific edit. Restore both values after testing. The theme change writes to `core/master.json`. The heading change writes to `pages/start_page/content.json`. To edit these files directly, close TouchDesigner first so its pending writes have finished.

## How the connection works

No WebSocket operators need to be wired by hand for a standard build. The bootstrap creates a Web Render TOP per page, gives it a local `file://` URL, and creates the shared Web Server DAT at `web_UI/ws_bridge`. The HTML opens `ws://127.0.0.1:9980` to send page schemas, button events, and input values. TouchDesigner calls JavaScript on the Web Render TOP to send content and theme changes back to the rendered page.

```mermaid
flowchart LR
    files["pages/ and core/"] --> render["Page Web Render TOP"]
    panel["Web UI Container COMP input"] --> render
    render -->|Schema and user events| bridge["web_UI/ws_bridge"]
    bridge --> controls["Page parameters and navigation"]
    controls -->|executeJavaScript| render
    render --> output["transitions_out TOP image"]
```

- To verify the bridge, enter `web_UI`, select `ws_bridge`, and check **Active**, **Local Address** `127.0.0.1`, and **Port** `9980` on the **Web Server** page. The **Callbacks DAT** should point to `ws_callbacks`. Keep the bridge on the same machine as TouchDesigner. [Derivative’s Web Server DAT reference](https://docs.derivative.ca/Web_Server_DAT)
- To verify a page’s browser, enter `web_<page_name>`, select `web_page_path`, and check the **URL**. It should end in `/pages/<page_name>/index.html` under the extracted project folder. The page normally reloads its JSON and reports its schema when you click **Reload Current Page**. [Derivative’s Web Render TOP reference](https://docs.derivative.ca/Web_Render_TOP)
- To verify a button, click it in the outer Container COMP’s active viewer and inspect `transitions/last_button_press`. The table shows the latest button ID, action, target, and source page. A plain browser preview can follow sample links by itself. A table update inside TouchDesigner verifies that the event reached the bridge.

## Choose navigation and idle behavior

1. To change which pages are included or their initial order, use the bootstrap COMP’s **Pages** tab. The first enabled page is the home page.
2. To change where a sequential button leads, select `transitions` and open **Page Manager**. Set the dropdown beside the source page to its next page. **Off** ends that path and hides `button_*` controls on that page. A `menu_*` button can still offer a route home.
3. To remap a named menu button, open **Navigation Buttons** on `transitions` and change its destination. This tab appears when a built page contains a `menu_*` button with a `page:<name>` action.
4. In **Settings**, choose a **Transition Type**, **Duration (sec)**, and **Easing**. For kiosk operation, set **Idle Timeout (sec)** and select **Go to Home Page** or **Play Attract Loop** under **On Idle Timeout**. Set the timeout to `0` while developing if you want the dashboard to stay on the current page.

## Show it on a display

1. Return to the root network and select the Window COMP you use for Perform Mode, usually `/perform`.
2. Set its **Window Operator** to the path of the interactive Container COMP, for example `/project1/web_plugIn`. Select the display and size for your kiosk. Use a Select TOP pointed at `transitions_out` elsewhere in a network when you only need the image.
3. Press **F1** to enter Perform Mode. Test a click in the window, then press **Esc** with the cursor over it to return to the editor. [Derivative’s Perform Mode guide](https://docs.derivative.ca/Perform_Mode)

## View the analytics dashboard

1. In `web_plugIn`, select `analytics` and open **Analytics**. Confirm **Enable Analytics** is on.
2. Enter `analytics` to find `analytics_dashboard`, a Table DAT showing the current session, page journey, and interaction counts. Click through the demo and inspect the table again.
3. On the `analytics` COMP, open **Export** and check **Export Path**. The bootstrap normally sets this to `analytical_data/` in the repository folder. Use a dedicated folder for these CSVs.
4. Test a completed session. In **transitions → Settings**, choose **Go to Home Page**, set **Idle Timeout (sec)** to a short nonzero value such as `10`, and set **Warning Duration (sec)** below it. Click into the demo, then stop interacting until it returns home. Look in the export folder for the daily `sessions_YYYY-MM-DD.csv` and `page_dwells_YYYY-MM-DD.csv`, plus `buttons_YYYY-MM-DD.csv` when a button press was recorded. Restore the previous idle settings after testing.

The analytics Table DAT is an operator view inside TouchDesigner. For an HTML dashboard displayed in your installation, use the [dashboard tutorial](DASHBOARD_GUIDE.md). Treat `analytical_data/` as local project data.

## Troubleshoot by symptom

| What you see | What to click or check |
| --- | --- |
| The bootstrap has no **Settings** tab | On its **Extensions** page, confirm the object expression refers to the Text DAT named `bootstrap_ext`. Pulse **Re-Init Extensions** with the timeline playing. Check **Dialogs → Textport** for Python errors. |
| **Status** says no pages were found | Set **Project Path** to the writable folder containing `pages/`, then click **Scan Pages**. Each page needs its own subfolder and an `index.html`. Keep `content.json` beside the HTML. |
| The output is blank or shows an old copy | Inspect `transitions → Settings → Active Page` and that page’s `web_page_path` TOP. Verify its **URL** and reload it. If the generated URLs still point to a previous installation, save the project and rebuild with the correct **Project Path**. |
| You see the image but clicks do nothing | Use the outer Container COMP’s **Viewer Active** or its Perform window. Check whether `out_touch` reports changing coordinates and a `select` signal. If it does, check whether `transitions/last_button_press` updates. |
| The page loads but **Page Content** is missing | Confirm `ws_bridge` is active on `127.0.0.1:9980`. Close any other instance of the demo that is using the same port. Reload the page and check **Dialogs → Textport** for **Schema received** or a WebSocket error. |
| One text value stays at the fallback | Check that the element has a unique `data-td-id`, a supported `data-td-type`, and a matching key inside `content` in `content.json`. Reload the Web Render TOP after editing files. |
| A button is missing on the final page | **Page Manager → Off** hides `button_*` controls. Use a `menu_*` button with an explicit target for a restart or home button. |
| There is no CSV yet | Confirm analytics is enabled, **Export Path** is writable, and a session has ended. A session writes its CSVs when idle timeout ends it. Check the Textport for export errors. |
