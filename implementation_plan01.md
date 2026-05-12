# خطة التنفيذ الشاملة — نظام الحضور الجامعي الذكي

## نظرة عامة

إعادة بناء وإصلاح نظام الحضور الجامعي (Python Flask + Tkinter + Arduino NodeMCU) لحل مشاكل قراءة RFID، إعادة تصميم الواجهات بثيم بنفسجي، إضافة دعم متعدد اللغات، وتحسين استيراد XLSX مع ربط الطلاب بالمواد.

---

## 🔴 المشاكل الحرجة المكتشفة

### 1. مشكلة قراءة RFID (السبب الجذري)

> [!CAUTION]
> **تم اكتشاف 3 أخطاء متشابكة تمنع قراءة البطاقات:**

#### الخطأ الأول: زر المسح غير موجود في واجهات الإضافة

- [student_management.py](file:///c:/Users/Abdalgani/Desktop/MyProject/ui/student_management.py) — حقل UID يعرض فقط `← الصق من Serial Monitor هنا` بدون زر مسح
- [doctor_management.py](file:///c:/Users/Abdalgani/Desktop/MyProject/ui/doctor_management.py) — نفس المشكلة: `← الصق من Serial`
- الكلاس `RFIDScanDialog` موجود في [rfid_scanner_dialog.py](file:///c:/Users/Abdalgani/Desktop/MyProject/ui/rfid_scanner_dialog.py) لكن **لا يتم استدعاؤه أبداً** من واجهات الإضافة!

#### الخطأ الثاني: `SERIAL_PORT = None` في config.py

```python
# config.py سطر 23
SERIAL_PORT = None  # ← دائماً None!
```

حتى لو أضفنا زر المسح، `RFIDScanDialog` سيعرض "لم يُحدَّد منفذ RFID" لأن المنفذ غير محدد افتراضياً.

#### الخطأ الثالث: عدم تطابق Device Token (سكانر القاعة)

من [scan_debug.log](file:///c:/Users/Abdalgani/Desktop/MyProject/data/scan_debug.log):
```
uid=80831655 device=DEVICE001 token=uoEKNvNhKhGlzX6GPZoLTCtMuv2xYHNO
  REJECTED: got=uoEKNvNhKhGlzX6GPZoLTCtMuv2xYHNO db=01
```

- الأردوينو يرسل `DEVICE_TOKEN "01"` (سطر 43 في scanner_hall.ino)
- لكن قاعدة البيانات تحتوي على توكن مولّد عشوائي `uoEKNvNhKhGlzX6GPZoLTCtMuv2xYHNO`
- دالة `generate_device_token()` تولّد 32 حرف عشوائي عند تسجيل الجهاز
- **النتيجة:** كل طلبات POST من NodeMCU مرفوضة بـ `unauthorized_device`

---

## المراحل والتغييرات المقترحة

---

### المرحلة 1: إصلاح مشاكل RFID (حرجة)

#### [MODIFY] [scanner_hall.ino](file:///c:/Users/Abdalgani/Desktop/MyProject/arduino/scanner_hall/scanner_hall.ino)
- تغيير `DEVICE_TOKEN` ليطابق التوكن المخزن في DB
- أو إضافة آلية لقراءة التوكن الصحيح من النظام وتحديثه

#### [MODIFY] [student_management.py](file:///c:/Users/Abdalgani/Desktop/MyProject/ui/student_management.py)
- إضافة زر `📡 مسح بطاقة RFID` بجانب حقل UID
- ربطه بـ `RFIDScanDialog` لملء الحقل تلقائياً
- إضافة طريقة بديلة: استقبال UID عبر HTTP من NodeMCU مباشرة

#### [MODIFY] [doctor_management.py](file:///c:/Users/Abdalgani/Desktop/MyProject/ui/doctor_management.py)
- نفس الإضافات: زر مسح RFID + ربط بـ `RFIDScanDialog`

#### [MODIFY] [rfid_scanner_dialog.py](file:///c:/Users/Abdalgani/Desktop/MyProject/ui/rfid_scanner_dialog.py)
- إضافة وضع HTTP Listener كبديل للسيريال
- إنشاء endpoint مؤقت `/api/scan/register` يستقبل UID من NodeMCU
- عرض UID المستلم في الحوار بدون حاجة لسيريال

#### [MODIFY] [config.py](file:///c:/Users/Abdalgani/Desktop/MyProject/config.py)
- إضافة `RFID_MODE = "http"` كخيار افتراضي بدل Serial
- الحفاظ على خيار Serial كبديل

#### [NEW] إضافة endpoint لتسجيل البطاقات في [scanner_routes.py](file:///c:/Users/Abdalgani/Desktop/MyProject/api/routes/scanner_routes.py)
- `POST /api/scan/register-card` — يستقبل UID من أي سكانر ويخزنه مؤقتاً
- `GET /api/scan/pending-card` — الواجهة تسحب آخر UID مسجل (polling)

#### [MODIFY] [scanner_hall.ino](file:///c:/Users/Abdalgani/Desktop/MyProject/arduino/scanner_hall/scanner_hall.ino)
- إضافة وضع "تسجيل بطاقة" يرسل UID لـ `/api/scan/register-card`
- أو إنشاء كود أردوينو مخصص لسكانر السكرتارية عبر WiFi

---

### المرحلة 2: إعادة بناء الواجهات بثيم بنفسجي

> [!IMPORTANT]
> الواجهة الحالية Tkinter بدون تنسيق. سيتم إنشاء نظام ثيم بنفسجي شامل.

#### [NEW] `ui/theme.py` — نظام الألوان البنفسجي
```python
COLORS = {
    "bg_dark":       "#1a0a2e",    # خلفية رئيسية داكنة
    "bg_medium":     "#2d1b4e",    # خلفية ثانوية
    "bg_light":      "#3d2b5a",    # خلفية البطاقات
    "bg_card":       "#4a3566",    # خلفية العناصر
    "primary":       "#8b5cf6",    # بنفسجي أساسي
    "primary_light": "#a78bfa",    # بنفسجي فاتح
    "primary_dark":  "#6d28d9",    # بنفسجي غامق
    "accent":        "#c084fc",    # لون التمييز
    "success":       "#4ade80",    # أخضر نجاح
    "error":         "#f87171",    # أحمر خطأ
    "warning":       "#fbbf24",    # أصفر تحذير
    "text_primary":  "#f3f0ff",    # نص أساسي
    "text_secondary":"#c4b5fd",    # نص ثانوي
    "text_muted":    "#8b7aaa",    # نص خافت
    "border":        "#5b3d8f",    # حدود
    "sidebar_bg":    "#150828",    # خلفية الشريط الجانبي
    "input_bg":      "#2a1a45",    # خلفية الحقول
}
```

#### [MODIFY] جميع ملفات UI — تطبيق الثيم البنفسجي:
| الملف | التغييرات |
|-------|-----------|
| `login_window.py` | خلفية متدرجة بنفسجية، حقول مظللة، زر دخول متوهج |
| `main_window.py` | شريط جانبي بنفسجي غامق، بطاقات إحصائيات بتدرجات، شريط حالة |
| `student_management.py` | نموذج بتصميم بطاقات، جدول بألوان بنفسجية متناوبة |
| `doctor_management.py` | نفس نمط التصميم |
| `course_management.py` | تبويبات بنفسجية، أزرار متدرجة |
| `hall_management.py` | تصميم موحد |
| `excel_import.py` | سجل العمليات بخلفية داكنة بنفسجية |
| `settings_window.py` | تصميم موحد |
| `attendance_report.py` | تصميم موحد |
| `alerts_panel.py` | تصميم موحد |
| `rfid_scanner_dialog.py` | تصميم موحد |

---

### المرحلة 3: دعم متعدد اللغات (i18n)

#### [NEW] `ui/i18n.py` — محرك الترجمة
- قاموس لكل لغة (عربي + إنجليزي + فرنسي مبدئياً)
- دالة `t("key")` تُرجع النص حسب اللغة الحالية
- حفظ اللغة المختارة في `config.py` أو ملف إعدادات

#### [NEW] `ui/locales/` — مجلد ملفات الترجمة
```
locales/
├── ar.json    # العربية (افتراضي)
├── en.json    # الإنجليزية
└── fr.json    # الفرنسية
```

#### [MODIFY] جميع ملفات UI
- استبدال كل النصوص المكتوبة مباشرة بـ `t("key")`
- مثال: `text="إضافة طالب"` → `text=t("add_student")`

#### [MODIFY] `main_window.py`
- إضافة قائمة "اللغة" في شريط القوائم
- تحديث الواجهة فوراً عند تغيير اللغة

---

### المرحلة 4: تحسين استيراد XLSX مع ربط طالب-مادة

#### [NEW] `data/seed_template.xlsx` — ملف XLSX أولي (Seeder)
ملف Excel بأوراق متعددة:

**ورقة Students:**
| academic_id | full_name | hashed_uid | branch_code |
|-------------|-----------|------------|-------------|
| 20230001 | أحمد محمد | A1B2C3D4 | CS |
| 20230002 | سارة علي | E5F6G7H8 | CS |
| 20230003 | خالد حسن | I9J0K1L2 | IT |

**ورقة Courses:**
| course_code | course_name | course_type | total_weeks | doctor_name |
|-------------|-------------|-------------|-------------|-------------|
| CS101 | مقدمة في علوم الحاسب | theory | 15 | د. أحمد |
| CS201 | هياكل البيانات | theory | 15 | د. محمد |
| IT101 | أساسيات تقنية المعلومات | practical | 15 | د. سارة |

**ورقة Enrollments (الجديدة):**
| academic_id | course_code |
|-------------|-------------|
| 20230001 | CS101 |
| 20230001 | CS201 |
| 20230002 | CS101 |
| 20230003 | IT101 |
| 20230003 | CS101 |

**ورقة Branches:**
| branch_code | branch_name |
|-------------|-------------|
| CS | هندسة البرمجيات |
| IT | تقنية المعلومات |

#### [MODIFY] [excel_handler.py](file:///c:/Users/Abdalgani/Desktop/MyProject/utils/excel_handler.py)
- إضافة `import_full_data(file_path, session)` — استيراد شامل:
  1. قراءة ورقة Branches وإنشاء الأقسام
  2. قراءة ورقة Courses وإنشاء المواد
  3. قراءة ورقة Students وإنشاء الطلاب مع ربط القسم
  4. قراءة ورقة Enrollments وإنشاء التسجيلات (ربط كل طالب بمواده)
- دعم استيراد ذكي: تحديث إذا موجود، إنشاء إذا جديد
- تقرير مفصل: كم طالب أُضيف، كم تسجيل تم ربطه

#### [MODIFY] [excel_import.py](file:///c:/Users/Abdalgani/Desktop/MyProject/ui/excel_import.py) (UI)
- إضافة خيار ثالث: "استيراد شامل (طلاب + مواد + تسجيلات)"
- عرض معاينة البيانات قبل الاستيراد
- شريط تقدم حقيقي بالنسبة المئوية
- سجل عمليات مفصل يوضح كل طالب وكل ربط تم

#### [MODIFY] [secretary_routes.py](file:///c:/Users/Abdalgani/Desktop/MyProject/api/routes/secretary_routes.py)
- إضافة endpoint `POST /api/import/full` للاستيراد الشامل
- تحديث `generate_sample_excel_template()` ليشمل الأوراق الجديدة

---

### المرحلة 5: إصلاحات إضافية مكتشفة

#### [MODIFY] [security_manager.py](file:///c:/Users/Abdalgani/Desktop/MyProject/security/security_manager.py)
- `verify_device_token()` تستخدم `hmac.compare_digest(token, stored_token)` مباشرة
- يجب أن يقارن الخام بالمخزن بشكل صحيح (حالياً يعمل لكن التوكن نفسه غير متطابق)

#### [MODIFY] [scanner_routes.py](file:///c:/Users/Abdalgani/Desktop/MyProject/api/routes/scanner_routes.py)
- إصلاح مشكلة إغلاق session مبكراً في `process_student_scan`
- إصلاح fallback لجلسات بدون schedule

#### [NEW] سكريبت `sync_device_token.py`
- أداة لمزامنة التوكن بين قاعدة البيانات وملف `device_token.txt`
- أو تحديث التوكن في DB ليطابق ما في Arduino

---

## أسئلة مفتوحة

> [!IMPORTANT]
> **1. أي سكانر تستخدم للسكرتارية؟**
> - هل هو نفس NodeMCU (عبر WiFi HTTP POST)؟
> - أم Arduino UNO/Nano منفصل (عبر USB Serial)؟
> - هذا يحدد طريقة إصلاح تدفق البيانات

> [!IMPORTANT]
> **2. التوكن الصحيح للجهاز:**
> - هل تريد تحديث كود Arduino ليستخدم التوكن المولّد `uoEKNvNhKhGlzX6GPZoLTCtMuv2xYHNO`؟
> - أم تريد تحديث قاعدة البيانات ليكون التوكن `01`؟
> - الخيار الأول أكثر أماناً

> [!IMPORTANT]
> **3. اللغات المطلوبة:**
> - عربي + إنجليزي فقط؟
> - أم تريد لغات إضافية (فرنسي، تركي)؟

---

## خطة التحقق

### اختبارات تلقائية
1. تشغيل `python main.py init` — التحقق من إنشاء DB بنجاح
2. تشغيل `python test_api.py` — اختبار endpoints
3. اختبار استيراد XLSX مع ملف seed_template.xlsx
4. اختبار تغيير اللغة في الواجهة

### اختبارات يدوية
1. مسح بطاقة RFID من واجهة إضافة طالب — التحقق من ظهور UID
2. إرسال POST من NodeMCU — التحقق من قبول التوكن
3. استيراد ملف Excel شامل — التحقق من ربط الطلاب بالمواد
4. التبديل بين العربية والإنجليزية

---

## ترتيب التنفيذ (الأولوية)

| # | المرحلة | الأولوية | الملفات المتأثرة |
|---|---------|----------|-----------------|
| 1 | إصلاح RFID + Token | 🔴 حرجة | scanner_hall.ino, config.py, student_management.py, doctor_management.py, rfid_scanner_dialog.py, scanner_routes.py |
| 2 | ثيم بنفسجي | 🟡 عالية | جميع ملفات ui/ + theme.py جديد |
| 3 | استيراد XLSX محسّن | 🟡 عالية | excel_handler.py, excel_import.py, secretary_routes.py, seed_template.xlsx |
| 4 | دعم متعدد اللغات | 🟢 متوسطة | i18n.py جديد + جميع ملفات UI |
| 5 | إصلاحات إضافية | 🟢 متوسطة | scanner_routes.py, security_manager.py |
