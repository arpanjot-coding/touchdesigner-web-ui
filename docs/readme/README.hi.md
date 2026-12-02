# TouchDesigner Web UI

[अंग्रेज़ी और अन्य भाषाएँ](../../README.md)

TouchDesigner में कियोस्क, इंस्टॉलेशन और इंटरैक्टिव स्क्रीन के लिए HTML इंटरफ़ेस बनाएँ। पेज HTML, CSS और JSON में तैयार करें। बूटस्ट्रैप एक्सटेंशन नेटवर्क बनाता है, Web Render TOP पेज दिखाते हैं और स्थानीय WebSocket बटन इवेंट और पैरामीटर बदलाव भेजता है।

## त्वरित शुरुआत

1. रिपॉज़िटरी क्लोन या डाउनलोड करें और फ़ोल्डर संरचना बनाए रखें।
2. TouchDesigner में [TouchDesigner-Web-UI.toe](../../TouchDesigner-Web-UI.toe) खोलें और बूटस्ट्रैप COMP ढूँढें। मौजूदा प्रोजेक्ट में जोड़ने के लिए [सेटअप गाइड](../../SETUP_GUIDE.md) देखें।
3. **Settings → Project Path** में `core/`, `pages/` और `td_python/` वाला रिपॉज़िटरी फ़ोल्डर दें। पथ में `/` का इस्तेमाल करें।
4. **Build** दबाएँ और `transitions_out` में आउटपुट देखें। बटन आज़माने के लिए इंटरफ़ेस वाले Container COMP पर **Viewer Active** चालू करें और उसके व्यूअर में क्लिक करें।

[संचालन गाइड (अंग्रेज़ी)](../OPERATING_GUIDE.md) · [डैशबोर्ड ट्यूटोरियल (अंग्रेज़ी)](../DASHBOARD_GUIDE.md) · [TD WebUI Designer](../VISUAL_BUILDER_GUIDE.md)

नमूना `start_page`, `page_one` और `end_page` से होकर गुजरता है। एकीकरण के लिए Web Render TOP और Web Server DAT वाला TouchDesigner चाहिए। दिए गए सेटअप में API कुंजी की ज़रूरत नहीं है।

## प्रोजेक्ट को कस्टमाइज़ करें

लेआउट के लिए `pages/<name>/index.html` और उसकी CSS बदलें। टेक्स्ट, स्थान और अनुवाद के लिए `content.json` और साझा थीम व सेटिंग के लिए `core/master.json` संपादित करें। HTML में `data-td-id` का मान `content.json` की कुंजी से मेल खाना चाहिए। दोबारा इस्तेमाल होने वाले घटक `core/components/` में और एक्सटेंशन `td_python/` में हैं।

नया पेज जोड़ने के लिए `index.html` और `content.json` वाला फ़ोल्डर बनाएँ और **Rebuild** दबाएँ। प्रोजेक्ट सहेजें और अपना काम जनरेट किए गए ऑपरेटरों से बाहर रखें, क्योंकि **Rebuild** उन्हें बदलता है। नेविगेशन, इफ़ेक्ट, अनुवाद और एनालिटिक्स के लिए [डेवलपर गाइड](../../DEVELOPER_GUIDE.md) देखें।

## ब्राउज़र में प्रीव्यू

Python 3 इंस्टॉल होने पर यह कमांड रिपॉज़िटरी के मूल फ़ोल्डर से चलाएँ।

```sh
python -m http.server 8000 --bind 127.0.0.1
```

HTML और JSON का प्रीव्यू देखने के लिए `http://127.0.0.1:8000/pages/start_page/` खोलें। नेविगेशन, ट्रांज़िशन, पैरामीटर सिंक और CSV एनालिटिक्स TouchDesigner में जाँचें। WebSocket उसी मशीन पर इस्तेमाल के लिए है।

## फ़ीडबैक और लाइसेंस

[GitHub पर समस्या दर्ज करें](https://github.com/arpanjot-coding/touchdesigner-web-ui/issues) और अपना TouchDesigner बिल्ड, ऑपरेटिंग सिस्टम और समस्या दोहराने के चरण शामिल करें।

दिए गए [Inter](../../assets/fonts/Inter-OFL.txt) और [Orbitron](../../assets/fonts/Orbitron-OFL.txt) फ़ॉन्ट SIL Open Font License 1.1 के तहत वितरित किए गए हैं। प्रोजेक्ट कोड का फ़िलहाल कोई साझा लाइसेंस नहीं है।
