# TouchDesigner Web UI

[English et autres langues](../../README.md)

Créez des interfaces HTML pour des bornes, des installations et des écrans interactifs dans TouchDesigner. Écrivez vos pages en HTML, CSS et JSON. L’extension d’amorçage construit le réseau, les Web Render TOP affichent les pages et un WebSocket local transmet les événements des boutons et les mises à jour de paramètres.

## Démarrage rapide

1. Clonez ou téléchargez le dépôt en conservant l’arborescence.
2. Ouvrez [TouchDesigner-Web-UI.toe](../../TouchDesigner-Web-UI.toe) dans TouchDesigner et repérez le COMP d’amorçage. Pour intégrer le système à un projet existant, suivez le [Guide d’installation](../../SETUP_GUIDE.md).
3. Dans **Settings → Project Path**, indiquez le dossier du dépôt contenant `core/`, `pages/` et `td_python/`. Utilisez des barres obliques `/` dans le chemin.
4. Cliquez sur **Build**. Vérifiez l’image dans `transitions_out`. Pour essayer les boutons, activez **Viewer Active** sur le Container COMP qui contient l’interface, puis cliquez dans sa vue.

[Guide d’utilisation (anglais)](../OPERATING_GUIDE.md) · [Tutoriel du tableau de bord (anglais)](../DASHBOARD_GUIDE.md) · [TD WebUI Designer](../VISUAL_BUILDER_GUIDE.md)

L’exemple parcourt `start_page`, `page_one` et `end_page`. L’intégration nécessite TouchDesigner avec Web Render TOP et Web Server DAT. La configuration fournie ne demande aucune clé d’API.

## Personnaliser le projet

Modifiez `pages/<name>/index.html` et son CSS pour la mise en page, `content.json` pour les textes, les positions et les traductions, puis `core/master.json` pour le thème et les réglages communs. Les valeurs `data-td-id` du HTML doivent correspondre aux clés de `content.json`. Les composants réutilisables se trouvent dans `core/components/` et les extensions dans `td_python/`.

Pour ajouter une page, créez un dossier avec `index.html` et `content.json`, puis cliquez sur **Rebuild**. Enregistrez le projet et placez vos créations en dehors des opérateurs générés, car **Rebuild** les remplace. Le [Guide de développement](../../DEVELOPER_GUIDE.md) détaille la navigation, les effets, les traductions et les statistiques.

## Aperçu dans un navigateur

Avec Python 3 installé, exécutez cette commande à la racine du dépôt.

```sh
python -m http.server 8000 --bind 127.0.0.1
```

Ouvrez `http://127.0.0.1:8000/pages/start_page/` pour prévisualiser le HTML et le JSON. Testez la navigation, les transitions, la synchronisation des paramètres et les statistiques CSV dans TouchDesigner. Le WebSocket est prévu pour une utilisation sur la même machine.

## Retours et crédits

[Ouvrez un ticket sur GitHub](https://github.com/arpanjot-coding/touchdesigner-web-ui/issues) en précisant votre version de TouchDesigner, votre système d’exploitation et les étapes de reproduction.

Les polices [Inter](../../assets/fonts/Inter-OFL.txt) et [Orbitron](../../assets/fonts/Orbitron-OFL.txt) sont distribuées sous licence SIL Open Font License 1.1. Le code du projet ne dispose pas encore d’une licence générale.
