# TouchDesigner Web UI Setup Guide

Use [TouchDesigner-Web-UI.toe](TouchDesigner-Web-UI.toe) to start from the supplied project, or add the bootstrap extension to your own project with the steps below. Keep the repository folders together.

## Add the bootstrap COMP

1. In your TouchDesigner project, create a **Container COMP** to hold the Web UI network. Use a dedicated container because the bootstrapper manages the operators it generates there.
2. Inside that container, create a **Base COMP** named `WebUI_Bootstrap`. Create a **Text DAT** called `bootstrap_ext` inside the Base COMP and copy in [td_python/bootstrap_ext.py](td_python/bootstrap_ext.py).
3. On the Base COMP, open the **Extensions** parameter page and set **Ext 1 Object** to `me.op('bootstrap_ext').module.WebUIBootstrapExt(me)`, **Ext 1 Name** to `WebUIBootstrapExt`, and **Promote Ext 1** to **On**. Pulse **Re-Init Extensions**.

## Build the network

1. On the bootstrap COMP, go to **Settings → Project Path** and enter the absolute path to the repository folder that contains `core/`, `pages/`, and `td_python/`. Use forward slashes.
2. Pulse **Build**. Check **Status**, then preview the generated `transitions_out` TOP inside the Web UI container. Try the start page button in an interactive viewer.
3. To adjust the initial page list, pulse **Scan Pages**, then set page order and enabled flags in the bootstrap COMP's **Page Manager** before you build. Scanning again refreshes the list from disk.

The bootstrapper creates `web_UI`, one `web_<page_name>` COMP per enabled page, a `transitions` COMP and its `transitions_out` preview, and an `analytics` COMP. The generated Web Server DAT, `web_UI/ws_bridge`, provides the local WebSocket bridge on port 9980. Session analytics can write CSV files to `analytical_data/`.

## Update or extend the project

- Put new pages in `pages/<name>/` with `index.html` and `content.json`. Match each editable HTML element's `data-td-id` to its JSON key.
- Pulse **Save Layout** to save generated node positions. Use **Rebuild** to regenerate from disk after changing the page set. Save the TouchDesigner project first and keep custom work outside generated operators that Rebuild replaces.
- To localize a page, add `languages` and `translations` entries to its `content.json`. Use the same keys as the default `content`. See the [Developer Guide](DEVELOPER_GUIDE.md) for the schema and examples.

If the page looks right but the controls do not respond, check that TouchDesigner is running and that `web_UI/ws_bridge` is active on port 9980. See [Derivative’s Web Server DAT documentation](https://docs.derivative.ca/Web_Server_DAT).
