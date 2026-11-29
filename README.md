# online4tech-web-control

بلجن لأجهزة **Enigma2** (Python 3) يفتح لوحة تحكم على المتصفح عن طريق `http://IP-الرسيفر:9090`

An **Enigma2** plugin (Python 3) that opens a web control panel at `http://RECEIVER-IP:9090`.

## رفع الملفات على GitHub (مرة واحدة)

1. أنشئ ريبو جديد باسم **Online4Tech-WebPanel-c** على حساب `online4tech`، ويجب أن يكون **Public** (لو كان Private لن يعمل أمر التركيب ويعطي 404).
2. ارفع محتويات هذا المجلد كما هي (المجلدات والملفات) على الفرع `main`: `install.sh` و`README.md` و`build_ipk.sh` و`CONTROL/` و`Online4TechWebControl/` (يشمل `plugin.png`).
3. افتح الرابط التالي في المتصفح وتأكد أنه يعرض نص السكربت:
   `https://raw.githubusercontent.com/online4tech/Online4Tech-WebPanel-c/main/install.sh`

## التركيب على الرسيفر / Install

من الرسيفر (Telnet أو SSH) نفّذ سطرًا واحدًا، وهو يحمّل ملفات البلجن مباشرة من الريبو بدون ipk:

```
wget -qO- https://raw.githubusercontent.com/online4tech/Online4Tech-WebPanel-c/main/install.sh | sh
```

يعيد تشغيل الواجهة تلقائيًا، ثم افتح **Plugins > online4tech-web-control** واضغط **الأخضر**.
الرمز السري (PIN) يظهر على شاشة البلجن، وتدخل به من المتصفح.

تركيب بديل بالـ ipk: ارفع ملف `enigma2-plugin-extensions-online4tech-web-control_1.7_all.ipk` إلى `/tmp` ثم:

```
opkg install /tmp/enigma2-plugin-extensions-online4tech-web-control_1.7_all.ipk
```

## المميزات / Features

| القسم | الوظيفة |
|---|---|
| الرئيسية | المعالج، الرام، الفلاش، القرص، الحرارة، مدة التشغيل، IP |
| الأوامر | إعادة تشغيل الواجهة، ريبوت، إطفاء، تنظيف الرام و /tmp، تحديث الحزم |
| التثبيت | بحث وتثبيت وحذف حزم opkg، وتثبيت `.ipk` من رابط |
| الخدمات | تشغيل / إيقاف / إعادة softcam scripts وعرض العمليات |
| الملفات | تعديل ملفات الإعدادات مع نسخة `.bak` |
| الطرفية | تنفيذ أي أمر من المتصفح |

أزرار البلجن: الأخضر لفتح اللوحة، الأحمر لقفلها، الأصفر لتشغيل تلقائي مع الجهاز.

## الأمان / Security

- الدخول برمز PIN من 6 أرقام يُولَّد تلقائيًا (ملف `/etc/o4t_panel/pin`).
- قفل الدخول دقيقة بعد 5 محاولات خاطئة.
- لا تفتح البورت 9090 على الإنترنت (Port Forwarding)، استخدمه داخل الشبكة المنزلية فقط.

## الحذف / Uninstall

```
opkg remove enigma2-plugin-extensions-online4tech-web-control
rm -rf /usr/lib/enigma2/python/Plugins/Extensions/Online4TechWebControl /etc/o4t_panel
```

## هيكل المشروع / Structure

```
Online4Tech-WebPanel-c/
├── install.sh              # التركيب بسطر واحد
├── build_ipk.sh            # إعادة بناء الـ ipk
├── CONTROL/                # بيانات الحزمة
└── Online4TechWebControl/       # كود البلجن
    ├── plugin.py           # شاشة البلجن (فتح/قفل)
    ├── panel_server.py     # سيرفر الويب (بايثون فقط بدون مكتبات)
    └── index.html          # صفحة البانل
```

لو ظهرت رسالة نقص مكتبات بايثون:
`opkg install python3-netserver python3-json python3-shell`

## IPTV (XStreamity / XKlass)

من تبويب **IPTV** أضف اشتراكك (اسم + سيرفر + بورت + يوزر + باسورد، أو رابط جاهز) فيُكتب في ملف قوائم البلجن
`/etc/enigma2/xstreamity/playlists.txt` أو `/etc/enigma2/xklass/playlists.txt` مع نسخة `.bak`. بعدها حدّث القوائم من داخل البلجن.

## الإيمو وفحص الاشتراك / Emu and subscription check

- تبويب **الإيمو**: يعرض الإيمو الشغال والمتوقف، مع إعادة تشغيل، إيقاف، أو تبديل إيمو بآخر (يوقف الشغال ويشغّل المختار ويجعله الافتراضي).
- تبويب **IPTV**: زر **فحص الاشتراك** بجانب كل قائمة (Xtream Codes) يعرض الحالة وتاريخ الانتهاء والأيام المتبقية وعدد الاتصالات.

## إضافة IPTV الذكية / Smart IPTV add (v1.4)

الصق سطر الاشتراك **بأي صيغة** (رابط M3U، `get.php`، `سيرفر|يوزر|باسورد`، `Server/Username/Password`، `user:pass@host`) واضغط إضافة:

1. يتعرّف على السيرفر واليوزر والباسورد.
2. يفحص بلجنات IPTV الموجودة على الرسيفر (XStreamity / XKlass) ويضيف الاشتراك لكل بلجن مثبّت.
3. لو لا يوجد بلجن: ينشئ ملف القوائم لـ XStreamity ويقترح تثبيته (زر تثبيت بالمثبّت الرسمي).
4. اختياريًا يضيف القنوات لمفضلة الرسيفر في 3 باقات رئيسية: **LIVE / VOD / SERIES**، وبداخل كل باقة أقسام (باقات فرعية) حسب تصنيفات السيرفر.
   - المسلسلات تُحمَّل بعدد محدود (الافتراضي 30 مسلسلًا) لأن كل مسلسل يحتاج طلبًا مستقلًا من السيرفر.
   - روابط M3U العادية (بدون يوزر وباسورد) تُحوَّل مباشرة إلى باقات.
5. إعادة الإضافة لنفس الاسم تستبدل الباقات القديمة، وملف `bouquets.tv.o4t.bak` نسخة احتياطية قبل أول تعديل.

## الترقية من الاسم القديم / Upgrading from the old name

الاسم القديم للحزمة كان `online4techpanel`. أمر التركيب بسطر واحد (`install.sh`) يحذفه تلقائيًا.
لو ركّبت الـ ipk يدويًا، نفّذ أولًا:

```
opkg remove enigma2-plugin-extensions-online4techpanel
```

رمز الدخول (PIN) والإعدادات في `/etc/o4t_panel` تبقى كما هي.

## مكتبة الأوامر / Command library (v1.6)

تبويب **المكتبة**: قائمة جاهزة (أدوات، النظام، بلجنات، الشبكة) تختار منها وتثبّت بضغطة، ويظهر بجانب كل حزمة هل هي مثبّتة أم لا، مع عرض الأمر الذي سيُنفَّذ.
- القائمة الجاهزة في ملف `library.json` داخل مجلد البلجن، وتقدر تضيف عليها في الريبو.
- تقدر من الواجهة إضافة أوامرك الخاصة وتعديلها وحذفها (قسم **أوامري**)، وتُحفظ في `/etc/o4t_panel/library_user.json` ولا تضيع عند تحديث البلجن.
