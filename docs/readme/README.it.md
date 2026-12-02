# TouchDesigner Web UI

[English e altre lingue](../../README.md)

Crea interfacce HTML per chioschi, installazioni e schermi interattivi in TouchDesigner. Prepara le pagine con HTML, CSS e JSON. L’estensione di avvio genera la rete, i Web Render TOP mostrano le pagine e un WebSocket locale trasmette gli eventi dei pulsanti e gli aggiornamenti dei parametri.

## Avvio rapido

1. Clona o scarica il repository mantenendo la struttura delle cartelle.
2. Apri [TouchDesigner-Web-UI.toe](../../TouchDesigner-Web-UI.toe) in TouchDesigner e individua il COMP di avvio. Per integrarlo in un progetto esistente, consulta la [Guida alla configurazione](../../SETUP_GUIDE.md).
3. In **Settings → Project Path**, seleziona la cartella del repository che contiene `core/`, `pages/` e `td_python/`. Usa le barre `/` nel percorso.
4. Premi **Build** e controlla l’immagine in `transitions_out`. Per provare i pulsanti, abilita **Viewer Active** sul Container COMP che contiene l’interfaccia e fai clic nel suo viewer.

[Guida all’uso (inglese)](../OPERATING_GUIDE.md) · [Tutorial della dashboard (inglese)](../DASHBOARD_GUIDE.md) · [TD WebUI Designer](../VISUAL_BUILDER_GUIDE.md)

Il flusso di esempio passa da `start_page` a `page_one` e `end_page`. L’integrazione richiede TouchDesigner con Web Render TOP e Web Server DAT. La configurazione inclusa non richiede chiavi API.

## Personalizzazione

Modifica `pages/<name>/index.html` e il relativo CSS per il layout, `content.json` per testi, posizioni e traduzioni e `core/master.json` per il tema e le impostazioni condivise. I valori `data-td-id` nell’HTML devono corrispondere alle chiavi di `content.json`. I componenti riutilizzabili sono in `core/components/` e le estensioni in `td_python/`.

Per aggiungere una pagina, crea una cartella con `index.html` e `content.json`, poi premi **Rebuild**. Salva il progetto e tieni le personalizzazioni fuori dagli operatori generati, che **Rebuild** sostituisce. La [Guida per sviluppatori](../../DEVELOPER_GUIDE.md) illustra navigazione, effetti, traduzioni e analisi.

## Anteprima nel browser

Con Python 3 installato, esegui questo comando dalla cartella principale del repository.

```sh
python -m http.server 8000 --bind 127.0.0.1
```

Apri `http://127.0.0.1:8000/pages/start_page/` per vedere HTML e JSON. Usa TouchDesigner per provare navigazione, transizioni, sincronizzazione dei parametri e analisi in CSV. Il WebSocket è pensato per l’uso sullo stesso computer.

## Segnalazioni e crediti

[Apri una segnalazione su GitHub](https://github.com/arpanjot-coding/touchdesigner-web-ui/issues) indicando la build di TouchDesigner, il sistema operativo e i passaggi per riprodurre il problema.

I font [Inter](../../assets/fonts/Inter-OFL.txt) e [Orbitron](../../assets/fonts/Orbitron-OFL.txt) sono distribuiti con la SIL Open Font License 1.1. Il codice del progetto al momento non ha una licenza generale.
