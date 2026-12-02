# TouchDesigner Web UI

[الإنجليزية واللغات الأخرى](../../README.md)

أنشئ واجهات HTML للأكشاك والتركيبات والشاشات التفاعلية في TouchDesigner. اكتب الصفحات باستخدام HTML وCSS وJSON. تتولى إضافة التهيئة إنشاء الشبكة، وتعرض وحدات Web Render TOP الصفحات، وتنقل وصلة WebSocket محلية أحداث الأزرار وتغييرات المعلمات.

## البدء السريع

1. استنسخ المستودع أو نزّله مع الحفاظ على بنية المجلدات.
2. افتح [TouchDesigner-Web-UI.toe](../../TouchDesigner-Web-UI.toe) في TouchDesigner وابحث عن مكوّن التهيئة COMP. لإضافته إلى مشروع قائم، اتبع [دليل الإعداد](../../SETUP_GUIDE.md).
3. في **Settings → Project Path**، عيّن مسار مجلد المستودع الذي يحتوي على `core/` و`pages/` و`td_python/`. استخدم `/` في المسار.
4. اضغط **Build** وافحص الصورة في `transitions_out`. لاختبار الأزرار، فعّل **Viewer Active** على مكوّن Container COMP الذي يحتوي على الواجهة، ثم انقر داخل عارضه.

[دليل التشغيل (بالإنجليزية)](../OPERATING_GUIDE.md) · [شرح إنشاء لوحة معلومات (بالإنجليزية)](../DASHBOARD_GUIDE.md) · [TD WebUI Designer](../VISUAL_BUILDER_GUIDE.md)

يمر المثال عبر `start_page` ثم `page_one` ثم `end_page`. يتطلب التكامل TouchDesigner مع Web Render TOP وWeb Server DAT. لا تحتاج الإعدادات المرفقة إلى مفاتيح API.

## تخصيص المشروع

عدّل `pages/<name>/index.html` وملف CSS الخاص به لتغيير التخطيط. استخدم `content.json` للنصوص والمواضع والترجمات، و`core/master.json` للمظهر والإعدادات المشتركة. طابق قيم `data-td-id` في HTML مع مفاتيح `content.json`. تجد المكوّنات القابلة لإعادة الاستخدام في `core/components/` والإضافات في `td_python/`.

لإضافة صفحة، أنشئ مجلدًا يتضمن `index.html` و`content.json` ثم اضغط **Rebuild**. احفظ المشروع وضع عملك المخصّص خارج الوحدات التي يتم إنشاؤها آليًا لأن **Rebuild** يستبدلها. يشرح [دليل المطوّر](../../DEVELOPER_GUIDE.md) التنقّل والمؤثرات والترجمات والتحليلات.

## المعاينة في المتصفح

بعد تثبيت Python 3، شغّل الأمر التالي من المجلد الجذر للمستودع.

```sh
python -m http.server 8000 --bind 127.0.0.1
```

افتح `http://127.0.0.1:8000/pages/start_page/` لمعاينة HTML وJSON. اختبر التنقّل والانتقالات ومزامنة المعلمات وتحليلات CSV داخل TouchDesigner. وصلة WebSocket مخصّصة للاستخدام على الجهاز نفسه.

## الملاحظات والتراخيص

[افتح بلاغًا على GitHub](https://github.com/arpanjot-coding/touchdesigner-web-ui/issues) وأرفق إصدار TouchDesigner ونظام التشغيل وخطوات إعادة ظهور المشكلة.

يُوزّع الخطّان [Inter](../../assets/fonts/Inter-OFL.txt) و[Orbitron](../../assets/fonts/Orbitron-OFL.txt) بموجب SIL Open Font License 1.1. لا يحتوي كود المشروع حاليًا على ترخيص عام.
