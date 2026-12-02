# TouchDesigner Web UI

[انگریزی اور دیگر زبانیں](../../README.md)

TouchDesigner میں کیوسک، تنصیبات اور انٹرایکٹو اسکرینوں کے لیے HTML انٹرفیس بنائیں۔ صفحات HTML، CSS اور JSON میں تیار کریں۔ بوٹ اسٹریپ ایکسٹینشن نیٹ ورک بناتی ہے، Web Render TOP صفحات دکھاتے ہیں اور مقامی WebSocket بٹن کے واقعات اور پیرامیٹرز کی تبدیلیاں منتقل کرتا ہے۔

## فوری آغاز

1. ریپوزٹری کلون یا ڈاؤن لوڈ کریں اور فولڈرز کی ساخت برقرار رکھیں۔
2. TouchDesigner میں [TouchDesigner-Web-UI.toe](../../TouchDesigner-Web-UI.toe) کھولیں اور بوٹ اسٹریپ COMP تلاش کریں۔ موجودہ پروجیکٹ میں شامل کرنے کے لیے [سیٹ اپ گائیڈ](../../SETUP_GUIDE.md) دیکھیں۔
3. **Settings → Project Path** میں ریپوزٹری کا وہ فولڈر منتخب کریں جس میں `core/`، `pages/` اور `td_python/` ہیں۔ راستے میں `/` استعمال کریں۔
4. **Build** دبائیں اور `transitions_out` میں آؤٹ پٹ دیکھیں۔ بٹن آزمانے کے لیے انٹرفیس والے Container COMP پر **Viewer Active** فعال کریں اور اس کے ویوائر میں کلک کریں۔

[استعمال کی گائیڈ (انگریزی)](../OPERATING_GUIDE.md) · [ڈیش بورڈ ٹیوٹوریل (انگریزی)](../DASHBOARD_GUIDE.md) · [TD WebUI Designer](../VISUAL_BUILDER_GUIDE.md)

نمونہ `start_page`، `page_one` اور `end_page` سے گزرتا ہے۔ انضمام کے لیے Web Render TOP اور Web Server DAT والا TouchDesigner درکار ہے۔ فراہم کردہ سیٹ اپ کے لیے API کلید درکار نہیں۔

## پروجیکٹ میں تبدیلیاں

ترتیب کے لیے `pages/<name>/index.html` اور اس کی CSS میں ترمیم کریں۔ متن، مقامات اور تراجم کے لیے `content.json` اور تھیم اور مشترکہ ترتیبات کے لیے `core/master.json` استعمال کریں۔ HTML میں `data-td-id` کی قدریں `content.json` کی کلیدوں سے ملنی چاہییں۔ دوبارہ قابل استعمال اجزا `core/components/` میں اور ایکسٹینشنز `td_python/` میں ہیں۔

نیا صفحہ شامل کرنے کے لیے `index.html` اور `content.json` والا فولڈر بنائیں اور **Rebuild** دبائیں۔ پروجیکٹ محفوظ کریں اور اپنی ترامیم خودکار طور پر بننے والے آپریٹرز سے باہر رکھیں، کیونکہ **Rebuild** ان کو بدل دیتا ہے۔ نیویگیشن، ایفیکٹس، تراجم اور تجزیات کے لیے [ڈیولپر گائیڈ](../../DEVELOPER_GUIDE.md) دیکھیں۔

## براؤزر میں پیش منظر

اگر Python 3 نصب ہے تو یہ کمانڈ ریپوزٹری کے بنیادی فولڈر سے چلائیں۔

```sh
python -m http.server 8000 --bind 127.0.0.1
```

HTML اور JSON کا پیش منظر دیکھنے کے لیے `http://127.0.0.1:8000/pages/start_page/` کھولیں۔ نیویگیشن، ٹرانزیشن، پیرامیٹر ہم وقت سازی اور CSV تجزیات TouchDesigner میں آزمائیں۔ WebSocket اسی کمپیوٹر پر استعمال کے لیے ہے۔

## آرا اور لائسنس

[GitHub پر مسئلہ درج کریں](https://github.com/arpanjot-coding/touchdesigner-web-ui/issues) اور TouchDesigner کا بلڈ، آپریٹنگ سسٹم اور مسئلہ دوبارہ ظاہر کرنے کے مراحل لکھیں۔

شامل کردہ [Inter](../../assets/fonts/Inter-OFL.txt) اور [Orbitron](../../assets/fonts/Orbitron-OFL.txt) فونٹس SIL Open Font License 1.1 کے تحت تقسیم ہوتے ہیں۔ فی الحال پروجیکٹ کوڈ کا کوئی مجموعی لائسنس نہیں ہے۔
