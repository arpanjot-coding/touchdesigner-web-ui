# TouchDesigner Web UI

Build HTML interfaces for TouchDesigner kiosks, installations, and interactive displays. Write your pages in HTML, CSS, and JSON. The bootstrap extension creates the TouchDesigner network, including the page renderers and local WebSocket bridge.

![TD WebUI Designer canvas showing the page list, layers, and a selected stat counter](docs/images/designer/designer-canvas.png)

*TD WebUI Designer is the companion visual builder. See the [visual builder walkthrough and screenshot gallery](docs/VISUAL_BUILDER_GUIDE.md).*

| Visual feed settings | Data table and CSV |
| --- | --- |
| [![Visual feed properties open on the canvas](docs/images/designer/visual-feed-settings.png)](docs/VISUAL_BUILDER_GUIDE.md#try-a-visual-feed-and-a-data-table) | [![Data table with a CSV preview and editing controls](docs/images/designer/csv-table-settings.png)](docs/VISUAL_BUILDER_GUIDE.md#try-a-visual-feed-and-a-data-table) |

## Start here

| What you want to do | Guide |
| --- | --- |
| Download the demo, connect it, and test your first click | [Setup Guide](SETUP_GUIDE.md) |
| Design visually, compile, and open the project in TouchDesigner | [Visual Builder Guide](docs/VISUAL_BUILDER_GUIDE.md) |
| Add the Web UI to an existing `.toe` | [Manual setup](SETUP_GUIDE.md#option-b-for-an-existing-project) |
| Change content, route buttons, open a Perform window, or export analytics | [Operating Guide](docs/OPERATING_GUIDE.md) |
| Build a web dashboard with live TouchDesigner data and an input field | [Dashboard Guide](docs/DASHBOARD_GUIDE.md) |
| Develop components, translations, and custom effects | [Developer Guide](DEVELOPER_GUIDE.md) |

## Read this in your language

**English** · [Español](docs/readme/README.es.md) · [Français](docs/readme/README.fr.md) · [Deutsch](docs/readme/README.de.md) · [Italiano](docs/readme/README.it.md) · [Português (Brasil)](docs/readme/README.pt-BR.md) · [Nederlands](docs/readme/README.nl.md)

[Polski](docs/readme/README.pl.md) · [Türkçe](docs/readme/README.tr.md) · [العربية](docs/readme/README.ar.md) · [हिन्दी](docs/readme/README.hi.md) · [ਪੰਜਾਬੀ](docs/readme/README.pa.md) · [বাংলা](docs/readme/README.bn.md)

[اردو](docs/readme/README.ur.md) · [简体中文](docs/readme/README.zh-Hans.md) · [日本語](docs/readme/README.ja.md) · [한국어](docs/readme/README.ko.md) · [Русский](docs/readme/README.ru.md) · [Українська](docs/readme/README.uk.md) · [Bahasa Indonesia](docs/readme/README.id.md)

## Quick start

1. Click **Code → Download ZIP** on GitHub or clone the repository. Extract the ZIP before opening the project.
2. Open [TouchDesigner-Web-UI.toe](TouchDesigner-Web-UI.toe) in TouchDesigner. Find the bootstrap COMP inside the Web UI container.
3. Set **Settings → Project Path** to the local folder containing `core/`, `pages/`, and `td_python/`. Use forward slashes. Click **Build**, or follow the [setup guide](SETUP_GUIDE.md#option-a-with-the-demo-project) if the demo already contains generated operators from a previous path.
4. Inspect `transitions_out` for the rendered image. To click buttons, enable **Viewer Active** on the enclosing Container COMP and use its viewer.

Try **START EXPLORING → NEXT → RESTART EXPERIENCE**. The integrated demo uses Web Render TOP and Web Server DAT. It needs no API key.

## Preview in a regular browser

With Python 3 installed, close TouchDesigner and run this command from the repository root.

```sh
python -m http.server 8000 --bind 127.0.0.1
```

Open [the local start page](http://127.0.0.1:8000/pages/start_page/). You can inspect the HTML, JSON, and demo links in a regular browser. Use TouchDesigner to check parameter sync, WebSocket events, and analytics.

## Feedback and credits

For bugs or suggestions, [open a GitHub issue](https://github.com/arpanjot-coding/touchdesigner-web-ui/issues). Include your TouchDesigner build, operating system, and steps to reproduce the problem.

The bundled [Inter](assets/fonts/Inter-OFL.txt) and [Orbitron](assets/fonts/Orbitron-OFL.txt) fonts are distributed under the SIL Open Font License 1.1. The project code currently has no repository-wide license.
