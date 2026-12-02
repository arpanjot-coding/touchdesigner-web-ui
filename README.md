# TouchDesigner Web UI

Build HTML interfaces for TouchDesigner kiosks, installations, and interactive screens. Author pages in HTML, CSS, and JSON, then let the bootstrap extension build the TouchDesigner network. Web Render TOPs display your pages, and a local WebSocket connects button events and parameter updates.

## Read this in your language

**English** · [Español](docs/readme/README.es.md) · [Français](docs/readme/README.fr.md) · [Deutsch](docs/readme/README.de.md) · [Italiano](docs/readme/README.it.md) · [Português (Brasil)](docs/readme/README.pt-BR.md) · [Nederlands](docs/readme/README.nl.md)

[Polski](docs/readme/README.pl.md) · [Türkçe](docs/readme/README.tr.md) · [العربية](docs/readme/README.ar.md) · [हिन्दी](docs/readme/README.hi.md) · [ਪੰਜਾਬੀ](docs/readme/README.pa.md) · [বাংলা](docs/readme/README.bn.md)

[اردو](docs/readme/README.ur.md) · [简体中文](docs/readme/README.zh-Hans.md) · [日本語](docs/readme/README.ja.md) · [한국어](docs/readme/README.ko.md) · [Русский](docs/readme/README.ru.md) · [Українська](docs/readme/README.uk.md) · [Bahasa Indonesia](docs/readme/README.id.md)

## Quick start

1. Clone or download this repository, keeping the folders together.
2. Open [TouchDesigner-Web-UI.toe](TouchDesigner-Web-UI.toe) in TouchDesigner and find the bootstrap COMP. To add the framework to an existing project, follow the [Setup Guide](SETUP_GUIDE.md).
3. Set **Settings → Project Path** to the repository folder containing `core/`, `pages/`, and `td_python/`. Use forward slashes in the path.
4. Pulse **Build**, then preview the generated `transitions_out` TOP and try the button on the start page.

The sample flow runs from `start_page` through `page_one` to `end_page`. TouchDesigner with Web Render TOP and Web Server DAT is required for the integrated workflow. The stock setup requires no API keys.

## Customize your project

| To change | Edit |
| --- | --- |
| Page layout and styling | `pages/<name>/index.html` and its CSS |
| Copy, element positions, and translations | `pages/<name>/content.json` |
| Shared theme, cursor, or idle behavior | [core/master.json](core/master.json) |
| Reusable interface components | [core/components/](core/components/) |
| Network generation and TouchDesigner behavior | [td_python/](td_python/) |

Keep `data-td-id` values in your HTML aligned with the keys in `content.json`. To add a page, create its folder with `index.html` and `content.json`, then pulse **Rebuild**. Rebuild replaces generated operators. Save your project and keep custom work outside those operators before rebuilding. The [Developer Guide](DEVELOPER_GUIDE.md) covers navigation, custom effects, localization, and analytics.

## Preview in a browser

With Python 3 installed, run this command from the repository root.

```sh
python -m http.server 8000 --bind 127.0.0.1
```

Open `http://127.0.0.1:8000/pages/start_page/` to preview the HTML and JSON. Use TouchDesigner to test the full flow, including button routing, transitions, parameter sync, and CSV analytics. The WebSocket bridge is intended for use on the same machine.

## Feedback and credits

For bugs or suggestions, [open a GitHub issue](https://github.com/arpanjot-coding/touchdesigner-web-ui/issues). Include your TouchDesigner build, operating system, and steps to reproduce the problem.

The bundled [Inter](assets/fonts/Inter-OFL.txt) and [Orbitron](assets/fonts/Orbitron-OFL.txt) fonts are distributed under the SIL Open Font License 1.1. The project code currently has no repository-wide license.
