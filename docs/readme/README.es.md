# TouchDesigner Web UI

[English y otros idiomas](../../README.md)

Crea interfaces HTML para quioscos, instalaciones y pantallas interactivas en TouchDesigner. Prepara las páginas con HTML, CSS y JSON. La extensión de arranque genera la red, los Web Render TOP muestran las páginas y un WebSocket local comunica los eventos de los botones y los cambios de parámetros.

## Inicio rápido

1. Clona o descarga el repositorio y mantén las carpetas juntas.
2. Abre [TouchDesigner-Web-UI.toe](../../TouchDesigner-Web-UI.toe) en TouchDesigner y localiza el COMP de arranque. Para integrarlo en un proyecto existente, consulta la [Guía de instalación](../../SETUP_GUIDE.md).
3. En **Settings → Project Path**, selecciona la carpeta del repositorio que contiene `core/`, `pages/` y `td_python/`. Usa barras `/` en la ruta.
4. Pulsa **Build**. Usa `transitions_out` para ver la imagen. Para probar los botones, activa **Viewer Active** en el Container COMP que contiene la interfaz y haz clic en su visor.

[Guía de uso (inglés)](../OPERATING_GUIDE.md) · [Tutorial del panel (inglés)](../DASHBOARD_GUIDE.md) · [TD WebUI Designer](../VISUAL_BUILDER_GUIDE.md)

El recorrido de ejemplo pasa por `start_page`, `page_one` y `end_page`. La integración requiere TouchDesigner con Web Render TOP y Web Server DAT. La configuración incluida no requiere claves de API.

## Personaliza el proyecto

Edita `pages/<name>/index.html` y su CSS para cambiar el diseño. Usa `content.json` para los textos, las posiciones y las traducciones, y `core/master.json` para el tema y las opciones compartidas. Los valores `data-td-id` del HTML deben coincidir con las claves de `content.json`. Los componentes reutilizables están en `core/components/` y las extensiones en `td_python/`.

Para añadir una página, crea una carpeta con `index.html` y `content.json` y pulsa **Rebuild**. Guarda el proyecto y mantén tu trabajo personalizado fuera de los operadores generados, ya que **Rebuild** los reemplaza. Consulta la [Guía de desarrollo](../../DEVELOPER_GUIDE.md) para ver detalles sobre navegación, efectos, traducciones y analítica.

## Vista previa en el navegador

Con Python 3 instalado, ejecuta este comando desde la raíz del repositorio.

```sh
python -m http.server 8000 --bind 127.0.0.1
```

Abre `http://127.0.0.1:8000/pages/start_page/` para ver el HTML y el JSON. Usa TouchDesigner para probar la navegación, las transiciones, la sincronización de parámetros y la analítica en CSV. La conexión WebSocket está pensada para la misma máquina.

## Comentarios y créditos

[Abre una incidencia en GitHub](https://github.com/arpanjot-coding/touchdesigner-web-ui/issues) e indica la versión de TouchDesigner, el sistema operativo y los pasos para reproducir el problema.

Las fuentes [Inter](../../assets/fonts/Inter-OFL.txt) y [Orbitron](../../assets/fonts/Orbitron-OFL.txt) se distribuyen bajo la SIL Open Font License 1.1. El código del proyecto aún no tiene una licencia general.
