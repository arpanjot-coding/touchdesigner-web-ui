# TouchDesigner Web UI

[English i inne języki](../../README.md)

Twórz interfejsy HTML do kiosków, instalacji i ekranów interaktywnych w TouchDesignerze. Przygotuj strony w HTML, CSS i JSON. Rozszerzenie startowe zbuduje sieć, operatory Web Render TOP wyświetlą strony, a lokalny WebSocket przekaże zdarzenia przycisków i zmiany parametrów.

## Szybki start

1. Sklonuj lub pobierz repozytorium i zachowaj strukturę katalogów.
2. Otwórz [TouchDesigner-Web-UI.toe](../../TouchDesigner-Web-UI.toe) w TouchDesignerze i odszukaj startowy COMP. Jeśli dodajesz interfejs do istniejącego projektu, skorzystaj z dokumentu [Instrukcja konfiguracji](../../SETUP_GUIDE.md).
3. W **Settings → Project Path** wskaż katalog repozytorium zawierający `core/`, `pages/` i `td_python/`. W ścieżce używaj ukośników `/`.
4. Kliknij **Build** i sprawdź obraz w `transitions_out`. Aby przetestować przyciski, włącz **Viewer Active** w nadrzędnym Container COMP i kliknij w jego podglądzie.

[Instrukcja obsługi (angielski)](../OPERATING_GUIDE.md) · [Samouczek tworzenia pulpitu (angielski)](../DASHBOARD_GUIDE.md) · [TD WebUI Designer](../VISUAL_BUILDER_GUIDE.md)

Przykład prowadzi przez `start_page`, `page_one` i `end_page`. Integracja wymaga TouchDesignera z Web Render TOP i Web Server DAT. Dołączona konfiguracja nie wymaga kluczy API.

## Dostosowanie projektu

Edytuj `pages/<name>/index.html` i powiązany CSS, aby zmienić układ. Użyj `content.json` do edycji tekstów, pozycji i tłumaczeń, a `core/master.json` do zmiany motywu i wspólnych ustawień. Wartości `data-td-id` w HTML muszą odpowiadać kluczom w `content.json`. Komponenty wielokrotnego użytku są w `core/components/`, a rozszerzenia w `td_python/`.

Utwórz folder nowej strony z `index.html` i `content.json`, po czym kliknij **Rebuild**. Zapisz projekt i trzymaj własne elementy poza wygenerowanymi operatorami, które **Rebuild** zastępuje. Dokument [Przewodnik dla programistów](../../DEVELOPER_GUIDE.md) opisuje nawigację, efekty, tłumaczenia i analitykę.

## Podgląd w przeglądarce

Po zainstalowaniu Pythona 3 uruchom to polecenie w katalogu głównym repozytorium.

```sh
python -m http.server 8000 --bind 127.0.0.1
```

Otwórz `http://127.0.0.1:8000/pages/start_page/`, aby obejrzeć HTML i JSON. Nawigację, przejścia, synchronizację parametrów i analitykę CSV testuj w TouchDesignerze. WebSocket jest przeznaczony do pracy na tym samym komputerze.

## Zgłoszenia i licencje

[Zgłoś problem na GitHubie](https://github.com/arpanjot-coding/touchdesigner-web-ui/issues) i podaj wersję TouchDesignera, system operacyjny oraz sposób odtworzenia problemu.

Dołączone fonty [Inter](../../assets/fonts/Inter-OFL.txt) i [Orbitron](../../assets/fonts/Orbitron-OFL.txt) są udostępniane na licencji SIL Open Font License 1.1. Kod projektu nie ma obecnie wspólnej licencji.
