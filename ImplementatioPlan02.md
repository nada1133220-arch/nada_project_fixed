# ImplementationPlan02 — توسعة نظام الحضور الذكي (AUST)

## Context (سبب التنفيذ)

النظام الحالي يدعم حضور RFID مع جلسات الدكاترة، لكن تنقصه عدة قطع لإكمال السيناريو المطلوب:

1. **Seeder شامل**: استيراد Excel/CSV الحالي يغطي 4 أوراق فقط (Branches, Courses, Students, Enrollments). تنقصه Doctors, Halls, Devices, Schedules — وبدونها لا يمكن تجهيز نظام جديد بضربة واحدة.
2. **ربط الطالب بمادة** من لوحة التحكم غير موجود في الواجهة الرسومية (متاح فقط عبر Excel).
3. **إعدادات قابلة للتعديل من السكرتيرة**: زمن الإغلاق التلقائي `t1` مدفون في `config.py` ولا يمكن تعديله من واجهة المستخدم.
4. **بروتوكول NodeMCU**: حقل `device_role` غير صريح في طلبات الـ scan، وإشارات JSON الحالية (`GREEN_LIGHT` / `RED_LIGHT_BUZZER`) لا تميّز بين فتح جلسة الدكتور وإغلاقها (نمط البزر يجب أن يختلف).

**القرارات المعتمدة من المستخدم:**
- إبقاء REST/HTTP (لا WebSocket).
- إبقاء الـ pins الحالية: D2=أخضر، D3=أحمر، D4=بزر.
- إبقاء الشرط: الدكتور يفتح الجلسة أولاً قبل حضور الطلاب.
- زمن `t1` كقيمة عامة واحدة في جدول `Settings` في قاعدة البيانات.

**الموجود مسبقاً (لا حاجة لإعادة بنائه):**
- ربط دكتور↔مادة: [ui/course_management.py:436](ui/course_management.py#L436) `_assign_doctor_dialog`
- ربط قاعة↔مادة (جدول الدوام): [ui/course_management.py:483](ui/course_management.py#L483) `_schedule_dialog`
- ربط بطاقة الدكتور من نود السكرتيرة: [ui/rfid_scanner_dialog.py](ui/rfid_scanner_dialog.py) + endpoint `/api/scan/register-card` في [api/routes/scanner_routes.py:159](api/routes/scanner_routes.py#L159)
- نمط "swipe الدكتور = فتح/إغلاق الجلسة": [api/routes/scanner_routes.py:190-226](api/routes/scanner_routes.py#L190-L226)

---

## القسم 1 — توسعة الـ Seeder (Excel)

### الملف: [utils/excel_handler.py](utils/excel_handler.py)

**إضافة أوراق جديدة لـ `import_full_data()`:**

| الورقة | الأعمدة | الإجراء |
|------|---------|---------|
| `Doctors` | `full_name`, `first_name`, `last_name`, `hashed_uid` (اختياري) | إنشاء/تحديث بـ`full_name`. الـ `hashed_uid` يُمرَّر عبر `hash_rfid_uid()` إذا قُدّم. |
| `Halls` | `hall_name`, `hall_type` | إنشاء/تحديث بـ`hall_name`. |
| `Devices` | `device_id`, `hall_name`, `device_token` (اختياري) | يربط `device_id` بـ`hall_id` (lookup بالاسم). توليد token تلقائي إذا غاب. |
| `Schedules` | `course_code`, `hall_name`, `day_of_week` (0-6), `start_time` (HH:MM), `end_time` | إدراج صف في جدول `Schedule` بعد lookup للمعرّفات. تجنّب التكرار. |

**تعديل `import_full_data()` ([utils/excel_handler.py:190](utils/excel_handler.py#L190)):**
- يُفعّل الأوراق بالترتيب: Branches → Halls → Doctors → Courses → Devices → Students → Enrollments → Schedules (مهم بسبب FK).
- يضيف `imported["doctors"]`, `imported["halls"]`, `imported["devices"]`, `imported["schedules"]` للنتيجة.

**تعديل `generate_sample_excel_template()` ([utils/excel_handler.py:324](utils/excel_handler.py#L324)):**
- إضافة الأوراق الأربع الجديدة مع بيانات نموذجية.
- إصلاح bug حالي: ورقة `Schedule` في القالب موجودة لكن `import_full_data` لا يقرؤها.

**استدعاء الواجهة:** [ui/excel_import.py](ui/excel_import.py) لا يحتاج تعديل (يستدعي `import_full_data` كما هو).

---

## القسم 2 — لوحة تحكم CRUD: ربط طالب بمادة

### الملف: [ui/student_management.py](ui/student_management.py)

**إضافة زر "📚 المواد" في نافذة الطلاب** بجانب أزرار التعديل/الحذف.

عند النقر يفتح حواراً جديداً `StudentCoursesDialog`:
- يعرض جدولاً بمواد الطالب الحالية (من `Enrollment`).
- زر "إضافة مادة" → `Combobox` بجميع المواد (بـ`course_code` + `course_name`) → عند الاختيار يضيف `Enrollment(student_id, course_id)`.
- زر "حذف" بجانب كل صف لفك التسجيل.
- استدعاء API الموجود: `POST /api/enrollments` و `DELETE /api/enrollments/<id>` من [api/routes/management_routes.py](api/routes/management_routes.py) — تحقّق من وجودهما أولاً وإن لم يوجدا، أضفهما (CRUD enrollment route).

### الملف: [ui/course_management.py](ui/course_management.py)

**إضافة زر "👥 طلاب المادة" في نافذة المواد** يفتح `CourseStudentsDialog`:
- يعرض كل الطلاب المسجلين في المادة + جدول الدوام (متى وأين).
- مفيد للتحقق قبل المحاضرة.

**استخدام API موجود:** الـ enrollments و schedules متاحة في [api/routes/management_routes.py](api/routes/management_routes.py).

---

## القسم 3 — تعديل بروتوكول NodeMCU

### الملف: [api/routes/scanner_routes.py](api/routes/scanner_routes.py)

**1. قبول حقل `device_role` (اختياري) في body/query لطلبات `/api/scan` و `/api/scan/register-card`:**
- القيم: `"HALL"` أو `"SECRETARY"`.
- يُسجَّل في `data/scan_debug.log` للتتبّع.
- إن غاب، يُستنتج من الـ `device_id` (السكرتيرة لها `device_id="SECRETARY"`).

**2. توحيد حقل `signal` في JSON response — قائمة الإشارات الجديدة:**

| Signal | المعنى | سلوك Arduino |
|--------|--------|--------------|
| `GREEN_LIGHT` | حضور طالب مسجَّل ✓ | D2 أخضر + بيب قصير |
| `RED_LIGHT_BUZZER` | فشل عام (غير مسجل/فرع خاطئ/تكرار) | D3 أحمر + بيب مزدوج |
| `BUZZER_SESSION_OPEN` | الدكتور فتح الجلسة (جديد) | D4 بزر نمط 3 بيبات صاعدة + D2 أخضر |
| `BUZZER_SESSION_CLOSE` | الدكتور أغلق الجلسة (جديد) | D4 بزر نمط بيبة طويلة هابطة + D3 أحمر |

**3. تعديل `process_doctor_scan()` ([api/routes/scanner_routes.py:190](api/routes/scanner_routes.py#L190)):**
- عند فتح الجلسة: `signal: "BUZZER_SESSION_OPEN"` (بدلاً من `GREEN_LIGHT`).
- عند إغلاقها: `signal: "BUZZER_SESSION_CLOSE"`.

**4. توحيد `success: true/false` صراحةً في كل response** (موجود مسبقاً لكن يجب التأكد).

**Note:** البنية الحالية تستخدم بالفعل `device_id` + `device_token` للتمييز بين الأجهزة — الحقل `device_role` إضافة توضيحية فقط (الـ `device_id` كافٍ لتحديد الدور لأنه يحدد الـ `hall_id` من جدول `Device`).

### الملف: [arduino/scanner_hall/scanner_hall.ino](arduino/scanner_hall/scanner_hall.ino)

**تعديل `sendToServer()` ([arduino/scanner_hall/scanner_hall.ino:247](arduino/scanner_hall/scanner_hall.ino#L247)):**
- إضافة `&device_role=HALL` في الـ URL.
- قراءة حقل `signal` من JSON بدل الاعتماد فقط على `success`.
- استدعاء الدالة المناسبة حسب `signal`:
  - `GREEN_LIGHT` → `signalSuccess()` (موجودة)
  - `RED_LIGHT_BUZZER` → `signalError()` (موجودة)
  - `BUZZER_SESSION_OPEN` → دالة جديدة `signalSessionOpen()` (3 بيبات صاعدة)
  - `BUZZER_SESSION_CLOSE` → دالة جديدة `signalSessionClose()` (بيبة طويلة هابطة)

### الملف: [arduino/scanner_secretary/scanner_secretary.ino](arduino/scanner_secretary/scanner_secretary.ino)

**تعديل طلب `register-card` ([arduino/scanner_secretary/scanner_secretary.ino:196](arduino/scanner_secretary/scanner_secretary.ino#L196)):**
- إضافة `"device_role": "SECRETARY"` في الـ JSON body.

---

## القسم 4 — جدول Settings (زمن الإغلاق t1)

### الملف: [database/models.py](database/models.py)

**إضافة نموذج جديد:**

```python
class Setting(Base):
    __tablename__ = "settings"
    id = Column(Integer, primary_key=True)
    key = Column(String(64), unique=True, nullable=False, index=True)
    value = Column(String(256), nullable=False)
    description = Column(String(256))
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)
```

### الملف: [database/init_database.py](database/init_database.py)

**إضافة seed افتراضي:**
- `session_timeout_minutes` = `"15"` (المطابق للقيمة الحالية في config.py)

### الملف: [utils/date_utils.py](utils/date_utils.py)

**تعديل `is_session_expired()`:**
- بدل قراءة `config.SESSION_TIMEOUT_MINUTES` ثابتاً، يقرأ من جدول `Setting` (مع كاش بسيط 30 ثانية لتجنّب الحمل).
- Fallback إلى `config.SESSION_TIMEOUT_MINUTES = 15` إن لم توجد القيمة.

### الملف: [api/routes/secretary_routes.py](api/routes/secretary_routes.py)

**إضافة endpoints:**
- `GET /api/settings` → قائمة كل الإعدادات.
- `PUT /api/settings/<key>` → تحديث قيمة (مع `value` في الـ body).

### الملف: [ui/settings_window.py](ui/settings_window.py)

**إضافة قسم "إعدادات الجلسة" مع:**
- حقل إدخال رقمي (1-180 دقيقة) للـ `session_timeout_minutes`.
- زر "حفظ" يستدعي `PUT /api/settings/session_timeout_minutes`.

---

## القسم 5 — تحديث ترجمات الواجهة

### الملف: [ui/locales/ar.json](ui/locales/ar.json) و [ui/locales/en.json](ui/locales/en.json)

إضافة المفاتيح الجديدة:
- `student_courses`, `add_course_to_student`, `remove_enrollment`
- `course_students`, `enrolled_students`
- `session_timeout`, `session_timeout_help`
- `session_opened`, `session_closed`
- `device_role_hall`, `device_role_secretary`

---

## ملخص الملفات التي ستُعدَّل

| # | الملف | نوع التعديل |
|---|------|-------------|
| 1 | [utils/excel_handler.py](utils/excel_handler.py) | إضافة 4 أوراق استيراد + تحديث القالب |
| 2 | [ui/student_management.py](ui/student_management.py) | زر + حوار "مواد الطالب" |
| 3 | [ui/course_management.py](ui/course_management.py) | زر + حوار "طلاب المادة" |
| 4 | [api/routes/scanner_routes.py](api/routes/scanner_routes.py) | إشارات JSON جديدة + `device_role` |
| 5 | [arduino/scanner_hall/scanner_hall.ino](arduino/scanner_hall/scanner_hall.ino) | دوال بزر جديدة + قراءة `signal` |
| 6 | [arduino/scanner_secretary/scanner_secretary.ino](arduino/scanner_secretary/scanner_secretary.ino) | إضافة `device_role` للـ body |
| 7 | [database/models.py](database/models.py) | نموذج `Setting` |
| 8 | [database/init_database.py](database/init_database.py) | seed الإعدادات الافتراضية |
| 9 | [utils/date_utils.py](utils/date_utils.py) | قراءة `t1` من DB |
| 10 | [api/routes/secretary_routes.py](api/routes/secretary_routes.py) | endpoints الإعدادات |
| 11 | [ui/settings_window.py](ui/settings_window.py) | قسم إعدادات الجلسة |
| 12 | [api/routes/management_routes.py](api/routes/management_routes.py) | تحقّق/إضافة endpoint للـ enrollments |
| 13 | [ui/locales/ar.json](ui/locales/ar.json) + [ui/locales/en.json](ui/locales/en.json) | ترجمات جديدة |

---

## Verification (التحقق من العمل)

**1. اختبار Seeder:**
```
python -c "from utils.excel_handler import generate_sample_excel_template; generate_sample_excel_template('test_seed.xlsx')"
```
- افتح الملف وتأكد من وجود 8 أوراق (Branches, Halls, Doctors, Courses, Devices, Students, Enrollments, Schedules).
- استورده من واجهة الـ Excel Import.
- شغّل النظام وتأكد من ظهور كل البيانات في النوافذ المختلفة.

**2. اختبار CRUD ربط الطالب بمادة:**
- افتح "إدارة الطلاب" → اختر طالباً → "📚 المواد".
- أضف مادة جديدة → تأكد من ظهورها.
- احذف مادة → تأكد من اختفائها.
- افتح "إدارة المواد" → اختر المادة → "👥 طلاب المادة" → تحقق من ظهور الطالب.

**3. اختبار بروتوكول NodeMCU:**
- مرر بطاقة دكتور → يجب أن يستجيب البزر بنمط "فتح الجلسة" (3 بيبات صاعدة).
- مرر بطاقة طالب مسجَّل → LED أخضر + بيب قصير.
- مرر بطاقة طالب غير مسجَّل → LED أحمر + بيبتان.
- مرر بطاقة الدكتور ثانيةً → بزر "إغلاق" (بيبة طويلة هابطة).
- راقب `data/scan_debug.log` للتأكد من وصول `device_role`.

**4. اختبار الإغلاق التلقائي t1:**
- اضبط `session_timeout_minutes = 2` من شاشة إعدادات السكرتيرة.
- افتح جلسة → انتظر دقيقتين → تحقق من إغلاقها تلقائياً (راقب `auto_close_sessions` thread في [api/app.py:28-43](api/app.py#L28-L43)).
- أعد القيمة إلى 15.

**5. اختبار التكامل النهائي:**
- شغّل `main.py` كاملاً.
- استخدم سكنر القاعة الفعلي (NodeMCU) لإجراء سيناريو محاضرة كاملة:
  دكتور يفتح → 3 طلاب يدخلون → 1 طالب من فرع آخر يُرفض → الدكتور يغلق.
- صدّر تقرير الحضور من شاشة التقارير وتحقّق من صحة البيانات.
