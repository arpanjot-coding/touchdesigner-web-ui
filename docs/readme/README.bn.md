# TouchDesigner Web UI

[ইংরেজি ও অন্যান্য ভাষা](../../README.md)

TouchDesigner-এ কিয়স্ক, ইনস্টলেশন ও ইন্টার‌্যাক্টিভ স্ক্রিনের জন্য HTML ইন্টারফেস তৈরি করুন। HTML, CSS ও JSON দিয়ে পেজ লিখুন। বুটস্ট্র্যাপ এক্সটেনশন নেটওয়ার্ক তৈরি করে, Web Render TOP পেজ দেখায় এবং স্থানীয় WebSocket বোতামের ইভেন্ট ও প্যারামিটারের পরিবর্তন আদানপ্রদান করে।

## দ্রুত শুরু

1. রিপোজিটরি ক্লোন বা ডাউনলোড করুন এবং ফোল্ডার বিন্যাস বজায় রাখুন।
2. TouchDesigner-এ [TouchDesigner-Web-UI.toe](../../TouchDesigner-Web-UI.toe) খুলে বুটস্ট্র্যাপ COMP খুঁজে নিন। বিদ্যমান প্রজেক্টে যোগ করতে [সেটআপ গাইড](../../SETUP_GUIDE.md) অনুসরণ করুন।
3. **Settings → Project Path**-এ `core/`, `pages/` ও `td_python/` যে ফোল্ডারে রয়েছে, সেই রিপোজিটরি ফোল্ডারের পাথ দিন। পাথে `/` ব্যবহার করুন।
4. **Build** চাপুন এবং `transitions_out`-এ আউটপুট দেখুন। বোতাম পরীক্ষা করতে ইন্টারফেসের Container COMP-এ **Viewer Active** চালু করে তার ভিউয়ারে ক্লিক করুন।

[ব্যবহার নির্দেশিকা (ইংরেজি)](../OPERATING_GUIDE.md) · [ড্যাশবোর্ড টিউটোরিয়াল (ইংরেজি)](../DASHBOARD_GUIDE.md) · [TD WebUI Designer](../VISUAL_BUILDER_GUIDE.md)

উদাহরণের ধাপগুলো হলো `start_page`, `page_one` ও `end_page`। ইন্টিগ্রেশনের জন্য Web Render TOP ও Web Server DAT-সহ TouchDesigner প্রয়োজন। দেওয়া সেটআপে কোনো API কী লাগে না।

## প্রজেক্ট কাস্টমাইজ করুন

লেআউটের জন্য `pages/<name>/index.html` ও এর CSS সম্পাদনা করুন। লেখা, অবস্থান ও অনুবাদের জন্য `content.json` এবং থিম ও সাধারণ সেটিংসের জন্য `core/master.json` ব্যবহার করুন। HTML-এর `data-td-id` মানগুলোকে `content.json`-এর কী-এর সঙ্গে মেলান। পুনর্ব্যবহারযোগ্য কম্পোনেন্ট `core/components/`-এ এবং এক্সটেনশন `td_python/`-এ আছে।

নতুন পেজ যোগ করতে `index.html` ও `content.json`-সহ একটি ফোল্ডার তৈরি করে **Rebuild** চাপুন। প্রজেক্ট সংরক্ষণ করুন এবং নিজের কাজ স্বয়ংক্রিয়ভাবে তৈরি অপারেটরগুলোর বাইরে রাখুন, কারণ **Rebuild** সেগুলো প্রতিস্থাপন করে। নেভিগেশন, ইফেক্ট, অনুবাদ ও অ্যানালিটিক্সের জন্য [ডেভেলপার গাইড](../../DEVELOPER_GUIDE.md) দেখুন।

## ব্রাউজারে প্রিভিউ

Python 3 ইনস্টল থাকলে রিপোজিটরির মূল ফোল্ডার থেকে এই কমান্ড চালান।

```sh
python -m http.server 8000 --bind 127.0.0.1
```

HTML ও JSON-এর প্রিভিউ দেখতে `http://127.0.0.1:8000/pages/start_page/` খুলুন। নেভিগেশন, ট্রানজিশন, প্যারামিটার সিঙ্ক এবং CSV অ্যানালিটিক্স TouchDesigner-এ পরীক্ষা করুন। WebSocket একই কম্পিউটারে ব্যবহারের জন্য।

## মতামত ও লাইসেন্স

[GitHub-এ সমস্যা জানান](https://github.com/arpanjot-coding/touchdesigner-web-ui/issues) এবং TouchDesigner বিল্ড, অপারেটিং সিস্টেম ও সমস্যাটি পুনরায় ঘটানোর ধাপ দিন।

দেওয়া [Inter](../../assets/fonts/Inter-OFL.txt) ও [Orbitron](../../assets/fonts/Orbitron-OFL.txt) ফন্ট SIL Open Font License 1.1-এর অধীনে বিতরণ করা হয়। প্রজেক্ট কোডের জন্য বর্তমানে কোনো সামগ্রিক লাইসেন্স নেই।
