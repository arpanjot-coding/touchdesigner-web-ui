# Design visually and open the project in TouchDesigner

[README](../README.md) · [Set up the TouchDesigner project](../SETUP_GUIDE.md) · [Operate the Web UI](OPERATING_GUIDE.md)

These screenshots show **TD WebUI Designer**, the companion desktop app. The public TouchDesigner Web UI repository supplies the runtime and the standalone demo. Follow the steps here if you already have access to the visual builder. You can also [build a dashboard from HTML and JSON](DASHBOARD_GUIDE.md) with the public repository.

## 1. Open a project

1. In **Projects**, click **Open** on the demo card. For a new project, click **New Project**, enter a **Project Name**, click **Create Project**, and open the new card.
2. Select **Designer**. Click a page in **Pages** on the left, or click the **+** beside **Pages** to add one.

![TD WebUI Designer Projects screen showing the demo card, Open button, and New Project button](images/designer/project-dashboard.png)

## 2. Add and edit components

1. Use the toolbar above the canvas to add a component from **Content**, **Navigation**, **Media**, or **Data**. Select it on the canvas or in **Layers** to see its element ID and settings.
2. Adjust its size and position on the canvas. Open the component’s gear to edit its text, media, or style overrides. Use the canvas **Theme** control for shared styling.

![Designer canvas with Pages and Layers open, with a stat counter selected](images/designer/designer-canvas.png)

### Try a visual feed and a data table

- Select a **TD Visual Feed** to see its size, transform, and media settings. The sample preview is labeled **FEED SIM**. Check the actual TOP connection and image in TouchDesigner after opening the compiled project.
- Select a **Data Table**, open its settings, and click **Table Data → Load CSV** to populate it with a sample CSV. Check the visible column labels and rows before compiling.

![TD Visual Feed selected on the Live Project Feeds page, with the settings panel open](images/designer/visual-feed-settings.png)

![Data Table settings showing column headers and the Load CSV button](images/designer/csv-table-settings.png)

### Explore the Design Lab

If your builder is configured for AI features, open **Design Lab**. Start from your **Brief**, then use **Theme** to generate and review a palette, typography, and component previews.

![Design Lab theme generation showing the progress panel and palette output](images/designer/design-lab.png)

## 3. Compile and open in TouchDesigner

1. Click **Compile** in the upper-right toolbar, then click **Compile** in the confirmation dialog. Wait for **Compilation Successful** and check that the expected pages compiled.
2. Click **Open in TD** in the toolbar. If TouchDesigner does not open, click **Open Folder** in the compile results and open `TouchDesigner_Project_Launcher.toe` in the `compiled/` folder directly. Keep that project beside the generated `pages/`, `core/`, and `td_python/` folders.
3. In TouchDesigner, enter the `web_plugIn` Container COMP. Select the bootstrap Base COMP. If the network still needs building, check **Settings → Project Path** points to the `compiled/` folder, then pulse **Build**. Look for a success message and check the image in `transitions_out`.
4. Go back up to the network containing `web_plugIn` and enable **Viewer Active** on that container. Click a button in its viewer to test the flow. See the [Operating Guide](OPERATING_GUIDE.md) for which parameters to use after the project opens.

![Compiled project in TouchDesigner with the bootstrap Settings tab and a successful build status](images/designer/touchdesigner-network.png)
