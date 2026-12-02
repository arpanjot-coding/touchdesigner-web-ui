# TouchDesigner Web UI

[English e outros idiomas](../../README.md)

Crie interfaces HTML para quiosques, instalações e telas interativas no TouchDesigner. Use HTML, CSS e JSON para escrever as páginas. A extensão de inicialização gera a rede, os Web Render TOPs exibem as páginas e um WebSocket local transmite eventos dos botões e alterações nos parâmetros.

## Início rápido

1. Clone ou baixe o repositório e preserve a estrutura das pastas.
2. Abra [TouchDesigner-Web-UI.toe](../../TouchDesigner-Web-UI.toe) no TouchDesigner e localize o COMP de inicialização. Para usá-lo em um projeto existente, consulte o [Guia de configuração](../../SETUP_GUIDE.md).
3. Em **Settings → Project Path**, aponte para a pasta do repositório que contém `core/`, `pages/` e `td_python/`. Use barras `/` no caminho.
4. Clique em **Build** e confira a imagem em `transitions_out`. Para testar os botões, ative **Viewer Active** no Container COMP que contém a interface e clique no visualizador dele.

[Guia de operação (inglês)](../OPERATING_GUIDE.md) · [Tutorial do painel (inglês)](../DASHBOARD_GUIDE.md) · [TD WebUI Designer](../VISUAL_BUILDER_GUIDE.md)

O exemplo percorre `start_page`, `page_one` e `end_page`. A integração exige o TouchDesigner com Web Render TOP e Web Server DAT. A configuração incluída não exige chaves de API.

## Personalize o projeto

Edite `pages/<name>/index.html` e o CSS correspondente para mudar o layout, `content.json` para textos, posições e traduções, e `core/master.json` para o tema e as configurações compartilhadas. Os valores `data-td-id` no HTML devem corresponder às chaves de `content.json`. Os componentes reutilizáveis ficam em `core/components/` e as extensões em `td_python/`.

Para adicionar uma página, crie uma pasta com `index.html` e `content.json` e clique em **Rebuild**. Salve o projeto e mantenha as personalizações fora dos operadores gerados, pois **Rebuild** os substitui. Veja o [Guia de desenvolvimento](../../DEVELOPER_GUIDE.md) para detalhes sobre navegação, efeitos, traduções e métricas.

## Prévia no navegador

Com o Python 3 instalado, execute este comando na raiz do repositório.

```sh
python -m http.server 8000 --bind 127.0.0.1
```

Abra `http://127.0.0.1:8000/pages/start_page/` para conferir o HTML e o JSON. Use o TouchDesigner para testar a navegação, as transições, a sincronização dos parâmetros e as métricas em CSV. O WebSocket foi projetado para uso no mesmo computador.

## Comentários e créditos

[Abra uma issue no GitHub](https://github.com/arpanjot-coding/touchdesigner-web-ui/issues) e informe a versão do TouchDesigner, o sistema operacional e como reproduzir o problema.

As fontes [Inter](../../assets/fonts/Inter-OFL.txt) e [Orbitron](../../assets/fonts/Orbitron-OFL.txt) são distribuídas sob a SIL Open Font License 1.1. O código do projeto ainda não tem uma licença geral.
