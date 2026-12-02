# TouchDesigner Web UI

[English en andere talen](../../README.md)

Bouw HTML-interfaces voor kiosken, installaties en interactieve schermen in TouchDesigner. Maak pagina’s met HTML, CSS en JSON. De bootstrap-extensie bouwt het netwerk, Web Render TOPs tonen de pagina’s en een lokale WebSocket stuurt knopgebeurtenissen en parameterwijzigingen door.

## Snel aan de slag

1. Kloon of download de repository en behoud de mapstructuur.
2. Open [TouchDesigner-Web-UI.toe](../../TouchDesigner-Web-UI.toe) in TouchDesigner en zoek de bootstrap-COMP. Volg de [Installatiehandleiding](../../SETUP_GUIDE.md) als je de interface aan een bestaand project wilt toevoegen.
3. Wijs bij **Settings → Project Path** naar de map met `core/`, `pages/` en `td_python/`. Gebruik schuine strepen `/` in het pad.
4. Klik op **Build** en controleer het beeld in `transitions_out`. Schakel **Viewer Active** in voor de omringende Container COMP en klik in de viewer om de knoppen te testen.

[Bedieningshandleiding (Engels)](../OPERATING_GUIDE.md) · [Dashboardtutorial (Engels)](../DASHBOARD_GUIDE.md) · [TD WebUI Designer](../VISUAL_BUILDER_GUIDE.md)

Het voorbeeld doorloopt `start_page`, `page_one` en `end_page`. Voor de integratie heb je TouchDesigner met Web Render TOP en Web Server DAT nodig. De meegeleverde configuratie gebruikt geen API-sleutels.

## Het project aanpassen

Gebruik `pages/<name>/index.html` en de bijbehorende CSS voor de indeling, `content.json` voor teksten, posities en vertalingen, en `core/master.json` voor het thema en de gedeelde instellingen. De `data-td-id`-waarden in de HTML moeten overeenkomen met de sleutels in `content.json`. Herbruikbare componenten staan in `core/components/` en extensies in `td_python/`.

Maak voor een nieuwe pagina een map met `index.html` en `content.json` en klik op **Rebuild**. Sla het project op en bewaar eigen werk buiten de gegenereerde operators, die door **Rebuild** worden vervangen. De [Ontwikkelaarshandleiding](../../DEVELOPER_GUIDE.md) beschrijft navigatie, effecten, vertalingen en analyses.

## Voorbeeld in de browser

Voer met Python 3 geïnstalleerd deze opdracht uit vanuit de hoofdmap van de repository.

```sh
python -m http.server 8000 --bind 127.0.0.1
```

Open `http://127.0.0.1:8000/pages/start_page/` om de HTML en JSON te bekijken. Test navigatie, overgangen, parametersynchronisatie en CSV-analyses in TouchDesigner. De WebSocket is bedoeld voor gebruik op dezelfde computer.

## Feedback en licenties

[Maak een issue aan op GitHub](https://github.com/arpanjot-coding/touchdesigner-web-ui/issues) met je TouchDesigner-build, besturingssysteem en de stappen om het probleem te reproduceren.

De lettertypen [Inter](../../assets/fonts/Inter-OFL.txt) en [Orbitron](../../assets/fonts/Orbitron-OFL.txt) vallen onder de SIL Open Font License 1.1. De projectcode heeft momenteel geen algemene licentie.
