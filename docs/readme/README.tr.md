# TouchDesigner Web UI

[English ve diğer diller](../../README.md)

TouchDesigner’da kiosklar, enstalasyonlar ve etkileşimli ekranlar için HTML arayüzleri oluşturun. Sayfaları HTML, CSS ve JSON ile hazırlayın. Başlatma uzantısı ağı kurar, Web Render TOP’ları sayfaları gösterir ve yerel bir WebSocket düğme olaylarını ve parametre değişikliklerini iletir.

## Hızlı başlangıç

1. Depoyu klonlayın veya indirin ve klasör yapısını koruyun.
2. [TouchDesigner-Web-UI.toe](../../TouchDesigner-Web-UI.toe) dosyasını TouchDesigner’da açın ve başlatma COMP’unu bulun. Arayüzü mevcut bir projeye eklemek için [Kurulum kılavuzu](../../SETUP_GUIDE.md) belgesini izleyin.
3. **Settings → Project Path** alanına `core/`, `pages/` ve `td_python/` klasörlerini içeren depo dizinini yazın. Yolda `/` kullanın.
4. **Build** düğmesine basın ve görüntüyü `transitions_out` üzerinden kontrol edin. Düğmeleri denemek için arayüzü içeren Container COMP’ta **Viewer Active** seçeneğini etkinleştirin ve görüntüleyiciye tıklayın.

[Kullanım kılavuzu (İngilizce)](../OPERATING_GUIDE.md) · [Panel oluşturma kılavuzu (İngilizce)](../DASHBOARD_GUIDE.md) · [TD WebUI Designer](../VISUAL_BUILDER_GUIDE.md)

Örnek akış `start_page`, `page_one` ve `end_page` sayfalarından geçer. Entegrasyon için Web Render TOP ve Web Server DAT içeren TouchDesigner gerekir. Hazır yapılandırmada API anahtarı gerekmez.

## Projeyi özelleştirme

Düzen için `pages/<name>/index.html` dosyasını ve ilgili CSS’i, metin, konum ve çeviriler için `content.json` dosyasını, tema ve ortak ayarlar için `core/master.json` dosyasını düzenleyin. HTML’deki `data-td-id` değerleri `content.json` anahtarlarıyla eşleşmelidir. Yeniden kullanılabilir bileşenler `core/components/`, uzantılar `td_python/` içindedir.

Yeni bir sayfa için `index.html` ve `content.json` içeren bir klasör oluşturup **Rebuild** düğmesine basın. Projeyi kaydedin ve özel çalışmalarınızı oluşturulan operatörlerin dışında tutun. **Rebuild** bu operatörleri değiştirir. Gezinme, efektler, çeviriler ve analiz için [Geliştirici kılavuzu](../../DEVELOPER_GUIDE.md) belgesine bakın.

## Tarayıcıda önizleme

Python 3 yüklüyse depo kökünde bu komutu çalıştırın.

```sh
python -m http.server 8000 --bind 127.0.0.1
```

HTML ve JSON önizlemesi için `http://127.0.0.1:8000/pages/start_page/` adresini açın. Gezinmeyi, geçişleri, parametre eşitlemesini ve CSV analizini TouchDesigner’da test edin. WebSocket aynı bilgisayarda çalışmak üzere tasarlanmıştır.

## Geri bildirim ve lisanslar

[GitHub’da bir bildirim açın](https://github.com/arpanjot-coding/touchdesigner-web-ui/issues). TouchDesigner derlemesini, işletim sisteminizi ve sorunu tekrar oluşturma adımlarını ekleyin.

Paketle gelen [Inter](../../assets/fonts/Inter-OFL.txt) ve [Orbitron](../../assets/fonts/Orbitron-OFL.txt) yazı tipleri SIL Open Font License 1.1 ile dağıtılır. Proje kodunun şu anda genel bir lisansı yoktur.
