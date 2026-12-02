# TouchDesigner Web UI

[ਅੰਗਰੇਜ਼ੀ ਅਤੇ ਹੋਰ ਭਾਸ਼ਾਵਾਂ](../../README.md)

TouchDesigner ਵਿੱਚ ਕਿਓਸਕਾਂ, ਇੰਸਟਾਲੇਸ਼ਨਾਂ ਅਤੇ ਇੰਟਰਐਕਟਿਵ ਸਕ੍ਰੀਨਾਂ ਲਈ HTML ਇੰਟਰਫੇਸ ਬਣਾਓ। ਪੰਨੇ HTML, CSS ਅਤੇ JSON ਨਾਲ ਤਿਆਰ ਕਰੋ। ਬੂਟਸਟਰੈਪ ਐਕਸਟੈਂਸ਼ਨ ਨੈੱਟਵਰਕ ਬਣਾਉਂਦੀ ਹੈ, Web Render TOP ਪੰਨੇ ਦਿਖਾਉਂਦੇ ਹਨ ਅਤੇ ਲੋਕਲ WebSocket ਰਾਹੀਂ ਬਟਨ ਇਵੈਂਟ ਤੇ ਪੈਰਾਮੀਟਰ ਦੀਆਂ ਤਬਦੀਲੀਆਂ ਪਹੁੰਚਦੀਆਂ ਹਨ।

## ਛੇਤੀ ਸ਼ੁਰੂ ਕਰੋ

1. ਰਿਪੋਜ਼ਟਰੀ ਕਲੋਨ ਜਾਂ ਡਾਊਨਲੋਡ ਕਰੋ ਅਤੇ ਫੋਲਡਰ ਬਣਤਰ ਕਾਇਮ ਰੱਖੋ।
2. TouchDesigner ਵਿੱਚ [TouchDesigner-Web-UI.toe](../../TouchDesigner-Web-UI.toe) ਖੋਲ੍ਹੋ ਅਤੇ ਬੂਟਸਟਰੈਪ COMP ਲੱਭੋ। ਪਹਿਲਾਂ ਤੋਂ ਮੌਜੂਦ ਪ੍ਰੋਜੈਕਟ ਵਿੱਚ ਸ਼ਾਮਲ ਕਰਨ ਲਈ [ਸੈੱਟਅੱਪ ਗਾਈਡ](../../SETUP_GUIDE.md) ਵੇਖੋ।
3. **Settings → Project Path** ਵਿੱਚ `core/`, `pages/` ਅਤੇ `td_python/` ਵਾਲੇ ਰਿਪੋਜ਼ਟਰੀ ਫੋਲਡਰ ਦਾ ਪਾਥ ਦਿਓ। ਪਾਥ ਵਿੱਚ `/` ਵਰਤੋ।
4. **Build** ਦਬਾਓ ਅਤੇ `transitions_out` ਵਿੱਚ ਆਉਟਪੁੱਟ ਵੇਖੋ। ਬਟਨ ਅਜ਼ਮਾਉਣ ਲਈ ਇੰਟਰਫੇਸ ਵਾਲੇ Container COMP ’ਤੇ **Viewer Active** ਚਾਲੂ ਕਰੋ ਅਤੇ ਉਸ ਦੇ ਵਿਊਅਰ ਵਿੱਚ ਕਲਿੱਕ ਕਰੋ।

[ਵਰਤੋਂ ਗਾਈਡ (ਅੰਗਰੇਜ਼ੀ)](../OPERATING_GUIDE.md) · [ਡੈਸ਼ਬੋਰਡ ਟਿਊਟੋਰਿਅਲ (ਅੰਗਰੇਜ਼ੀ)](../DASHBOARD_GUIDE.md) · [TD WebUI Designer](../VISUAL_BUILDER_GUIDE.md)

ਨਮੂਨਾ `start_page`, `page_one` ਅਤੇ `end_page` ਵਿੱਚੋਂ ਲੰਘਦਾ ਹੈ। ਏਕੀਕਰਨ ਲਈ Web Render TOP ਅਤੇ Web Server DAT ਵਾਲਾ TouchDesigner ਚਾਹੀਦਾ ਹੈ। ਦਿੱਤੇ ਸੈੱਟਅੱਪ ਲਈ API ਕੁੰਜੀਆਂ ਦੀ ਲੋੜ ਨਹੀਂ।

## ਪ੍ਰੋਜੈਕਟ ਨੂੰ ਆਪਣੀ ਲੋੜ ਮੁਤਾਬਕ ਬਦਲੋ

ਲੇਆਉਟ ਲਈ `pages/<name>/index.html` ਅਤੇ ਉਸ ਦੀ CSS ਸੋਧੋ। ਟੈਕਸਟ, ਟਿਕਾਣਿਆਂ ਅਤੇ ਅਨੁਵਾਦਾਂ ਲਈ `content.json` ਅਤੇ ਸਾਂਝੀ ਥੀਮ ਤੇ ਸੈਟਿੰਗਾਂ ਲਈ `core/master.json` ਵਰਤੋ। HTML ਦੇ `data-td-id` ਮੁੱਲ `content.json` ਦੀਆਂ ਕੁੰਜੀਆਂ ਨਾਲ ਮੇਲ ਖਾਣੇ ਚਾਹੀਦੇ ਹਨ। ਮੁੜ ਵਰਤਣਯੋਗ ਕੰਪੋਨੈਂਟ `core/components/` ਵਿੱਚ ਅਤੇ ਐਕਸਟੈਂਸ਼ਨਾਂ `td_python/` ਵਿੱਚ ਹਨ।

ਨਵਾਂ ਪੰਨਾ ਜੋੜਨ ਲਈ `index.html` ਅਤੇ `content.json` ਵਾਲਾ ਫੋਲਡਰ ਬਣਾਓ ਅਤੇ **Rebuild** ਦਬਾਓ। ਪ੍ਰੋਜੈਕਟ ਸੰਭਾਲੋ ਅਤੇ ਆਪਣੇ ਬਦਲਾਅ ਆਪਣੇ-ਆਪ ਬਣੇ ਆਪਰੇਟਰਾਂ ਤੋਂ ਬਾਹਰ ਰੱਖੋ, ਕਿਉਂਕਿ **Rebuild** ਉਨ੍ਹਾਂ ਨੂੰ ਬਦਲ ਦਿੰਦਾ ਹੈ। ਨੈਵੀਗੇਸ਼ਨ, ਇਫੈਕਟਾਂ, ਅਨੁਵਾਦਾਂ ਅਤੇ ਵਿਸ਼ਲੇਸ਼ਣ ਲਈ [ਡਿਵੈਲਪਰ ਗਾਈਡ](../../DEVELOPER_GUIDE.md) ਵੇਖੋ।

## ਬ੍ਰਾਊਜ਼ਰ ਵਿੱਚ ਪ੍ਰੀਵਿਊ

ਜੇ Python 3 ਇੰਸਟਾਲ ਹੈ, ਤਾਂ ਰਿਪੋਜ਼ਟਰੀ ਦੇ ਮੁੱਖ ਫੋਲਡਰ ਤੋਂ ਇਹ ਕਮਾਂਡ ਚਲਾਓ।

```sh
python -m http.server 8000 --bind 127.0.0.1
```

HTML ਅਤੇ JSON ਦਾ ਪ੍ਰੀਵਿਊ ਵੇਖਣ ਲਈ `http://127.0.0.1:8000/pages/start_page/` ਖੋਲ੍ਹੋ। ਨੈਵੀਗੇਸ਼ਨ, ਪੰਨਿਆਂ ਦੇ ਬਦਲਾਅ, ਪੈਰਾਮੀਟਰ ਸਿੰਕ ਅਤੇ CSV ਵਿਸ਼ਲੇਸ਼ਣ TouchDesigner ਵਿੱਚ ਪਰਖੋ। WebSocket ਉਸੇ ਕੰਪਿਊਟਰ ’ਤੇ ਵਰਤਣ ਲਈ ਹੈ।

## ਫੀਡਬੈਕ ਅਤੇ ਲਾਇਸੈਂਸ

[GitHub ’ਤੇ ਸਮੱਸਿਆ ਦਰਜ ਕਰੋ](https://github.com/arpanjot-coding/touchdesigner-web-ui/issues) ਅਤੇ TouchDesigner ਦਾ ਬਿਲਡ, ਓਪਰੇਟਿੰਗ ਸਿਸਟਮ ਅਤੇ ਸਮੱਸਿਆ ਦੁਹਰਾਉਣ ਦੇ ਕਦਮ ਦੱਸੋ।

ਨਾਲ ਦਿੱਤੇ [Inter](../../assets/fonts/Inter-OFL.txt) ਅਤੇ [Orbitron](../../assets/fonts/Orbitron-OFL.txt) ਫੌਂਟ SIL Open Font License 1.1 ਅਧੀਨ ਵੰਡੇ ਜਾਂਦੇ ਹਨ। ਪ੍ਰੋਜੈਕਟ ਕੋਡ ਲਈ ਫ਼ਿਲਹਾਲ ਕੋਈ ਸਾਂਝਾ ਲਾਇਸੈਂਸ ਨਹੀਂ ਹੈ।
