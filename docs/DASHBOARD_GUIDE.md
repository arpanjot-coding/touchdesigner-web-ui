# Build an HTML dashboard for TouchDesigner

[Setup Guide](../SETUP_GUIDE.md) · [Operate the Web UI](OPERATING_GUIDE.md) · [Developer Guide](../DEVELOPER_GUIDE.md)

This walkthrough adds a dashboard page to the demo. You’ll open it from the start screen, change its heading in TouchDesigner, and display a number from a CHOP. You can also send a text input from the dashboard back to TouchDesigner. Use a working copy of the demo.

## 1. Create the dashboard page

Close TouchDesigner before editing the files. In the repository folder, create `pages/dashboard/` and add the following two files. The folder name `dashboard` becomes the page ID and the generated COMP is named `web_dashboard`.

### `pages/dashboard/index.html`

```html
<!doctype html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Installation Dashboard</title>
    <link rel="stylesheet" href="../../core/css/td-core-theme.css">
    <script src="../../core/js/td-backgrounds.js"></script>
    <script src="../../core/js/td-core-api.js"></script>
</head>
<body>
    <main class="td-container">
        <h1 data-td-id="title_1" data-td-type="headers">Installation Dashboard</h1>
        <section class="td-content-card" aria-label="Live metrics">
            <p data-td-id="label_1" data-td-type="bodies">Visitor count</p>
            <p class="td-stat-value" data-td-id="value_1" data-td-type="bodies">0</p>
            <label for="operator_note">Operator note</label>
            <input id="operator_note" type="text" data-td-id="operator_note" data-td-type="bodies">
        </section>
        <button type="button" class="td-btn"
                data-td-id="menu_home" data-td-type="buttons"
                data-td-action="page:start_page" onclick="window.TDUI.buttonPressed(this)">
            Back to start
        </button>
    </main>
</body>
</html>
```

### `pages/dashboard/content.json`

```json
{
    "content": {
        "title_1": "Installation Dashboard",
        "label_1": "Visitor count",
        "value_1": "0",
        "operator_note": "",
        "menu_home": "Back to start"
    }
}
```

Each `data-td-id` matches a key in `content.json`. A supported `data-td-type` tells the bootstrap which kind of parameter to generate. HTML and CSS define the layout. JSON provides the initial values.

## 2. Add a link from the start screen

1. Open `pages/start_page/index.html` in a text editor. Inside the existing hero section, add this button immediately after the **START EXPLORING** button’s closing `</button>` tag.
2. In `pages/start_page/content.json`, add an entry named `menu_dashboard` with the value `Open dashboard` inside the `content` object. Keep the JSON commas valid.

```html
<button type="button" class="td-btn"
        data-td-id="menu_dashboard" data-td-type="buttons"
        data-td-action="page:dashboard" onclick="window.TDUI.buttonPressed(this)">
    Open dashboard
</button>
```

The `menu_*` ID exposes the button on **transitions → Navigation Buttons**. Its `page:dashboard` action gives it an explicit target.

## 3. Build and test the two-way link

1. Reopen your TouchDesigner project. On the bootstrap COMP, confirm **Settings → Project Path**, then click **Rebuild**. Look for `web_dashboard` alongside `web_start_page` and `web_UI`.
2. If you want to keep the original tour button on the start screen, select **transitions → Page Manager** and set the `start_page` dropdown to `page_one`. Then click **Open dashboard** in the interactive Container COMP viewer. **Active Page** on `transitions` should read `dashboard`.
3. Select `web_dashboard` and open **Page Content**. Change **Title 1** from **Installation Dashboard** to **Live Dashboard**. The heading should change in the interactive viewer and the new text should be saved to `pages/dashboard/content.json`.
4. In the interactive viewer, type a short non-sensitive note in **Operator note**. Inside `web_dashboard`, open `button_event_data`. Look for `operator_note` with the `input` action and the new value. The input is also saved to `content.json`.
5. Click **Back to start** to confirm that the dashboard can route to the home page. Reopen it before testing a live number.

If **Page Content** does not appear, select `web_dashboard/web_page_path`, check that it is rendering the dashboard, and click **Reload Current Page** after confirming `web_UI/ws_bridge` is running.

## 4. Show a live TouchDesigner value

Start with a Constant CHOP so you can test the connection without external data. Keep your data operators beside the Web UI container. The bootstrap owns the contents of that container.

1. Go to the network containing `web_plugIn`, usually `/project1`. Press **Tab**, create a **Constant CHOP**, and name it `dashboard_count`. Set its first value to `0`.
2. In that same network, create a **CHOP Execute DAT**. Set **CHOP** to `dashboard_count`, leave **Channel** at `*`, turn **Active** and **Value Change** on, and turn the other event toggles off. [Derivative’s CHOP Execute DAT reference](https://docs.derivative.ca/CHOP_Execute_DAT)
3. Right-click the CHOP Execute DAT, choose **Edit Contents…**, replace its script with the code below, and save it. If your Container COMP has a different name, update `web_plugIn` in the path.
4. Keep the dashboard open and change the Constant CHOP value to `42`. The number in the browser-rendered card should update to `42`.

```python
import json


def onValueChange(channel, sampleIndex, val, prev):
    web_render = me.parent().op('web_plugIn/web_dashboard/web_page_path')
    if web_render is None:
        return

    payload = json.dumps({'value_1': str(round(val))})
    web_render.executeJavaScript(
        f'if (window.TDUI) window.TDUI.setContent({payload});'
    )
    return
```

The `value_1` key selects the number in the HTML. This callback pushes the display value without writing to `content.json`. After reloading the page, change the CHOP value again to send a fresh update. Once the constant works, point the DAT at the single channel you want to display. Reduce the update rate for a rapidly changing channel if the display needs fewer updates.

To put session counts or a page journey into your HTML, read the relevant values from `analytics/analytics_dashboard` and push them with `setContent` using the same pattern. The stock analytics dashboard is a Table DAT. See [View the analytics dashboard](OPERATING_GUIDE.md#view-the-analytics-dashboard) to check session recording and CSV export.

## Preview the page without TouchDesigner

With TouchDesigner closed, run this command from the repository root and open [the local dashboard preview](http://127.0.0.1:8000/pages/dashboard/).

```sh
python -m http.server 8000 --bind 127.0.0.1
```

Use the browser preview to check layout and the JSON-supplied text. Open the project in TouchDesigner to test the live CHOP value, input events, and routing controls.
