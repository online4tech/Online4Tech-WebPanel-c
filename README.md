# online4tech-web-control

بلجن لأجهزة **Enigma2** (Python 3) يفتح لوحة تحكم على المتصفح عن طريق `http://IP-الرسيفر:9090`

An **Enigma2** plugin (Python 3) that opens a web control panel at `http://RECEIVER-IP:9090`.

## التركيب السريع / Quick install

من الرسيفر (Telnet أو SSH) نفّذ سطرًا واحدًا:

```
wget -qO- https://raw.githubusercontent.com/online4tech/Online4Tech-WebPanel/main/install.sh | sh
```

أو يدويًا: ارفع ملف الـ `.ipk` إلى `/tmp` ثم:

```
opkg install /tmp/enigma2-plugin-extensions-online4tech-web-control_1.5_all.ipk
```

أعد تشغيل الواجهة، ثم افتح **Plugins > online4tech-web-control** واضغط **الأخضر**.
الرمز السري (PIN) يظهر على شاشة البلجن، وتدخل به من المتصفح.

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
rm -rf /etc/o4t_panel
```

## هيكل المشروع / Structure

```
Online4Tech-WebPanel/
├── install.sh              # التركيب بسطر واحد
├── enigma2-plugin-extensions-online4tech-web-control_1.5_all.ipk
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
