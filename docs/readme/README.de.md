# TouchDesigner Web UI

[English und weitere Sprachen](../../README.md)

Gestalte HTML-Oberflächen für Kioske, Installationen und interaktive Displays in TouchDesigner. Erstelle Seiten mit HTML, CSS und JSON. Die Bootstrap-Erweiterung baut das Netzwerk, Web Render TOPs zeigen die Seiten an und ein lokaler WebSocket überträgt Schaltflächenereignisse und Parameteränderungen.

## Schnellstart

1. Klone das Repository oder lade es herunter. Behalte die Ordnerstruktur bei.
2. Öffne [TouchDesigner-Web-UI.toe](../../TouchDesigner-Web-UI.toe) in TouchDesigner und suche die Bootstrap-COMP. Für die Einbindung in ein vorhandenes Projekt siehe die [Einrichtungsanleitung](../../SETUP_GUIDE.md).
3. Trage unter **Settings → Project Path** den Repository-Ordner mit `core/`, `pages/` und `td_python/` ein. Verwende `/` als Pfadtrenner.
4. Klicke auf **Build** und prüfe das Bild in `transitions_out`. Aktiviere **Viewer Active** an der umgebenden Container COMP und klicke in deren Viewer, um die Schaltflächen zu testen.

[Bedienungsanleitung (Englisch)](../OPERATING_GUIDE.md) · [Dashboard-Anleitung (Englisch)](../DASHBOARD_GUIDE.md) · [TD WebUI Designer](../VISUAL_BUILDER_GUIDE.md)

Der Beispielablauf führt von `start_page` über `page_one` zu `end_page`. Die Integration benötigt TouchDesigner mit Web Render TOP und Web Server DAT. Die mitgelieferte Konfiguration benötigt keine API-Schlüssel.

## Projekt anpassen

Bearbeite `pages/<name>/index.html` und das zugehörige CSS für das Layout, `content.json` für Texte, Positionen und Übersetzungen sowie `core/master.json` für das Design und gemeinsame Einstellungen. Die HTML-Werte `data-td-id` müssen den Schlüsseln in `content.json` entsprechen. Wiederverwendbare Komponenten liegen in `core/components/`, Erweiterungen in `td_python/`.

Lege für eine neue Seite einen Ordner mit `index.html` und `content.json` an und klicke auf **Rebuild**. Speichere das Projekt vorher und halte eigene Arbeit außerhalb der erzeugten Operatoren, da **Rebuild** diese ersetzt. Das [Entwicklerhandbuch](../../DEVELOPER_GUIDE.md) erläutert Navigation, Effekte, Übersetzungen und Auswertungen.

## Vorschau im Browser

Führe mit installiertem Python 3 diesen Befehl im Stammordner des Repositorys aus.

```sh
python -m http.server 8000 --bind 127.0.0.1
```

Öffne `http://127.0.0.1:8000/pages/start_page/`, um HTML und JSON zu prüfen. Teste Navigation, Übergänge, Parametersynchronisierung und CSV-Auswertungen in TouchDesigner. Der WebSocket ist für die Verwendung auf demselben Rechner vorgesehen.

## Rückmeldungen und Lizenzen

[Erstelle ein GitHub-Issue](https://github.com/arpanjot-coding/touchdesigner-web-ui/issues) und nenne den TouchDesigner-Build, dein Betriebssystem und die Schritte zum Reproduzieren.

Die mitgelieferten Schriften [Inter](../../assets/fonts/Inter-OFL.txt) und [Orbitron](../../assets/fonts/Orbitron-OFL.txt) stehen unter der SIL Open Font License 1.1. Für den Projektcode gibt es derzeit keine übergreifende Lizenz.
