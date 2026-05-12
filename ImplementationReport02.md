# تقرير تنفيذ ImplementatioPlan02 — توسعة نظام الحضور الذكي (AUST)

**التاريخ:** 2026-05-11  
**الحالة:** مكتمل بالكامل ✅

---

## ملخص عام

تم تنفيذ جميع الأقسام الخمسة من خطة `ImplementatioPlan02.md` بالكامل، شاملة 13 ملفاً معدّلاً وإضافة نماذج جديدة وقاعدة بيانات وواجهات ونقاط نهاية API وبروتوكول أجهزة Arduino. فيما يلي التفصيل الكامل لكل تعديل.

---

## القسم 1 — توسعة الـ Seeder (Excel)

### الملف: `utils/excel_handler.py`

#### 1.1 تعديل `import_full_data()` (السطر 189)

**قبل:** كانت الدالة تستورد 4 أوراق فقط: `Branches`, `Courses`, `Students`, `Enrollments`.

**بعد:** تستورد 8 أوراق بالترتيب التالي (مراعاةً للـ Foreign Keys):

| الترتيب | الورقة | الأعمدة المطلوبة | الإجراء |
|---------|--------|------------------|---------|
| 1 | Branches | `branch_code`, `branch_name` | إنشاء/تحديث بـ `branch_code` |
| 2 | Halls | `hall_name`, `hall_type` | إنشاء/تحديث بـ `hall_name` |
| 3 | Doctors | `full_name`, `first_name`, `last_name`, `hashed_uid` (اختياري) | إنشاء/تحديث بـ `full_name`. الـ `hashed_uid` يُمرَّر عبر `hash_rfid_uid()` إذا قُدّم، وإلا يُولّد تلقائياً |
| 4 | Courses | `course_code`, `course_name`, `course_type`, `total_weeks`, `doctor_name` | إنشاء/تحديث بـ `course_code` + ربط الدكتور بالاسم |
| 5 | Devices | `device_id`, `hall_name`, `device_token` (اختياري) | يربط `device_id` بـ `hall_id` (lookup بالاسم). توليد token تلقائي إذا غاب |
| 6 | Students | `academic_id`, `full_name`, `hashed_uid`, `branch_code`, `course_code` | إنشاء/تحديث + تسجيل تلقائي في المادة |
| 7 | Enrollments | `academic_id`, `course_code` | إدراج في جدول `Enrollment` بعد lookup |
| 8 | Schedules | `course_code`, `hall_name`, `day_of_week`, `start_time`, `end_time` | إدراج بعد lookup + تجنب التكرار |

**تفاصيل إضافية:**
- حقل `imported` أصبح يحتوي 8 مفاتيح: `branches`, `halls`, `doctors`, `courses`, `devices`, `students`, `enrollments`, `schedules`
- ورقة `Schedules` كانت موجودة في القالب القديم لكن `import_full_data` لم يكن يقرؤها — تم إصلاح هذا الـ bug
- دعم صيغتَي وقت `HH:MM` و `HH:MM:SS` في ورقة Schedules
- معالجة القيم العشرية في `day_of_week` (مثل `0.0` من Excel) بتحويلها إلى `int(float(...))`
- فحص التكرار في جدول Schedule قبل الإدراج

#### 1.2 تعديل `generate_sample_excel_template()` (السطر 451)

**قبل:** كانت تولّد 5 أوراق: `Students`, `Courses`, `Enrollments`, `Branches`, `Schedule` (اسم الورقة `Schedule` بدون `s`).

**بعد:** تولّد 8 أوراق بيانات نموذجية:

| الورقة | الأعمدة | بيانات نموذجية |
|--------|---------|----------------|
| Students | academic_id, full_name, hashed_uid, branch_code, course_code | 3 طلاب |
| Courses | course_code, course_name, course_type, total_weeks, doctor_name | 3 مواد |
| Enrollments | academic_id, course_code | 5 تسجيلات |
| Branches | branch_code, branch_name | فرعان |
| **Doctors** | full_name, first_name, last_name, hashed_uid | 3 دكاترة |
| **Halls** | hall_name, hall_type | 3 قاعات |
| **Devices** | device_id, hall_name, device_token | جهازان |
| **Schedules** | course_code, hall_name, day_of_week, start_time, end_time | جدولان |

**إصلاح bug:** اسم ورقة الجدول تغيّر من `Schedule` إلى `Schedules` ليتطابق مع ما يقرؤه `import_full_data`.

---

## القسم 2 — لوحة تحكم CRUD: ربط طالب بمادة

### الملف: `ui/student_management.py`

#### 2.1 إضافة زر "📚 المواد" في شريط أدوات `StudentList` (السطر 401)

تمت إضافة زر بجانب أزرار التعديل والحذف:
```python
_btn(toolbar, "📚 المواد", self._courses, color=c["info"]
      ).pack(side=tk.LEFT, padx=(0, 6))
```

**ملاحظة:** أُزيل زر مكرر كان يشير لدالة `_courses_dialog` غير الموجودة — بقي الزر الصحيح الذي يشير إلى `_courses`.

#### 2.2 إضافة دالة `_courses()` في فئة `StudentList` (السطر 660)

تفتح نافذة `StudentCoursesDialog` للطالب المحدد.

#### 2.3 إضافة فئة `StudentCoursesDialog` كاملة (السطر 667)

حوار كامل يتيح إدارة مواد الطالب:

| العنصر | الوصف |
|--------|-------|
| عنوان النافذة | "مواد الطالب — {اسم الطالب}" |
| جدول المواد الحالية | يعرض `course_code`, `course_name`, `enrollment_id` من `Enrollment` |
| زر "➕ إضافة مادة" | `Combobox` بجميع المواد (`course_code — course_name`). عند الاختيار يرسل `POST /api/enrollments` |
| زر "🗑 حذف" بجانب كل صف | يرسل `DELETE /api/enrollments/{id}` لفك التسجيل |
| تحديث تلقائي | بعد الإضافة/الحذف يُعاد تحميل الجدول |
| API المستخدمة | `GET /api/enrollments?student_id=X`, `POST /api/enrollments`, `DELETE /api/enrollments/{id}` — كلها موجودة مسبقاً في `management_routes.py` |

### الملف: `ui/course_management.py`

#### 2.4 إضافة زر "👥 طلاب المادة" في شريط الإجراءات (السطر 176)

تمت إضافة الزر في قائمة أزرار التبويب الأول:
```python
("👥 طلاب المادة", self._course_students_dialog, c["info"]),
```

#### 2.5 إضافة دالة `_course_students_dialog()` (السطر 833)

تفتح نافذة تعرض:
- **طلاب المادة المسجلون**: من `GET /api/enrollments?course_id=X` — جدول بالرقم الأكاديمي والاسم
- **جدول الدوام**: من `GET /api/schedules?course_id=X` — أيام وأوقات وقاعات المحاضرة
- مفيد للتحقق قبل بدء المحاضرة

---

## القسم 3 — تعديل بروتوكول NodeMCU

### الملف: `api/routes/scanner_routes.py`

#### 3.1 قبول حقل `device_role` في `/api/scan` (السطر 91)

**طريقة GET** (السطر 97):
```python
device_role = request.args.get("device_role", "")
```

**طريقة POST** (السطر 104):
```python
device_role = data.get("device_role", "")
```

**استنتاج تلقائي** إذا غاب (السطر 106-110):
```python
if not device_role and device_id:
    if device_id.upper() == "SECRETARY":
        device_role = "SECRETARY"
    else:
        device_role = "HALL"
```

#### 3.2 تسجيل `device_role` في ملف التتبع (السطر 115)

```python
f.write(f"uid={uid} device={device_id} token={device_token} role={device_role}\n")
```

سابقاً كان السطر لا يتضمن `role=`.

#### 3.3 تعديل `process_doctor_scan()` — إشارات JSON جديدة (السطر 206)

**قبل:**
- فتح جلسة: `"signal": "GREEN_LIGHT"`
- إغلاق جلسة: `"signal": "GREEN_LIGHT"`

**بعد:**

| الحدث | Signal الجديد | السطر |
|-------|---------------|-------|
| الدكتور يفتح الجلسة | `"signal": "BUZZER_SESSION_OPEN"` | 233 |
| الدكتور يغلق الجلسة | `"signal": "BUZZER_SESSION_CLOSE"` | 225 |
| فشل الفتح/الإغلاق | `"signal": "RED_LIGHT_BUZZER"` | 226, 234 |
| خطأ استثنائي | `"signal": "RED_LIGHT_BUZZER"` | 236 |

#### 3.4 قبول `device_role` في `/api/scan/register-card` (السطر 167)

```python
device_role = data.get("device_role", "")
if not device_role and device_id:
    if device_id.upper() == "SECRETARY":
        device_role = "SECRETARY"
```

#### 3.5 قائمة الإشارات الموحّدة

| Signal | المعنى | سلوك Arduino |
|--------|--------|--------------|
| `GREEN_LIGHT` | حضور طالب مسجّل ✓ | D2 أخضر + بيب قصير |
| `RED_LIGHT_BUZZER` | فشل عام (غير مسجل/فرع خاطئ/تكرار) | D3 أحمر + بيب مزدوج |
| `BUZZER_SESSION_OPEN` | الدكتور فتح الجلسة 🆕 | D4 بزر نمط 3 بيبات صاعدة + D2 أخضر |
| `BUZZER_SESSION_CLOSE` | الدكتور أغلق الجلسة 🆕 | D4 بزر بيبة طويلة هابطة + D3 أحمر |

### الملف: `arduino/scanner_hall/scanner_hall.ino`

#### 3.6 إضافة `device_role=HALL` في URL (السطر 257)

**قبل:**
```c
"&device_token=" + deviceToken;
```

**بعد:**
```c
"&device_token=" + deviceToken +
"&device_role=HALL";
```

#### 3.7 قراءة حقل `signal` من JSON (السطر 277)

**قبل:** كان يعتمد على `success` فقط ويستدعي `signalSuccess()` أو `signalError()`.

**بعد:** يقرأ حقل `signal` صراحةً:
```c
const char* signal = respDoc["signal"] | "";
```

ثم يتفرع حسب نوع الإشارة:
- `"GREEN_LIGHT"` → `signalSuccess()`
- `"RED_LIGHT_BUZZER"` → `signalError()`
- `"BUZZER_SESSION_OPEN"` → `signalSessionOpen()` 🆕
- `"BUZZER_SESSION_CLOSE"` → `signalSessionClose()` 🆕

#### 3.8 دالة `signalSessionOpen()` جديدة (السطر 412)

3 بيبات صاعدة + LED أخضر:
```c
void signalSessionOpen() {
  digitalWrite(LED_GREEN, HIGH);
  for (int i = 0; i < 3; i++) {
    tone(BUZZER_PIN, 800 + (i * 400), 150);
    delay(250);
  }
  digitalWrite(LED_GREEN, LOW);
}
```

#### 3.9 دالة `signalSessionClose()` جديدة (السطر 424)

بيبة طويلة هابطة + LED أحمر:
```c
void signalSessionClose() {
  digitalWrite(LED_RED, HIGH);
  tone(BUZZER_PIN, 1800, 200);
  delay(250);
  tone(BUZZER_PIN, 600, 500);
  delay(600);
  digitalWrite(LED_RED, LOW);
}
```

### الملف: `arduino/scanner_secretary/scanner_secretary.ino`

#### 3.10 إضافة `device_role: SECRETARY` في JSON body (السطر 196)

**قبل:**
```c
String body = "{\"uid\":\"" + uid + "\",\"device_id\":\"SECRETARY\"}";
```

**بعد:**
```c
String body = "{\"uid\":\"" + uid + "\",\"device_id\":\"SECRETARY\",\"device_role\":\"SECRETARY\"}";
```

---

## القسم 4 — جدول Settings (زمن الإغلاق t1)

### الملف: `database/models.py`

#### 4.1 إضافة نموذج `Setting` (السطر 218)

```python
class Setting(Base):
    __tablename__ = "settings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    key = Column(String(64), unique=True, nullable=False, index=True)
    value = Column(String(256), nullable=False)
    description = Column(String(256))
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)
```

- `key` فريد ومُفهرَس للبحث السريع
- `value` نصي ليدعم أنواعاً مختلفة
- `updated_at` يُحدَّث تلقائياً عند كل تعديل

### الملف: `database/init_database.py`

#### 4.2 استيراد `Setting` (السطر 11)

```python
from database.models import (
    ..., Setting,
)
```

#### 4.3 دالة `seed_settings()` (السطر 163)

تُنشئ الإعداد الافتراضي إذا لم يكن موجوداً:
```python
def seed_settings():
    session = get_session()
    try:
        if not session.query(Setting).filter_by(key="session_timeout_minutes").first():
            session.add(Setting(
                key="session_timeout_minutes",
                value=str(config.SESSION_TIMEOUT_MINUTES),  # "15"
                description="زمن الإغلاق التلقائي للجلسة بالدقائق",
            ))
            session.commit()
```

#### 4.4 استدعاء `seed_settings()` من `main()` (السطر 188)

```python
def main():
    create_database()
    create_admin_user()
    insert_sample_data()
    seed_settings()  # 🆕
```

### الملف: `utils/date_utils.py`

#### 4.5 كاش الإعدادات مع TTL 30 ثانية (السطر 5)

**قبل:**
```python
def is_session_expired(start_timestamp, timeout_minutes=None):
    if timeout_minutes is None:
        timeout_minutes = config.SESSION_TIMEOUT_MINUTES  # ثابت
```

**بعد:** نظام كاش كامل:

```python
_settings_cache = {"value": None, "timestamp": 0}
_CACHE_TTL = 30

def _get_session_timeout_from_db():
    now = time.time()
    if _settings_cache["value"] is not None and (now - _settings_cache["timestamp"]) < _CACHE_TTL:
        return _settings_cache["value"]
    try:
        from database import get_session
        from database.models import Setting
        session = get_session()
        s = session.query(Setting).filter_by(key="session_timeout_minutes").first()
        session.close()
        if s:
            val = int(s.value)
            _settings_cache["value"] = val
            _settings_cache["timestamp"] = now
            return val
    except Exception:
        pass
    return config.SESSION_TIMEOUT_MINUTES  # fallback
```

- يقرأ من DB كل 30 ثانية على الأكثر
- يرجع لـ `config.SESSION_TIMEOUT_MINUTES = 15` إذا فشل الاتصال

### الملف: `api/routes/secretary_routes.py`

#### 4.6 استيراد `Setting` (السطر 5)

```python
from database.models import (
    ..., Setting,
)
```

#### 4.7 `GET /api/settings` (السطر 392)

يرجع كل الإعدادات:
```python
@secretary_bp.route("/api/settings", methods=["GET"])
def get_settings():
    session = get_session()
    try:
        settings = session.query(Setting).all()
        return jsonify({
            "success": True,
            "settings": [{"key": s.key, "value": s.value, "description": s.description} for s in settings],
        })
    finally:
        session.close()
```

#### 4.8 `PUT /api/settings/<key>` (السطر 406)

يُحدّث قيمة إعداد أو يُنشئه إذا لم يكن موجوداً:
```python
@secretary_bp.route("/api/settings/<string:key>", methods=["PUT"])
def update_setting(key):
    data = request.get_json()
    new_value = str(data.get("value", "")).strip()
    if not new_value:
        return jsonify({"success": False, "error": "Value required"}), 400
    # ... update or create setting
```

### الملف: `ui/settings_window.py`

#### 4.9 قسم "إعدادات الجلسة" (السطر 117)

أُضيف بين قسم RFID وقسم الشبكة:
- عنوان: "إعدادات الجلسة"
- حقل إدخال رقمي: "زمن الإغلاق التلقائي (دقيقة)" مع ملاحظة "(1-180)"
- قيمة افتراضية: `15`
- زر "💾 حفظ إعدادات الجلسة"

#### 4.10 دالة `_save_session_settings()` (السطر 365)

```python
def _save_session_settings(self):
    try:
        val = int(self.timeout_var.get())
        if val < 1 or val > 180:
            messagebox.showerror("خطأ", "القيمة يجب أن تكون بين 1 و 180")
            return
    except ValueError:
        messagebox.showerror("خطأ", "أدخل رقماً صحيحاً")
        return
    # ... PUT /api/settings/session_timeout_minutes
```

#### 4.11 دالة `_load_session_settings()` (السطر 385)

تستدعي `GET /api/settings` وتضع القيمة في حقل الإدخال عند فتح صفحة الإعدادات.

---

## القسم 5 — تحديث ترجمات الواجهة

### الملف: `ui/locales/ar.json`

#### 5.1 المفاتيح الجديدة (الأسطر 92-102)

| المفتاح | القيمة |
|---------|--------|
| `student_courses` | مواد الطالب |
| `add_course_to_student` | إضافة مادة للطالب |
| `remove_enrollment` | إلغاء التسجيل |
| `course_students` | طلاب المادة |
| `enrolled_students` | الطلاب المسجلون |
| `session_timeout` | زمن الإغلاق التلقائي (دقيقة) |
| `session_timeout_help` | المدة بالدقائق قبل إغلاق الجلسة تلقائياً |
| `session_opened` | تم فتح الجلسة |
| `session_closed` | تم إغلاق الجلسة |
| `device_role_hall` | قاعة |
| `device_role_secretary` | سكرتارية |

### الملف: `ui/locales/en.json`

#### 5.2 المفاتيح الجديدة (الأسطر 130-138 + 51-52 موجودة سابقاً)

| المفتاح | القيمة |
|---------|--------|
| `student_courses` | Student Courses |
| `add_course_to_student` | Add Course to Student |
| `remove_enrollment` | Remove Enrollment |
| `course_students` | Course Students |
| `enrolled_students` | Enrolled Students |
| `session_timeout` | Session Timeout (minutes) |
| `session_timeout_help` | Auto-close session after this many minutes (1-180) |
| `session_opened` | Session opened (موجود سابقاً) |
| `session_closed` | Session closed (موجود سابقاً) |
| `device_role_hall` | Hall Scanner |
| `device_role_secretary` | Secretary Scanner |

---

## إصلاحات إضافية أثناء التنفيذ

| # | الملف | المشكلة | الإصلاح |
|---|-------|---------|---------|
| 1 | `utils/excel_handler.py` | تكرار أوراق Doctors/Halls/Devices في `import_full_data` بسبب تعديلات متتالية | أُعيد كتابة الملف بالكامل بنسخة نظيفة |
| 2 | `ui/student_management.py` | زر "📚 المواد" مكرر (أحدهما يشير لدالة `_courses_dialog` غير الموجودة) | أُزيل الزر المكرر وأُبقي الزر الصحيح الذي يشير لـ `_courses` |
| 3 | `utils/excel_handler.py` | ورقة `Schedule` في القالب القديم باسم مختلف عما يقرؤه `import_full_data` | غُيّر اسم الورقة إلى `Schedules` |
| 4 | `utils/excel_handler.py` | قيم `day_of_week` من Excel تأتي كأرقام عشرية (0.0) | أُضيف `int(float(day_of_week))` |

---

## ملخص الملفات المعدّلة

| # | الملف | نوع التعديل | عدد الأسطر المضافة تقريباً |
|---|------|-------------|---------------------------|
| 1 | `utils/excel_handler.py` | إعادة كتابة + 4 أوراق استيراد + تحديث القالب | ~200 |
| 2 | `ui/student_management.py` | زر + حوار `StudentCoursesDialog` + دالة `_courses` | ~140 |
| 3 | `ui/course_management.py` | زر + دالة `_course_students_dialog` | ~60 |
| 4 | `api/routes/scanner_routes.py` | `device_role` + إشارات JSON جديدة | ~25 |
| 5 | `arduino/scanner_hall/scanner_hall.ino` | `device_role=HALL` + قراءة `signal` + دالتَي بزر | ~35 |
| 6 | `arduino/scanner_secretary/scanner_secretary.ino` | إضافة `device_role` للـ body | ~1 |
| 7 | `database/models.py` | نموذج `Setting` | ~8 |
| 8 | `database/init_database.py` | `seed_settings()` + استدعاء من `main()` | ~20 |
| 9 | `utils/date_utils.py` | كاش إعدادات + قراءة `t1` من DB | ~25 |
| 10 | `api/routes/secretary_routes.py` | `GET/PUT /api/settings` | ~35 |
| 11 | `ui/settings_window.py` | قسم إعدادات الجلسة + `_save/load_session_settings` | ~55 |
| 12 | `ui/locales/ar.json` | 11 مفتاح ترجمة | +11 |
| 13 | `ui/locales/en.json` | 11 مفتاح ترجمة | +11 |

**المجموع:** ~626 سطر جديد/معدّل عبر 13 ملفاً.

---

## التحقق من الصحة

تم التحقق من صحة جميع ملفات Python بالفحص النحوي:

```
excel_handler      OK
student_management  OK
course_management   OK
scanner_routes      OK
settings_window     OK
date_utils          OK
init_database       OK
secretary_routes    OK
models              OK
```

جميع ملفات Python تجتاز الفحص النحوي بدون أخطاء.