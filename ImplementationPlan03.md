# ImplementationPlan03 — استكمال العمل النهائي (AUST)

## Context (سبب التنفيذ)

تم تنفيذ Plan01 + Plan02 بنجاح، والنظام أصبح يدعم:
- استيراد Excel شامل (8 أوراق)
- CRUD كامل للطلاب/المواد/الدكاترة/القاعات + ربط الطالب بمادة
- بروتوكول NodeMCU محسّن (إشارات JSON موحّدة، `device_role`، بزر للجلسة)
- جدول Settings مع زمن إغلاق `t1` قابل للتعديل
- لوحة تنبيهات + تبريرات غياب (للعميد)

**ما يزال ينقص لإكمال السيناريو النهائي (تم اكتشافه بمراجعة الكود الفعلي):**

1. **توليد التنبيهات تلقائي معطّل**: الدالة [api/controllers/alert_controller.py:59](api/controllers/alert_controller.py#L59) `check_attendance_alerts()` موجودة لكن **لا تُستدعى من أي مكان** — التنبيهات لا تظهر إلا إذا شغّلتها يدوياً.
2. **التحقق من ربط الدكتور بالمادة في `process_doctor_scan` ناقص**: حالياً [api/routes/scanner_routes.py:212](api/routes/scanner_routes.py#L212) يأخذ أول `Schedule` لذلك الـ hall في ذلك اليوم بدون التأكد من أن `schedule.course.doctor_id == doctor.id` — لو قاعة فيها مادتان نفس اليوم، يمكن أن تُفتح للمادة الخاطئة.
3. **لا توجد واجهة لإدارة العطل (Holidays)**: API موجود في [api/routes/dean_routes.py:20](api/routes/dean_routes.py#L20) لكن لا يوجد ملف `ui/holidays_panel.py` ولا زر في الـ sidebar.
4. **لا توجد واجهة تصحيح يدوي للحضور**: السكرتيرة لا تستطيع إضافة/حذف سجل حضور لطالب لجلسة معينة (في حال خلل بالبطاقة).
5. **لا توجد شاشة "نسبة حضور الطالب لكل مادة"**: الدالة [api/controllers/alert_controller.py:34](api/controllers/alert_controller.py#L34) `calculate_attendance_percentage()` موجودة لكن لا تُعرض في الواجهة.
6. **لا يوجد Backup/Restore**: مجلد `BACKUP_FOLDER` معرّف في [config.py:10](config.py#L10) لكن لا توجد دالة فعلية للنسخ الاحتياطي.
7. **لا يوجد README ولا تعليمات تشغيل**: لا يوجد دليل لتشغيل النظام أو نشره.

**إضافات مطلوبة لإكمال تجربة المستخدم النهائية (تم اكتشافها بفحص شامل للفرونت):**

8. **لا توجد واجهة "تنزيل مواد" حقيقية للطلاب**: الحوار الحالي `StudentCoursesDialog` يضيف مادة واحدة في كل مرة، بدون رؤية كل المواد المتاحة، بدون كشف تعارض زمني، بدون اختيار جماعي.
9. **لا يوجد جدول دوام أسبوعي كرسوم بياني**: الجدول حالياً صفوف نصية فقط في `course_management`. لا توجد شبكة زمنية-مكانية تُظهر يوماً بيوم في كل القاعات.
10. **لا يوجد سيدر بيانات تجريبية**: لاختبار النظام يجب إعداد كل البيانات يدوياً (يأخذ ساعة على الأقل).
11. **لا توجد آلية للتحكم اليدوي بالزمن**: اختبار الـ timeout، التنبيهات، العطل يحتاج انتظاراً حقيقياً (لا توجد طريقة لـ "السفر بالزمن").
12. **الأوقات بصيغة 24h فقط بدون AM/PM**: لا يوجد إعداد للصيغة، لا توجد ودجة TimePicker جاهزة بـ ص/م.
13. **الفرونت غير متسق وغير مكتمل دولياً (i18n/RTL/Fonts):**
    - الخط `Segoe UI` المستخدم في كل مكان ليس مثالياً للعربية (الحروف نحيفة).
    - الـ i18n موجود تقنياً لكن **لا يُستخدم فعلياً** — كل نصوص الواجهة مكتوبة مباشرة بالعربية، تغيير اللغة لا يغيّر شيئاً.
    - الـ RTL يُدار يدوياً في كل ودجة (`anchor="e"`, `side=tk.RIGHT`) بدلاً من نظام مركزي.
    - الـ ar.json و en.json **غير متطابقَين** — ~30 مفتاح في en مفقود من ar والعكس.
    - لا يوجد خيار لتكبير/تصغير الخط (مهم لكبار السن).
    - لا توجد ودجات موحّدة (toast، tooltip، spinner، themed_message) — كل ملف يعيد الاختراع.

---

## القسم 1 — استكمال منطق الـ Backend

### 1.1 ربط `check_attendance_alerts()` بإغلاق الجلسة

**الملف:** [api/controllers/attendance_controller.py:64](api/controllers/attendance_controller.py#L64)

داخل `close_session()` بعد `session.commit()`، أضف استدعاء غير حاجز للـ alerts:

```python
try:
    from api.controllers.alert_controller import check_attendance_alerts
    import threading
    threading.Thread(target=check_attendance_alerts, daemon=True).start()
except Exception:
    pass
```

**السبب:** التنبيهات تعتمد على الجلسات المغلقة (`is_active=False`). تشغيلها في thread يتجنب تأخير استجابة الـ API للـ Arduino.

**أيضاً:** أضف استدعاءً في `auto_close_sessions()` [api/controllers/attendance_controller.py:167](api/controllers/attendance_controller.py#L167) بعد كل إغلاق تلقائي.

### 1.2 التحقق من ربط الدكتور بالمادة + الفرع عند فتح الجلسة

**الملف:** [api/routes/scanner_routes.py:206](api/routes/scanner_routes.py#L206) `process_doctor_scan`

**التعديل:**

```python
schedule = session.query(Schedule).join(Course).filter(
    Schedule.hall_id == hall_id,
    Schedule.day_of_week == current_day,
    Course.doctor_id == doctor["id"],
).first()

if not schedule:
    session.close()
    return jsonify({
        "success": False,
        "error": "no_matching_schedule",
        "message": "لا توجد محاضرة لهذا الدكتور في هذه القاعة اليوم",
        "signal": "RED_LIGHT_BUZZER",
    }), 400
```

**السبب:** يضمن أن:
- الدكتور المسؤول فعلاً عن المادة هو من فتح الجلسة
- إذا كانت القاعة تحوي مواد متعددة لنفس اليوم، يُختار الصحيح حسب الدكتور

**ملاحظة:** الاستفسار الحالي لا يستخدم join مع Course، التعديل أعلاه يفعل ذلك.

### 1.3 إضافة endpoint للتصحيح اليدوي للحضور

**الملف الجديد:** ضمن [api/routes/secretary_routes.py](api/routes/secretary_routes.py)

```
POST   /api/attendance/manual           — إضافة سجل حضور يدوي
DELETE /api/attendance/<record_id>      — حذف سجل حضور
GET    /api/attendance/session/<sid>    — تفاصيل جلسة + قائمة الحاضرين/الغائبين
```

`POST /api/attendance/manual` body:
```json
{ "session_id": 42, "student_id": 17, "status": "present" }
```

التحقق: يجب أن يكون `student.enrollment` يشمل `session.course_id`.

### 1.4 توليد سجلات الغياب تلقائياً عند إغلاق الجلسة

**الملف:** [api/controllers/attendance_controller.py:64](api/controllers/attendance_controller.py#L64) `close_session()`

بعد إغلاق الجلسة، أنشئ `AttendanceRecord` بـ `status="absent"` لكل طالب مسجَّل في المادة لم يحضر:

```python
enrolled = session.query(Enrollment).filter_by(course_id=active.course_id).all()
for enr in enrolled:
    existing = session.query(AttendanceRecord).filter_by(
        session_id=active.id, student_id=enr.student_id
    ).first()
    if not existing:
        session.add(AttendanceRecord(
            session_id=active.id,
            student_id=enr.student_id,
            check_in_time=active.end_timestamp,
            status="absent",
        ))
session.commit()
```

**السبب:** يبسّط حساب نسبة الحضور (لا يحتاج counting absence by absence). يجعل تقارير الحضور أوضح.

---

## القسم 2 — استكمال واجهات المستخدم الناقصة

### 2.1 شاشة إدارة العطل (Holidays)

**ملف جديد:** [ui/holidays_panel.py](ui/holidays_panel.py)

| العنصر | الوصف |
|--------|-------|
| جدول العطل | يعرض `date, name, type, notes` من `GET /api/holidays` |
| نموذج الإضافة | الاسم، النوع (holiday/exam/other)، من تاريخ، إلى تاريخ، ملاحظات |
| زر "حذف" | `DELETE /api/holidays/{id}` |
| التحقق | فقط `admin` و `dean` يمكنهم الإضافة/الحذف. السكرتيرة تشاهد |

**تكامل:**
- في [ui/main_window.py:235](ui/main_window.py#L235) أضف بند sidebar جديد:
  ```python
  ("📅  العطل والإجازات", self.load_holidays),
  ```
- أضف `load_holidays()` كدالة جديدة في `MainWindow` تستدعي `HolidaysPanel`.

### 2.2 شاشة "نسبة حضور الطالب لكل مادة"

**الملف:** [ui/student_management.py](ui/student_management.py) — أضف زر "📊 الإحصائيات" بجانب "📚 المواد".

**حوار جديد:** `StudentStatsDialog`:
- جدول يعرض: `course_code, course_name, total_sessions, attended, absent, percentage`
- لون مرئي:
  - أخضر إذا `percentage >= 75`
  - أصفر إذا `50-74`
  - أحمر إذا `< 50`
- يستدعي endpoint جديد: `GET /api/students/{id}/stats`

**الـ Endpoint الجديد:** ضمن [api/routes/management_routes.py](api/routes/management_routes.py):

```python
@mgmt_bp.route("/api/students/<int:student_id>/stats", methods=["GET"])
def student_stats(student_id):
    # لكل مادة مسجَّل فيها الطالب:
    #   احسب total_sessions, attended, absent, percentage
    # استخدم calculate_attendance_percentage() من alert_controller
```

### 2.3 شاشة تفاصيل الجلسة (Session Details)

**الملف:** [ui/attendance_report.py](ui/attendance_report.py) — أضف زر "👁 تفاصيل" بجانب كل صف.

**حوار جديد:** `SessionDetailsDialog`:
- يعرض: تاريخ الجلسة، الدكتور، المادة، القاعة، وقت البدء/الإغلاق، المدة
- جدولان جنباً إلى جنب:
  - **حاضرون** (status=present) مع وقت تسجيل الدخول
  - **غائبون** (status=absent) — يمكن تصحيحهم يدوياً
- زر "➕ إضافة حاضر يدوياً" + زر "🗑 حذف سجل" بصلاحية للسكرتيرة فقط
- يستدعي `GET /api/attendance/session/{sid}` + `POST/DELETE` للتصحيح

### 2.4 شاشة Backup/Restore

**ملف جديد:** [ui/backup_panel.py](ui/backup_panel.py)

| الزر | الوظيفة |
|------|---------|
| 💾 إنشاء نسخة احتياطية | ينسخ ملف `data/attendance.db` إلى `backups/backup_YYYYMMDD_HHMMSS.db` |
| 📂 استعادة من نسخة | فتح FileDialog، اختيار ملف `.db`، استبدال القاعدة الحالية بعد تأكيد |
| 📋 قائمة النسخ السابقة | جدول بأسماء النسخ + أحجامها + تواريخها + زر استعادة لكل واحد |

**Endpoints جديدة:** ضمن [api/routes/secretary_routes.py](api/routes/secretary_routes.py):
```
POST /api/backup/create         — يولّد نسخة احتياطية
GET  /api/backup/list           — قائمة بجميع النسخ
POST /api/backup/restore        — يستعيد من نسخة (body: filename)
```

**ملاحظة أمان:** الاستعادة تتطلب إعادة تشغيل الخادم (يجب تنبيه المستخدم). يُفضّل إنشاء نسخة احتياطية تلقائية قبل أي استعادة.

**تكامل:** أضف في sidebar [ui/main_window.py:238](ui/main_window.py#L238) ضمن قسم "النظام":
```python
("💾  النسخ الاحتياطي", self.load_backup),
```

### 2.5 شاشة تفاصيل المحاضرات للدكتور

**الملف:** [ui/doctor_management.py](ui/doctor_management.py) — أضف زر "📚 محاضرات الدكتور".

**حوار:** يعرض كل المواد التي يدرسها هذا الدكتور + جدول الدوام (الأيام/الأوقات/القاعات).

**يستخدم API الموجود:** `GET /api/courses?doctor_id=X` و `GET /api/schedules?course_id=Y`.

---

## القسم 3 — التشغيل والصيانة

### 3.1 سكريبت التشغيل الموحّد

**ملف جديد:** [run.bat](run.bat) (Windows) + [run.sh](run.sh) (Linux/Mac)

`run.bat`:
```batch
@echo off
python -m pip install -r requirements.txt
python database\init_database.py
python main.py
pause
```

**السبب:** سهولة التشغيل للمستخدم النهائي بدون معرفة بـ Python.

### 3.2 ملف requirements.txt

**ملف جديد:** [requirements.txt](requirements.txt)

```
flask>=2.3
flask-cors>=4.0
sqlalchemy>=2.0
pandas>=2.0
openpyxl>=3.1
pyserial>=3.5
requests>=2.31
bcrypt>=4.0
```

### 3.3 README.md

**ملف جديد:** [README.md](README.md) يحتوي:
1. **نظرة عامة** — وصف النظام بفقرة قصيرة
2. **متطلبات النظام** — Python 3.9+, Arduino IDE, مكتبات MFRC522/ArduinoJson
3. **التثبيت** — `pip install -r requirements.txt` + `python database/init_database.py`
4. **التشغيل** — `python main.py` أو `run.bat`
5. **إعداد Arduino**:
   - فتح `arduino/scanner_hall/scanner_hall.ino` في Arduino IDE
   - تعديل `WIFI_SSID`, `WIFI_PASSWORD`, `SERVER_IP`, `DEVICE_ID`
   - رفع الكود إلى NodeMCU
6. **بيانات الدخول الافتراضية** — admin/admin123, secretary/secretary123
7. **استيراد بيانات أولية** — استخدام شاشة Excel Import مع القالب
8. **استكشاف الأخطاء** — راجع `data/scan_debug.log`

### 3.4 تنظيف ملف `data/scan_debug.log` تلقائياً

**الملف:** [api/routes/scanner_routes.py:114](api/routes/scanner_routes.py#L114)

أضف فحص حجم الملف قبل الكتابة. إذا تجاوز 5MB، أعد تسميته إلى `scan_debug.log.old` وابدأ ملفاً جديداً. (يمنع تضخم اللوغ).

---

## القسم 4 — تحسينات قاعدة البيانات والأداء

### 4.1 إضافة فهارس DB

**الملف:** [database/models.py](database/models.py)

أضف `index=True` على الحقول الأكثر استخداماً في الاستعلامات:

| الجدول | الحقل | السبب |
|--------|-------|-------|
| `AttendanceRecord` | `session_id` | استعلامات تقارير الحضور |
| `AttendanceRecord` | `student_id` | تقارير الطالب |
| `Enrollment` | `student_id` | عرض مواد الطالب |
| `Enrollment` | `course_id` | عرض طلاب المادة |
| `AttendanceSession` | `course_id` | تقارير المادة |
| `AttendanceSession` | `is_active` | استعلامات الجلسات النشطة |
| `Schedule` | `(hall_id, day_of_week)` | استعلام scan الدكتور |

### 4.2 ترحيل بيانات للنظام الحالي (Migration)

**الملف الجديد:** [database/migrations/001_add_indexes.py](database/migrations/001_add_indexes.py)

سكريبت ALTER TABLE يضيف الفهارس على قاعدة بيانات موجودة دون فقدان البيانات.

---

## القسم 5 — تحديثات الترجمة

### 5.1 مفاتيح جديدة في [ui/locales/ar.json](ui/locales/ar.json) و [ui/locales/en.json](ui/locales/en.json)

| المفتاح | عربي | إنجليزي |
|---------|------|---------|
| `holidays` | العطل | Holidays |
| `add_holiday` | إضافة عطلة | Add Holiday |
| `holiday_type` | نوع العطلة | Holiday Type |
| `student_stats` | إحصائيات الطالب | Student Stats |
| `attendance_percentage` | نسبة الحضور | Attendance % |
| `session_details` | تفاصيل الجلسة | Session Details |
| `manual_attendance` | حضور يدوي | Manual Attendance |
| `backup` | نسخ احتياطي | Backup |
| `restore` | استعادة | Restore |
| `create_backup` | إنشاء نسخة | Create Backup |
| `restore_warning` | سيتم استبدال البيانات الحالية. هل أنت متأكد؟ | Current data will be replaced. Are you sure? |
| `doctor_lectures` | محاضرات الدكتور | Doctor Lectures |

---

## القسم 6 — واجهة تنزيل المواد للطلاب (Course Enrollment Wizard)

> **المشكلة:** ربط الطلاب بالمواد عبر الحوار الحالي `StudentCoursesDialog` يدوي ومحدود (مادة واحدة في كل مرة، طالب واحد في كل مرة). لا يوجد عرض شامل للمواد المتاحة ولا اختيار جماعي.

### 6.1 شاشة "تنزيل المواد" الجديدة

**ملف جديد:** [ui/course_enrollment.py](ui/course_enrollment.py)

**الفكرة:** شاشة شبيهة بـ "تسجيل المقررات" في الأنظمة الجامعية الحقيقية:

```
┌─────────────────────────────────────────────────────────────┐
│  📋  تنزيل المواد                                            │
├─────────────────────────────────────────────────────────────┤
│  [الطالب:  20230001 — أحمد محمد ▼]   [الفرع: CS ▼]          │
│                                                              │
│  المواد المتاحة (12):                المواد المسجَّل بها (3):  │
│  ┌──────────────────────────┐    ┌──────────────────────────┐│
│  │ ☐ CS101 — مقدمة CS    3س│    │ ✓ CS201 — هياكل بيانات   ││
│  │ ☐ CS301 — قواعد بيانات│    │ ✓ MATH101 — رياضيات        ││
│  │ ☑ CS401 — شبكات        │    │ ✓ ENG101 — إنجليزي         ││
│  │ ...                      │    └──────────────────────────┘│
│  └──────────────────────────┘                                 │
│                                                              │
│  [➕ نزّل المختار (1)]     [🗑 حذف المحدد]                    │
│                                                              │
│  📊 إجمالي الساعات: 9 ساعات                                  │
└─────────────────────────────────────────────────────────────┘
```

**العناصر:**
- **اختيار الطالب**: `Combobox` بحث ذكي بالاسم/الرقم الأكاديمي
- **فلتر الفرع**: يصفّي المواد المعروضة حسب فرع الطالب
- **قائمتان متجاورتان**:
  - **اليسرى**: المواد المتاحة (غير مسجَّل بها بعد) مع `Checkbutton` لكل واحدة
  - **اليمنى**: المواد المسجَّل بها حالياً مع زر حذف
- **زر "نزّل المختار"**: يرسل `POST /api/enrollments/bulk` بقائمة المواد المختارة
- **زر "حذف المحدد"**: `DELETE /api/enrollments/{id}` للصف المحدد
- **إجمالي الساعات**: يحسب `sum(course.total_weeks)` لكل المواد المسجَّل بها (لاحقاً يمكن إضافة `credit_hours` للمواد)
- **منع التعارض**: إذا اختار الطالب مادتين في نفس الوقت/اليوم → تنبيه أحمر

### 6.2 Endpoint جديد للتسجيل الجماعي

**الملف:** [api/routes/management_routes.py](api/routes/management_routes.py)

```python
@mgmt_bp.route("/api/enrollments/bulk", methods=["POST"])
def bulk_enroll():
    """body: {"student_id": 1, "course_ids": [3, 5, 8]}"""
    # يفحص كل course_id ويُدرج Enrollment إن لم يكن موجوداً
    # يرجع: {success, created, skipped, conflicts}
```

### 6.3 Endpoint للكشف عن التعارض الزمني

**الملف:** [api/routes/management_routes.py](api/routes/management_routes.py)

```python
@mgmt_bp.route("/api/enrollments/check-conflict", methods=["POST"])
def check_conflict():
    """body: {"student_id": 1, "course_id": 5}
    يجلب schedules للمادة الجديدة وكل المواد المسجَّل بها
    ويعيد قائمة التعارضات (إن وجدت)"""
```

### 6.4 تكامل sidebar

في [ui/main_window.py:218-223](ui/main_window.py#L218-L223) ضمن قسم "الطلاب":
```python
("📋  تنزيل المواد",    self.load_course_enrollment),
```

---

## القسم 7 — جدول الدوام الأسبوعي الموحّد (Real Timetable Grid)

> **المشكلة:** حالياً جدول الدوام يُرى صفوفاً صفوفاً في `course_management`. لا يوجد عرض زمني-مكاني شامل يُظهر يوم بيوم كل المحاضرات في كل القاعات.

### 7.1 شاشة "الجدول الأسبوعي" الجديدة

**ملف جديد:** [ui/weekly_timetable.py](ui/weekly_timetable.py)

**التصميم:** جدول HTML-مثل، الصفوف = الأوقات، الأعمدة = الأيام:

```
┌──────────┬─────────────┬─────────────┬─────────────┬──────────┬──────────┐
│  الوقت    │   السبت     │    الأحد    │   الاثنين   │  الثلاثاء│   الأربعاء│
├──────────┼─────────────┼─────────────┼─────────────┼──────────┼──────────┤
│ 08:00 ص  │ CS101       │             │ MATH101     │          │          │
│ 09:00 ص  │ د. أحمد     │             │ د. سارة     │          │          │
│ 09:00 ص  │ قاعة A      │             │ قاعة B      │          │          │
├──────────┼─────────────┼─────────────┼─────────────┼──────────┼──────────┤
│ 10:00 ص  │             │ CS201       │             │ CS301    │          │
│ 11:00 ص  │             │ د. محمد     │             │ د. خالد  │          │
│ 11:30 ص  │             │ قاعة A      │             │ معمل 1   │          │
├──────────┼─────────────┼─────────────┼─────────────┼──────────┼──────────┤
│ ...      │             │             │             │          │          │
└──────────┴─────────────┴─────────────┴─────────────┴──────────┴──────────┘

[فلتر:  ☐ القاعة: الكل ▼   ☐ الدكتور: الكل ▼   ☐ الفرع: الكل ▼]
[عرض: ⊙ كل المحاضرات   ◯ محاضراتي فقط]
```

**العناصر:**
- **شبكة 8 أعمدة × 14 صف**: أيام الأسبوعالستة (مع الأربعاء/الخميس عطلة افتراضية) + عمود الوقت + 14 ساعة (08:00 — 22:00)
- **كل خلية**:
  - لون خلفية فريد لكل مادة (مأخوذ من hash للـ course_code)
  - يعرض: `course_code` + `doctor_name` + `hall_name`
  - النقر المزدوج يفتح حوار تفاصيل المادة
  - النقر بزر اليمين → قائمة سياق (تعديل، حذف، نسخ)
- **فلاتر علوية**: قاعة، دكتور، فرع — تصفّي ما يظهر
- **زر "📥 تصدير PDF"**: يولّد PDF بالجدول (lib: `reportlab` أو HTML→PDF)
- **زر "🖨 طباعة"**: تنسيق طباعة A3 landscape
- **مؤشر "الآن"**: شريط أحمر أفقي يدل على الوقت الحالي (يتحرّك كل دقيقة)

### 7.2 Endpoint للجدول

**الملف:** [api/routes/management_routes.py](api/routes/management_routes.py)

```python
@mgmt_bp.route("/api/timetable", methods=["GET"])
def get_timetable():
    """params: hall_id, doctor_id, branch_id, day_of_week (كلها اختيارية)
    يرجع كل الـ Schedules مع course/doctor/hall بـ JOIN واحد"""
```

### 7.3 تكامل sidebar

في [ui/main_window.py:227-230](ui/main_window.py#L227-L230) ضمن قسم "المواد والقاعات":
```python
("📅  الجدول الأسبوعي", self.load_weekly_timetable),
```

---

## القسم 8 — سيدر بيانات وهمية للتجريب (Demo Mock Data)

> **المشكلة:** لتجربة النظام بشكل واقعي، يجب إعداد عشرات الطلاب، 3-5 دكاترة، عدة مواد وقاعات، وجدول دوام كامل. هذا يأخذ ساعة على الأقل يدوياً.

### 8.1 سكريبت الـ Mock Seeder

**ملف جديد:** [database/seed_demo.py](database/seed_demo.py)

**يُنشئ بيانات تجريبية كاملة:**

| الكيان | العدد | التفاصيل |
|--------|-------|----------|
| **الأقسام (Branches)** | 3 | علوم الحاسوب (CS)، تكنولوجيا المعلومات (IT)، هندسة الشبكات (NET) |
| **القاعات (Halls)** | 5 | A101 (نظري)، A102 (نظري)، B201 (نظري)، Lab1 (عملي)، Lab2 (عملي) |
| **الأجهزة (Devices)** | 5 | DEVICE001-005 مرتبطة بالقاعات + token محسوب تلقائياً + جهاز سكرتيرة |
| **الدكاترة (Doctors)** | 6 | د. أحمد، د. سارة، د. خالد، د. محمد، د. ليلى، د. عمر — كل منهم بـ UID فريد |
| **المواد (Courses)** | 10 | CS101, CS201, CS301, IT101, IT202, NET101, NET202, MATH101, ENG101, PHY101 |
| **الطلاب (Students)** | 30 | 10 لكل قسم، أسماء عربية واقعية، أرقام أكاديمية متسلسلة |
| **التسجيلات (Enrollments)** | ~90 | كل طالب مسجَّل في 3 مواد تتناسب مع قسمه |
| **الجدول (Schedules)** | 10 | جدول دوام أسبوعي كامل، السبت→الثلاثاء، 08:00-15:00 |
| **العطل (Holidays)** | 3 | عطلة سابقة وحالية ومستقبلية للاختبار |
| **الإعدادات (Settings)** | — | `session_timeout_minutes=15` |

**أمثلة على الأسماء:**
```python
ARABIC_FIRST_NAMES = ["أحمد", "محمد", "علي", "سارة", "ليلى", "فاطمة", "خالد", "عمر", "نور", "ياسمين"]
ARABIC_LAST_NAMES = ["العلي", "الحسن", "السيد", "الخطيب", "الزعبي", "النجار", "الكردي"]
```

**التشغيل:**
```bash
python database/seed_demo.py
# المخرَج:
# ✓ تم إنشاء 3 أقسام
# ✓ تم إنشاء 5 قاعات
# ✓ تم إنشاء 5 أجهزة
# ...
# ✓ النظام جاهز للتجريب
```

### 8.2 زر "تحميل بيانات تجريبية" في الإعدادات

**الملف:** [ui/settings_window.py](ui/settings_window.py)

أضف زرين تحت قسم "معلومات النظام":

```python
[🎲  تحميل بيانات تجريبية كاملة]   [🗑  مسح كل البيانات (احتفظ بالمستخدمين)]
```

- **التحميل**: ينفّذ `seed_demo.main()` ويعرض رسالة نجاح.
- **المسح**: يطلب تأكيد قوي → ينفّذ `TRUNCATE` لجميع الجداول عدا `users` و `settings`.

**خط أحمر:** هذه الأزرار **تظهر فقط لمستخدم `admin`** وتحتاج إدخال كلمة السر مرة أخرى للتأكيد.

### 8.3 Endpoints

**الملف:** [api/routes/secretary_routes.py](api/routes/secretary_routes.py)

```python
POST /api/admin/seed-demo    — يستدعي seed_demo.main()
POST /api/admin/wipe-data    — يمسح البيانات (مع تأكيد كلمة السر)
```

كلاهما يتحقق من `user.role == "admin"`.

---

## القسم 9 — التحكم اليدوي بالزمن (Time Override للاختبار)

> **المشكلة:** لاختبار الإغلاق التلقائي، التنبيهات، العطل، أنماط الدوام — يجب الانتظار حقيقياً (دقائق/أيام). نحتاج آلية تجبر النظام يعتقد أن الوقت هو X.

### 9.1 آلية Time Override

**ملف جديد:** [utils/time_provider.py](utils/time_provider.py)

```python
from datetime import datetime, timedelta

_override = {"offset_seconds": 0, "frozen_at": None}

def now():
    """البديل عن datetime.now() في كل النظام"""
    if _override["frozen_at"]:
        return _override["frozen_at"]
    base = datetime.now()
    return base + timedelta(seconds=_override["offset_seconds"])

def today():
    return now().date()

def set_offset(seconds):
    _override["offset_seconds"] = seconds
    _override["frozen_at"] = None

def freeze_at(dt):
    """تجميد الوقت عند datetime معيّن"""
    _override["frozen_at"] = dt

def reset():
    _override["offset_seconds"] = 0
    _override["frozen_at"] = None

def is_overridden():
    return _override["offset_seconds"] != 0 or _override["frozen_at"] is not None
```

### 9.2 استبدال `datetime.now()` في المنطق الحرج

**الملفات المستهدفة:**
- [api/controllers/attendance_controller.py](api/controllers/attendance_controller.py) — `open_session`, `close_session`, `record_attendance`, `auto_close_sessions`
- [api/routes/scanner_routes.py](api/routes/scanner_routes.py) — `process_doctor_scan`, `process_student_scan`
- [utils/date_utils.py](utils/date_utils.py) — `is_session_expired`, `get_current_week`

استبدل `datetime.now()` بـ `time_provider.now()` فقط في الأماكن التي تؤثر على منطق العمل.
**ملاحظة:** اترك `datetime.now()` في اللوغ والتاريخ الصلب (مثل `created_at` في DB).

### 9.3 شاشة "Time Travel" في الإعدادات

**الملف:** [ui/settings_window.py](ui/settings_window.py)

قسم جديد **يظهر فقط في وضع التطوير** (متغيّر `config.DEBUG_MODE = True`):

```
┌─────────────────────────────────────────────────────┐
│ 🧪  وضع الاختبار — التحكم بالزمن                    │
├─────────────────────────────────────────────────────┤
│ الوقت الحالي للنظام:  2026-05-11  14:30:25         │
│                                                      │
│ [⏪ -1 يوم]  [⏪ -1 ساعة]  [⏪ -1 دقيقة]            │
│ [⏩ +1 دقيقة] [⏩ +1 ساعة] [⏩ +1 يوم]              │
│                                                      │
│ تجميد عند:  [2026-05-12]  [10:00]  [✔ جمّد]        │
│                                                      │
│ [♻  إعادة الزمن الحقيقي]                            │
└─────────────────────────────────────────────────────┘
```

### 9.4 Endpoints

**الملف:** [api/routes/secretary_routes.py](api/routes/secretary_routes.py)

```python
GET  /api/dev/time          — يرجع الوقت الحالي + حالة الـ override
POST /api/dev/time/offset   — body: {"seconds": 3600}
POST /api/dev/time/freeze   — body: {"datetime": "2026-05-12T10:00:00"}
POST /api/dev/time/reset    — يعيد إلى الزمن الحقيقي
```

كلها تتحقق من `config.DEBUG_MODE`.

### 9.5 مؤشر "وضع الاختبار" في الشريط العلوي

**الملف:** [ui/main_window.py](ui/main_window.py)

عندما `is_overridden()` يرجع `True`، أضف badge أحمر "🧪 وضع الاختبار" في الشريط العلوي بجانب وقت النظام.

---

## القسم 10 — تنسيق الوقت AM/PM وعرضه

> **المشكلة:** كل الأوقات تُعرض بصيغة 24 ساعة. المستخدم العربي عادة يفضّل `02:30 م` أو `02:30 PM`. كذلك حقول الإدخال للوقت (في schedule_dialog) تتطلب `HH:MM` يدوياً بلا مساعد.

### 10.1 إعداد عام للصيغة

**جدول `settings` (لا حاجة لتعديل الـ schema، فقط أضف key جديد):**
- `time_format` = `"12h"` أو `"24h"` (افتراضي `"12h"`)

### 10.2 دالة تنسيق الوقت

**الملف:** [utils/date_utils.py](utils/date_utils.py)

```python
def format_time(dt_or_time, lang=None, fmt=None):
    """
    dt_or_time: datetime، time، أو string "HH:MM"
    lang: ar أو en (يحدّد ص/م vs AM/PM)
    fmt: 12h أو 24h (يقرأ من Settings إن غاب)
    """
    # 12h ar: "02:30 م"
    # 12h en: "02:30 PM"
    # 24h:    "14:30"
```

استبدل كل `strftime("%H:%M")` و `strftime("%H:%M:%S")` في الـ UI بدالة `format_time()`.

### 10.3 Time Picker جديد (Widget مخصص)

**ملف جديد:** [ui/widgets/time_picker.py](ui/widgets/time_picker.py)

ودجة Tkinter مركَّبة:

```
┌──────────────────────────────┐
│  [02] : [30]  [م ▼]   [⏰]  │
└──────────────────────────────┘
```

- **Spinbox للساعة**: 1-12 في وضع 12h، 0-23 في 24h
- **Spinbox للدقيقة**: 0-59
- **Combobox**: "ص"/"م" أو "AM"/"PM" (يظهر فقط في 12h)
- **زر التقويم 🕐**: يفتح حواراً به ساعة دائرية كبيرة (clock picker)
- **خاصية `.get()` و `.set()`**: ترجع/تستقبل `"HH:MM"` 24h (داخلياً)

**يُستخدم في:**
- `course_management._schedule_dialog` (وقت البدء/الانتهاء)
- إعدادات الجلسة
- التحكم اليدوي بالزمن
- أي مكان آخر يحتاج إدخال وقت

### 10.4 تنسيق العرض في الشاشات

**الملفات المستهدفة:**

| الملف | السطر | التغيير |
|------|------|---------|
| [ui/live_attendance.py:291-294](ui/live_attendance.py#L291-L294) | `t = t.split("T")[-1][:8]` | استبدل بـ `format_time(att["timestamp"])` |
| [ui/main_window.py:334](ui/main_window.py#L334) | `strftime("%Y-%m-%d   %H:%M:%S")` | يحترم `time_format` |
| [ui/recent_scans.py](ui/recent_scans.py) | عمود الوقت | `format_time()` |
| [ui/attendance_report.py](ui/attendance_report.py) | تواريخ الجلسات | `format_time()` |
| [ui/course_management.py](ui/course_management.py) | جدول schedules | `format_time(start_time, end_time)` |

### 10.5 إعداد في شاشة الإعدادات

**الملف:** [ui/settings_window.py](ui/settings_window.py)

قسم "إعدادات العرض":

```
صيغة الوقت:  ⊙ 12 ساعة (ص/م)    ◯ 24 ساعة
```

عند التغيير → `PUT /api/settings/time_format` → الشاشات الموجودة تُعيد القراءة في التحديث التالي (أو re-render فوري).

---

## القسم 11 — تجديد الواجهة الأمامية الشامل (Frontend Overhaul)

> **النتائج من فحص كامل للفرونت:**
>
> 1. **`Segoe UI` ممتاز للإنجليزية ضعيف للعربية** — حروف عربية تبدو نحيفة، الكسرات/الفتحات قد لا تُعرض بدقة.
> 2. **i18n موجودة لكن لا تُستخدم فعلياً** — جميع نصوص UI مكتوبة مباشرة بالعربية في الكود، تغيير اللغة لا يغيّر شيئاً.
> 3. **RTL يدوي ومبعثر** — كل ودجة تضع `anchor="e"`, `justify="right"`, `side=tk.RIGHT` بنفسها — معرّض للأخطاء.
> 4. **بعض النصوص الإنجليزية موجودة في `en.json` لكن العربية المقابلة مفقودة** والعكس — عدم تطابق ~30 مفتاحاً بين اللغتين.

### 11.1 نظام الخطوط متعدد اللغات

**الملف:** [ui/theme.py:77-92](ui/theme.py#L77-L92)

استبدل `FONTS` الثابت بدالة `get_fonts(lang)`:

```python
FONT_FAMILIES = {
    "ar": {
        "primary":   "Tahoma",        # أفضل للعربية على Windows
        "secondary": "Segoe UI",
        "mono":      "Consolas",
    },
    "en": {
        "primary":   "Segoe UI",
        "secondary": "Segoe UI",
        "mono":      "Consolas",
    },
}

FONT_SIZES = {
    "hero":       (24, "bold"),
    "title":      (18, "bold"),
    "subtitle":   (14, "bold"),
    "section":    (13, "bold"),
    "body":       (11, "normal"),
    "body_bold":  (11, "bold"),
    "small":      (10, "normal"),
    "small_bold": (10, "bold"),
    "mono":       (12, "normal"),
    "mono_large": (16, "bold"),
    "stat_value": (28, "bold"),
    "stat_label": (11, "normal"),
    "sidebar_sec": (9, "bold"),
    "sidebar_btn": (11, "normal"),
}

FONT_SCALE = 1.0  # يُضبط من إعدادات المستخدم

def get_fonts():
    lang = get_lang()
    fam = FONT_FAMILIES[lang]["primary"]
    return {
        key: (fam, int(size * FONT_SCALE), weight) if weight != "normal"
             else (fam, int(size * FONT_SCALE))
        for key, (size, weight) in FONT_SIZES.items()
    }

# FONTS متغيّر يُحدَّث عند تغيير اللغة أو الحجم
FONTS = get_fonts()

def reload_fonts():
    global FONTS
    FONTS.clear()
    FONTS.update(get_fonts())
```

**إعداد للمستخدم:** `font_scale` في `settings` (0.85, 1.0, 1.15, 1.30) — صغير/عادي/كبير/كبير جداً.

**شرط:** Tahoma متوفر افتراضياً على Windows. إن أراد المستخدم خطاً أجمل، أضف خيار "Cairo" (محمّل من مجلد `ui/fonts/`).

### 11.2 نظام RTL/LTR مركزي

**ملف جديد:** [ui/rtl_helper.py](ui/rtl_helper.py)

```python
from ui.theme import get_lang
import tkinter as tk

def is_rtl():
    return get_lang() == "ar"

def side_start():
    """الجانب الذي يبدأ منه المستخدم — يمين في RTL، يسار في LTR"""
    return tk.RIGHT if is_rtl() else tk.LEFT

def side_end():
    return tk.LEFT if is_rtl() else tk.RIGHT

def anchor_start():
    return "e" if is_rtl() else "w"

def anchor_end():
    return "w" if is_rtl() else "e"

def text_justify():
    return "right" if is_rtl() else "left"

def grid_column_start(total_cols):
    """في RTL، العمود 0 على اليمين"""
    return (total_cols - 1) if is_rtl() else 0
```

**استخدام:**
```python
from ui.rtl_helper import side_start, anchor_start

tk.Label(parent, text="الاسم").pack(side=side_start(), anchor=anchor_start())
```

**التعديل المطلوب:** تمرير على كل ملفات الـ UI وتبديل:
- `side=tk.RIGHT` → `side=side_start()` حيث "البداية"
- `side=tk.LEFT` → `side=side_end()` حيث "النهاية"
- `anchor="e"` → `anchor=anchor_start()`
- `justify="right"` → `justify=text_justify()`

**استثناء:** الأرقام والـ ID والوقت تبقى دائماً مع `side=tk.LEFT` (نوعها LTR طبيعياً).

### 11.3 i18n فعلي على كل النصوص

**الملف:** [ui/i18n.py](ui/i18n.py)

**تحسين الدالة `t()`:**
- لما المفتاح غير موجود، تُسجّله في `data/missing_translations.log` (لتسهيل التحديث لاحقاً).

**تمرير على كل ملفات UI:**

| الملف | النصوص العربية المباشرة | الإجراء |
|------|--------------------------|---------|
| [ui/student_management.py](ui/student_management.py) | ~80 سلسلة | لكل سلسلة: أضف مفتاحاً لـ `ar.json` + `en.json`، استبدل `text="..."` بـ `text=t("key")` |
| [ui/course_management.py](ui/course_management.py) | ~60 سلسلة | نفس الإجراء |
| [ui/doctor_management.py](ui/doctor_management.py) | ~50 سلسلة | نفس الإجراء |
| [ui/hall_management.py](ui/hall_management.py) | ~30 سلسلة | نفس الإجراء |
| [ui/attendance_report.py](ui/attendance_report.py) | ~40 سلسلة | نفس الإجراء |
| [ui/live_attendance.py](ui/live_attendance.py) | ~20 سلسلة | نفس الإجراء |
| [ui/alerts_panel.py](ui/alerts_panel.py) | ~30 سلسلة | نفس الإجراء |
| [ui/settings_window.py](ui/settings_window.py) | ~40 سلسلة | نفس الإجراء |
| [ui/main_window.py](ui/main_window.py) | ~25 سلسلة | نفس الإجراء |
| [ui/login_window.py](ui/login_window.py) | ~10 سلاسل | نفس الإجراء |
| [ui/excel_import.py](ui/excel_import.py) | ~15 سلسلة | نفس الإجراء |
| [ui/rfid_scanner_dialog.py](ui/rfid_scanner_dialog.py) | ~15 سلسلة | نفس الإجراء |
| [ui/recent_scans.py](ui/recent_scans.py) | ~15 سلسلة | نفس الإجراء |

**الحجم الإجمالي:** ~430 سلسلة. **استراتيجية الترجمة:**
- مفاتيح بنمط `namespace.key` (مثل `student.add`, `student.delete`).
- بعد إضافتها، تحقّق أن `ar.json` و `en.json` لهما **نفس المفاتيح بالضبط** (سكريبت تحقق: [scripts/check_i18n.py](scripts/check_i18n.py)).

### 11.4 إعادة بناء فعلي عند تغيير اللغة

**المشكلة الحالية:** [ui/main_window.py:305-311](ui/main_window.py#L305-L311) `_toggle_lang` يحفظ التفضيل فقط ويطلب من المستخدم إعادة التشغيل.

**الحل:** بعد `set_lang()`، نادِ `_rebuild_ui()` (موجودة بالفعل لتبديل الـ theme — وسّعها لتشمل تحميل ترجمات جديدة).

```python
def _toggle_lang(self):
    new_lang = "en" if get_lang() == "ar" else "ar"
    set_lang(new_lang)
    save_prefs(lang=new_lang)
    reload_fonts()  # خطوط جديدة
    self._rebuild_ui()  # إعادة بناء كل الواجهة
```

### 11.5 تحسين الألوان والأشكال

**النظام الحالي جيد لكن يفتقر إلى:**

#### أ. ألوان معنوية أكثر دقة
**الملف:** [ui/theme.py:17-67](ui/theme.py#L17-L67)

أضف:
```python
"present_bg":     "#dcfce7",   # خلفية الحاضر (في الجداول)
"absent_bg":      "#fee2e2",   # خلفية الغائب
"late_bg":        "#fef3c7",   # خلفية المتأخر
"justified_bg":   "#dbeafe",   # خلفية المُبرَّر
"online":         "#10b981",
"offline":        "#6b7280",
"pending":        "#f59e0b",
```

#### ب. أشكال موحّدة
**ملف جديد:** [ui/widgets/cards.py](ui/widgets/cards.py)

ودجات قابلة لإعادة الاستخدام:
- `StatCard(parent, icon, value, label, color)` — بطاقة الإحصائية
- `InfoCard(parent, title, content, color)` — بطاقة معلومات
- `StatusBadge(parent, text, status)` — شارة حالة (present/absent/online)
- `ActionButton(parent, icon, text, command, variant)` — زر بأنماط (primary/success/danger/ghost)
- `EmptyState(parent, icon, message, action_btn)` — حالة فارغة
- `SectionHeader(parent, title, subtitle, action)` — رأس قسم
- `Pill(parent, text, color)` — حبّة ملوّنة (للـ tags والـ filters)

#### ج. أيقونات موحّدة
بدل الإيموجي العشوائية في الأكواد، أنشئ:

**ملف جديد:** [ui/icons.py](ui/icons.py)

```python
ICONS = {
    "student":     "👨‍🎓",
    "doctor":      "👨‍🏫",
    "course":      "📚",
    "hall":        "🏛",
    "schedule":    "📅",
    "attendance":  "✅",
    "absent":      "❌",
    "late":        "⏰",
    "alert":       "🔔",
    "settings":    "⚙",
    "backup":      "💾",
    "search":      "🔍",
    "add":         "➕",
    "edit":        "✏",
    "delete":      "🗑",
    "save":        "💾",
    "cancel":      "✖",
    "refresh":     "🔄",
    "export":      "📤",
    "import":      "📥",
    "rfid":        "📡",
    "wifi_on":     "📶",
    "wifi_off":    "📵",
    "session_on":  "🟢",
    "session_off": "🔴",
}
```

استخدم `ICONS["student"]` بدل الإيموجي المباشرة.

### 11.6 RTL في مكوّنات معقدة

**Treeview في RTL:**
- المشكلة: ترتيب الأعمدة في Tkinter Treeview يبقى من اليسار حتى لو الـ headers عربية.
- الحل: عند `is_rtl()` اعكس ترتيب الـ columns عند الإنشاء.

**Scrollbar في RTL:**
- المشكلة: الـ Scrollbar افتراضياً على اليمين، في RTL يجب أن يكون على اليسار.
- الحل: في `is_rtl()` ضع `vsb.pack(side=tk.LEFT, fill=tk.Y)`.

**Combobox/Entry محاذاة:**
- في `is_rtl()` ضع `justify="right"` و `xscrollcommand` معكوس.

### 11.7 تجربة المستخدم (UX) أصغر التحسينات

**ملاحظات من فحص الكود:**

| المشكلة | الإصلاح |
|---------|---------|
| Treeview ارتفاع الصف 32 بكسل قد يكون قليلاً مع خط Tahoma كبير | اضبط `rowheight` تبعاً لـ `FONT_SCALE` |
| لا توجد رسائل تأكيد بعد العمليات الناجحة (silent success) | أضف toast/notification صغير (`ui/widgets/toast.py`) |
| Tooltip غير موجود | أضف ودجة Tooltip بسيطة (تظهر عند hover لـ 1 ثانية) |
| لا يوجد loading indicator | أضف Spinner بسيط في الأماكن التي تنتظر API |
| الـ Toplevels ليست مركزية | عند فتح حوار، احسب موقعه ليكون وسط الـ root |
| رسائل messagebox عادية بدون theme | استبدل بـ `themed_message()` يحترم الألوان |

### 11.8 سكريبت فحص اتساق الترجمة

**ملف جديد:** [scripts/check_i18n.py](scripts/check_i18n.py)

```python
"""تفحص أن ar.json و en.json لهما نفس المفاتيح بالضبط."""
import json

with open("ui/locales/ar.json", encoding="utf-8") as f:
    ar = set(json.load(f).keys())
with open("ui/locales/en.json", encoding="utf-8") as f:
    en = set(json.load(f).keys())

missing_in_en = ar - en
missing_in_ar = en - ar

if missing_in_en:
    print(f"❌ مفقود من en.json: {sorted(missing_in_en)}")
if missing_in_ar:
    print(f"❌ مفقود من ar.json: {sorted(missing_in_ar)}")
if not missing_in_ar and not missing_in_en:
    print("✓ الترجمات متطابقة")
```

شغّله قبل كل commit.

---

## ملخص الملفات (محدَّث)

### ملفات جديدة (22)

| # | الملف | الوصف | القسم |
|---|------|------|-------|
| 1 | [ui/holidays_panel.py](ui/holidays_panel.py) | شاشة إدارة العطل (إن لزم — موجود جزئياً بإعدادات) | 2.1 |
| 2 | [ui/backup_panel.py](ui/backup_panel.py) | شاشة Backup/Restore | 2.4 |
| 3 | [README.md](README.md) | دليل التشغيل والنشر | 3.3 |
| 4 | [requirements.txt](requirements.txt) | حزم Python المطلوبة | 3.2 |
| 5 | [run.bat](run.bat) | سكريبت تشغيل Windows | 3.1 |
| 6 | [run.sh](run.sh) | سكريبت تشغيل Linux/Mac | 3.1 |
| 7 | [database/migrations/001_add_indexes.py](database/migrations/001_add_indexes.py) | ترحيل لإضافة الفهارس | 4.2 |
| 8 | [ui/course_enrollment.py](ui/course_enrollment.py) | **شاشة تنزيل المواد** | 6.1 |
| 9 | [ui/weekly_timetable.py](ui/weekly_timetable.py) | **جدول الدوام الأسبوعي** | 7.1 |
| 10 | [database/seed_demo.py](database/seed_demo.py) | **سيدر بيانات وهمية** | 8.1 |
| 11 | [utils/time_provider.py](utils/time_provider.py) | **آلية التحكم بالزمن** | 9.1 |
| 12 | [utils/date_utils.py](utils/date_utils.py) (تعديل) | `format_time()` مع AM/PM | 10.2 |
| 13 | [ui/widgets/time_picker.py](ui/widgets/time_picker.py) | **Time Picker بـ AM/PM** | 10.3 |
| 14 | [ui/rtl_helper.py](ui/rtl_helper.py) | **نظام RTL مركزي** | 11.2 |
| 15 | [ui/widgets/cards.py](ui/widgets/cards.py) | بطاقات وودجات موحّدة | 11.5ب |
| 16 | [ui/icons.py](ui/icons.py) | أيقونات موحّدة | 11.5ج |
| 17 | [ui/widgets/toast.py](ui/widgets/toast.py) | إشعارات toast | 11.7 |
| 18 | [ui/widgets/tooltip.py](ui/widgets/tooltip.py) | tooltip بسيط | 11.7 |
| 19 | [ui/widgets/spinner.py](ui/widgets/spinner.py) | loading spinner | 11.7 |
| 20 | [ui/widgets/themed_message.py](ui/widgets/themed_message.py) | messageboxes ملوَّنة | 11.7 |
| 21 | [scripts/check_i18n.py](scripts/check_i18n.py) | فحص اتساق الترجمات | 11.8 |
| 22 | [ui/fonts/](ui/fonts/) | مجلد لخطوط إضافية (Cairo اختياري) | 11.1 |

### ملفات معدَّلة (15)

| # | الملف | التعديل | الأقسام |
|---|------|---------|---------|
| 1 | [api/controllers/attendance_controller.py](api/controllers/attendance_controller.py) | `check_attendance_alerts` + سجلات absent + `time_provider.now()` | 1.1, 1.4, 9.2 |
| 2 | [api/routes/scanner_routes.py](api/routes/scanner_routes.py) | doctor↔schedule check + log rotation + time_provider | 1.2, 3.4, 9.2 |
| 3 | [api/routes/secretary_routes.py](api/routes/secretary_routes.py) | endpoints تصحيح + Backup + Time Dev + Seed Demo | 1.3, 2.4, 8.3, 9.4 |
| 4 | [api/routes/management_routes.py](api/routes/management_routes.py) | `students/stats` + `enrollments/bulk` + `enrollments/check-conflict` + `timetable` | 2.2, 6.2, 6.3, 7.2 |
| 5 | [database/models.py](database/models.py) | فهارس | 4.1 |
| 6 | [ui/main_window.py](ui/main_window.py) | sidebar items + rebuild_ui عند اللغة + badge وضع الاختبار | 6.4, 7.3, 9.5, 11.4 |
| 7 | [ui/student_management.py](ui/student_management.py) | StudentStatsDialog + i18n + RTL | 2.2, 11.2, 11.3 |
| 8 | [ui/attendance_report.py](ui/attendance_report.py) | SessionDetailsDialog + format_time + i18n + RTL | 2.3, 10.4, 11.2, 11.3 |
| 9 | [ui/doctor_management.py](ui/doctor_management.py) | DoctorLecturesDialog + i18n + RTL | 2.5, 11.2, 11.3 |
| 10 | [ui/course_management.py](ui/course_management.py) | استخدام TimePicker + i18n + RTL | 10.3, 11.2, 11.3 |
| 11 | [ui/settings_window.py](ui/settings_window.py) | إعدادات الوقت + Demo data + Time Dev + i18n | 8.2, 9.3, 10.5, 11.3 |
| 12 | [ui/live_attendance.py](ui/live_attendance.py) | format_time + i18n + RTL | 10.4, 11.2, 11.3 |
| 13 | [ui/theme.py](ui/theme.py) | get_fonts(lang) + ألوان حالات + FONT_SCALE | 11.1, 11.5أ |
| 14 | [ui/i18n.py](ui/i18n.py) | logging مفاتيح مفقودة | 11.3 |
| 15 | [ui/locales/ar.json](ui/locales/ar.json) + [ui/locales/en.json](ui/locales/en.json) | ~430 مفتاح جديد متطابق | 11.3 |

---

## Verification (التحقق من العمل)

### اختبار 1 — توليد التنبيهات تلقائياً

1. سجِّل طالباً في مادة.
2. أنشئ 4 جلسات للمادة (يمكن يدوياً عبر فتح/إغلاق جلسة الدكتور).
3. لا تسجِّل حضور للطالب في أي منها.
4. بعد إغلاق الجلسة الرابعة → افتح "التنبيهات".
5. **متوقع:** تنبيه `4_absences` للطالب في تلك المادة.

### اختبار 2 — ربط الدكتور بمادة محددة

1. أنشئ قاعتين، ومادتين تستخدمان نفس القاعة في نفس اليوم لكن دكتورين مختلفين.
2. مرّر بطاقة الدكتور الأول → يجب أن تُفتح الجلسة لمادته فقط.
3. مرّر بطاقة الدكتور الثاني → يجب أن تُفتح جلسة ثانية لمادته (إذا لم تتعارض).
4. مرّر بطاقة دكتور لا يدرّس في تلك القاعة اليوم → يجب أن يردّ السيرفر `no_matching_schedule` + LED أحمر.

### اختبار 3 — إدارة العطل

1. أضف عطلة في تاريخ اليوم من شاشة العطل.
2. مرّر بطاقة دكتور → يجب أن يردّ السيرفر بـ "اليوم عطلة..." (المنطق موجود في [api/controllers/attendance_controller.py:17](api/controllers/attendance_controller.py#L17)).
3. احذف العطلة → جرب فتح الجلسة من جديد → يجب أن تُفتح.

### اختبار 4 — Backup/Restore

1. أنشئ نسخة احتياطية من شاشة Backup.
2. احذف بعض البيانات (طالب مثلاً).
3. استعد من النسخة الاحتياطية.
4. أعد تشغيل الخادم.
5. **متوقع:** الطالب المحذوف عاد إلى قاعدة البيانات.

### اختبار 5 — التصحيح اليدوي للحضور

1. أغلق جلسة تركت فيها طالباً بحالة "absent".
2. افتح "تفاصيل الجلسة" من تقارير الحضور.
3. اضغط "إضافة حاضر يدوياً" → اختر الطالب → أضف.
4. **متوقع:** الطالب انتقل من قائمة الغائبين إلى الحاضرين.

### اختبار 6 — إحصائيات الطالب

1. سجِّل طالباً في 3 مواد.
2. اعمل جلسات بنسب حضور مختلفة (مثلاً: 100%، 60%، 30%).
3. افتح "إحصائيات الطالب".
4. **متوقع:** 3 صفوف بألوان أخضر، أصفر، أحمر مع النسب المئوية الصحيحة.

### اختبار 7 — التكامل الكامل

1. شغّل `run.bat`.
2. سجِّل دخول كـ admin.
3. استورد قالب Excel الكامل.
4. شغّل NodeMCU في القاعة (الواقعية أو محاكاة).
5. أجرِ سيناريو كامل: دكتور يفتح، 3 طلاب يحضرون، 1 طالب لا يحضر، الدكتور يغلق.
6. تحقق:
   - سجلات الحضور تظهر 3 present + 1 absent.
   - بعد إغلاق الجلسة، نسبة الطالب الغائب تنخفض.
   - إذا تكرّر الغياب 4 مرات → ينشأ تنبيه تلقائياً.

### اختبار 8 — تنزيل المواد للطلاب

1. شغّل النظام وادخل بحساب admin.
2. افتح "تنزيل المواد" من sidebar.
3. اختر طالباً → تأكد ظهور المواد المسجَّل بها والمتاحة في القائمتين.
4. اختر 3 مواد جديدة + اضغط "نزّل المختار".
5. **متوقع:** تظهر رسالة "تم تسجيل 3 مواد" + تنتقل الـ 3 إلى قائمة المسجَّل بها.
6. حاول إضافة مادة تتعارض زمنياً مع مادة موجودة → **متوقع:** تنبيه تعارض أحمر.
7. احذف مادة → تأكد من اختفائها وإعادتها للقائمة الأخرى.

### اختبار 9 — جدول الدوام الأسبوعي

1. افتح "الجدول الأسبوعي".
2. تأكد ظهور كل المحاضرات في الشبكة (يوم/وقت).
3. كل مادة بلون فريد. تنسيق الأوقات يحترم إعداد 12h/24h.
4. فلتر بدكتور معيّن → فقط محاضراته تظهر.
5. تأكد من ظهور شريط أحمر "الآن" عند الوقت الحالي.
6. صدّر PDF → تحقق من تنسيق الجدول.

### اختبار 10 — Mock Seeder

1. على قاعدة بيانات فارغة، شغّل `python database/seed_demo.py`.
2. **متوقع:** 30 طالب، 6 دكاترة، 10 مواد، 5 قاعات، 5 أجهزة، ~90 enrollment، 10 schedules.
3. شغّل النظام → تصفّح الشاشات → تأكد من وجود البيانات الواقعية.
4. اضغط "مسح كل البيانات" من الإعدادات → تأكد من حذفها (مع بقاء admin).

### اختبار 11 — Time Travel للاختبار

1. فعّل `DEBUG_MODE = True` في config.
2. افتح إعدادات → قسم "وضع الاختبار".
3. اضغط "⏩ +1 ساعة" 16 مرة (لتجاوز وقت الجلسة).
4. **متوقع:** الجلسة النشطة تُغلَق تلقائياً (لأن `is_session_expired` يقرأ الوقت الجديد).
5. جمّد الزمن عند يوم عطلة → مرّر بطاقة دكتور → **متوقع:** يردّ "اليوم عطلة".
6. اضغط "♻ إعادة الزمن الحقيقي" → تأكد من رجوع الوقت الطبيعي.

### اختبار 12 — AM/PM وصيغ الوقت

1. اضبط `time_format = "12h"` من الإعدادات.
2. افتح "الحضور المباشر" → تأكد أن الأوقات تظهر `02:30 م`.
3. غيّر إلى `24h` → الشاشة نفسها تعرض `14:30`.
4. افتح "إضافة جدول" → تأكد من `TimePicker` يعرض ص/م في 12h والـ Spinbox 1-12.
5. غيّر إلى الإنجليزية → AM/PM بدل ص/م.

### اختبار 13 — RTL + i18n + الخطوط

**RTL:**
1. في وضع `ar` تأكد:
   - الـ sidebar على اليمين، المحتوى على اليسار
   - النصوص محاذية لليمين
   - الـ Scrollbar على اليسار (في Treeviews)
   - الأرقام والأوقات تبقى LTR داخل النص

**LTR:**
2. غيّر إلى `en` → كل شيء ينعكس:
   - sidebar على اليسار، المحتوى على اليمين
   - نصوص محاذية لليسار
   - Scrollbar على اليمين

**i18n:**
3. في كل شاشة، غيّر اللغة وتأكد أن كل النص (أزرار، عناوين، tooltips، رسائل) ينتقل.
4. شغّل `python scripts/check_i18n.py` → يجب أن تطبع "✓ الترجمات متطابقة".
5. افتح `data/missing_translations.log` → يجب أن يكون فارغاً.

**الخطوط:**
6. في `ar` تأكد من الخط Tahoma (أو الذي اخترته للعربية) — الحروف العربية واضحة.
7. غيّر `font_scale` إلى 1.30 → كل النصوص تكبر، الـ rowheight يتكيّف.
8. غيّر إلى 0.85 → الخطوط أصغر دون كسر الـ layout.

---

## التوسعات المستقبلية (خارج نطاق Plan03)

هذه نقاط قد تُعالَج في Plan04 إذا لزم الأمر — ليست ضرورية للنظام الأساسي:

- **JWT Authentication**: استبدال نظام تمرير `_role` كـ query param بـ JWT tokens.
- **Test Suite**: pytest للـ scan flow الحرج (doctor open → student scan → close → alerts).
- **Audit Log**: تتبّع كل تغيير على البيانات (من غيّر ماذا متى).
- **Late Status**: تمييز "متأخر" عن "حاضر" بناءً على عتبة زمنية من وقت بدء الجلسة.
- **Email/SMS Notifications**: تنبيهات للطلاب عند الاقتراب من حدّ الغياب.
- **Initial Setup Wizard**: معالج إعداد لأول تشغيل (إنشاء admin، استيراد بيانات أولية، تكوين الشبكة).
- **HTTPS Support**: شهادة محلية للاتصال المشفّر بين NodeMCU والسيرفر.
- **PDF Reports**: تقارير PDF رسمية بجانب Excel.

---

## ترتيب التنفيذ المقترح (محدَّث — 7 أيام)

**اليوم 1 — Backend الحرج (دقائق-ساعة):**
1. القسم 1.1 — auto alerts بعد إغلاق الجلسة
2. القسم 1.2 — doctor↔schedule.course validation
3. القسم 1.4 — توليد سجلات absent تلقائياً
4. القسم 4.1 — فهارس DB
5. القسم 9.1 + 9.2 — `time_provider.py` واستبدال `datetime.now()`

**اليوم 2 — Endpoints الجديدة:**
6. القسم 1.3 — manual attendance endpoints
7. القسم 2.2 — `/api/students/<id>/stats`
8. القسم 2.4 — backup endpoints
9. القسم 6.2 + 6.3 — `enrollments/bulk` + `check-conflict`
10. القسم 7.2 — `/api/timetable`
11. القسم 8.3 — `/api/admin/seed-demo` + `/api/admin/wipe-data`
12. القسم 9.4 — endpoints وضع الاختبار

**اليوم 3 — Mock Seeder + Demo Data:**
13. القسم 8.1 — كتابة `seed_demo.py` بكل البيانات الوهمية
14. اختبار: `python database/seed_demo.py` يولّد 30 طالب + 6 دكاترة + 10 مواد + جدول كامل

**اليوم 4 — البنية التحتية للواجهة (Foundation):**
15. القسم 11.1 — `get_fonts()` متعدد اللغات + `FONT_SCALE`
16. القسم 11.2 — `ui/rtl_helper.py`
17. القسم 11.5أ — ألوان الحالات الجديدة في theme
18. القسم 11.5ج — `ui/icons.py`
19. القسم 11.5ب — widgets موحّدة في `ui/widgets/`
20. القسم 11.7 — toast + tooltip + spinner + themed_message
21. القسم 10.2 — دالة `format_time(lang, fmt)` في `date_utils`
22. القسم 10.3 — ودجة `TimePicker` مع AM/PM

**اليوم 5 — i18n الفعلي (الأكبر):**
23. القسم 11.3 — تمرير على كل ملفات UI (13 ملف) واستبدال النصوص العربية بـ `t()` + إضافة مفاتيح للـ JSON
24. القسم 11.4 — `_toggle_lang` يعيد بناء الواجهة فوراً
25. القسم 11.8 — `scripts/check_i18n.py` ثم تشغيله للتأكد من تطابق المفاتيح

**اليوم 6 — الشاشات الجديدة:**
26. القسم 6.1 — `ui/course_enrollment.py` (تنزيل المواد)
27. القسم 7.1 — `ui/weekly_timetable.py` (جدول الدوام)
28. القسم 2.2 — `StudentStatsDialog` في student_management
29. القسم 2.3 — `SessionDetailsDialog` في attendance_report
30. القسم 2.5 — `DoctorLecturesDialog` في doctor_management
31. القسم 2.4 — `ui/backup_panel.py`
32. القسم 8.2 — أزرار Demo Data في settings_window
33. القسم 9.3 + 9.5 — Time Travel UI + badge وضع الاختبار
34. القسم 10.4 + 10.5 — تطبيق `format_time()` على كل الشاشات + إعداد الصيغة
35. القسم 11.6 — RTL في Treeview و Scrollbar (احتياطات خاصة)

**اليوم 7 — التشغيل، التوثيق، الاختبار النهائي:**
36. القسم 3.1 — `run.bat` + `run.sh`
37. القسم 3.2 — `requirements.txt`
38. القسم 3.3 — `README.md`
39. القسم 3.4 — log rotation للـ scan_debug.log
40. تشغيل كل اختبارات التحقق (1-13 أدناه)
41. تجربة سيناريو محاضرة كاملة مع NodeMCU حقيقي

**الحجم الإجمالي المقدّر:** ~3000-3500 سطر جديد عبر 37 ملفاً (22 جديد + 15 معدَّل).
