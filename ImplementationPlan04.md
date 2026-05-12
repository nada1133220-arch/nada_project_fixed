# ImplementationPlan04 — توسيع شامل لنظام الحضور NADA

> **ملاحظة**: هذه نسخة العمل في `~/.claude/plans/`. بعد الموافقة، يمكن نسخها إلى `ImplementationPlan04.md` في جذر المشروع.

---

## 1. السياق (Context)

نظام `nada_project_fixed` هو تطبيق Python/Tkinter لإدارة حضور الجامعة يستخدم بطاقات RFID. الكشف أظهر مشاكل ونواقص جوهرية:

- **ترجمة ناقصة**: في `ui/course_management.py` تُستخدم 60+ مفتاح بصيغة `course.*` غير موجودة في `ui/locales/ar.json` و `ui/locales/en.json` (تظهر كأكواد بدل النصوص).
- **`ui/course_enrollment.py` بائس**: لا يستورد `t()` أصلاً، كل النصوص hard-coded بالعربية، آلية الاختيار بسيطة (TreeView فقط) ولا تدعم بحثاً أو فلاتر.
- **لا توجد واجهة بصرية لإضافة مواد للجدول**: الإضافة الحالية عبر Dialog فقط في `course_management.py`. الجدول الأسبوعي `weekly_timetable.py` للعرض فقط.
- **لا يوجد إعداد لمحاكاة الوقت**: ملف `utils/time_provider.py` يدعم `freeze_at()` و `set_offset()` برمجياً لكن لا توجد واجهة لاستخدامها.
- **لا توجد تبويبة Logs للحضور**: السجلات تُكتب في `data/scan_debug.log` فقط، بدون بحث/تصفية، والبطاقات الخاطئة لا تُحفظ بشكل قابل للاستعلام في قاعدة البيانات.
- **واجهات تعديل دكتور/طالب ناقصة**: لا تعرض الاسم المفصّل (first_name/father_name/...)، لا تعرض القسم، ولا تعرض حالة البطاقة الحالية (دائمة/مؤقتة). تعديل UID موجود لكن واجهته مربكة.
- **شاشة تسجيل الدخول**: الزر معقول الحجم لكن غير بارز بصرياً (نفس عرض النموذج فقط، بدون أيقونة)، وملاحظة `t("login.exit")` بدون مفتاح ترجمة فعلي.
- **`database/seed_demo.py` موجود لكن**: يستخدم `card_S001` كـ UID نصياً ويُمرّره كأنه `hashed_uid`؛ هذا مخالف لتدفق الإنتاج، وليس واضحاً للمستخدم أنها placeholders قابلة للاستبدال.

**الهدف**: حل كل هذه النقاط بحُزَم عمل متماسكة قابلة للاختبار.

---

## 2. تعديلات قاعدة البيانات

### 2.1 جدول جديد: `ScanLog` (`database/models.py`)

```python
class ScanLog(Base):
    """سجل كل محاولات مسح البطاقات (ناجحة وفاشلة)."""
    __tablename__ = "scan_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    hashed_uid = Column(String(255), nullable=True, index=True)  # nullable إذا لم نقرأ UID
    raw_uid_hint = Column(String(50), nullable=True)  # آخر 4 خانات للعرض (بدون فك التشفير)
    device_id = Column(String(100), nullable=True, index=True)
    hall_id = Column(Integer, ForeignKey("halls.id"), nullable=True, index=True)
    scan_type = Column(String(20), nullable=False)  # 'doctor_open' | 'doctor_close' | 'student_in' | 'unknown_card' | 'wrong_hall' | 'no_session' | 'expired_card'
    success = Column(Boolean, default=False, nullable=False, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=True, index=True)
    doctor_id = Column(Integer, ForeignKey("doctors.id"), nullable=True, index=True)
    session_id = Column(Integer, ForeignKey("attendance_sessions.id"), nullable=True)
    error_reason = Column(String(200), nullable=True)  # نص قصير: "no_active_session", "card_expired", ...

    hall = relationship("Hall")
    student = relationship("Student")
    doctor = relationship("Doctor")
```

**ملاحظات**:
- نُسجّل `hashed_uid` فقط (لا نخزّن UID خام). `raw_uid_hint` يحفظ آخر 4 خانات للعرض كما يحدث في `register-card`.
- مؤشرات على `timestamp`, `hall_id`, `student_id`, `doctor_id`, `scan_type` لدعم البحث.
- سيُملأ من داخل `api/routes/scanner_routes.py` في كل نقطة قرار.

### 2.2 لا حاجة لجداول إضافية أخرى. الإعدادات الجديدة (وقت محاكاة) تستخدم جدول `Setting` القائم بمفاتيح:
- `sim_time_mode` = `off` | `freeze` | `offset`
- `sim_time_frozen_at` = `2026-05-12T08:00:00`
- `sim_time_offset_seconds` = `0`

### 2.3 Migration ملف جديد
**ملف**: `database/migrations/002_add_scan_logs.py`
- ينشئ جدول `scan_logs` إذا لم يكن موجوداً (CREATE TABLE IF NOT EXISTS).
- يضيف الإعدادات الثلاثة بقيم افتراضية إن لم تكن موجودة.
- يُستدعى من `database/__init__.py` (تشغيل المايقريشن عند الإقلاع).

---

## 3. تعديلات Backend (API + Controllers)

### 3.1 توسعة `api/routes/scanner_routes.py`
في كل مسار قرار داخل `/api/scan`، استدعِ دالة helper جديدة:

```python
def _log_scan(session, scan_type, success, *, hashed_uid=None, raw_uid_hint=None,
              device_id=None, hall_id=None, student_id=None, doctor_id=None,
              session_id=None, error_reason=None):
    log = ScanLog(scan_type=scan_type, success=success, hashed_uid=hashed_uid,
                  raw_uid_hint=raw_uid_hint, device_id=device_id, hall_id=hall_id,
                  student_id=student_id, doctor_id=doctor_id, session_id=session_id,
                  error_reason=error_reason)
    session.add(log)
    session.commit()
```

**أماكن الاستدعاء** (داخل `/api/scan`):
- بطاقة دكتور → فتح جلسة: `scan_type="doctor_open"`, `success=True`, `doctor_id`, `session_id`.
- بطاقة دكتور → إغلاق جلسة: `scan_type="doctor_close"`, `success=True`.
- بطاقة طالب → حضور: `scan_type="student_in"`, `success=True`, `student_id`, `session_id`.
- بطاقة غير معروفة: `scan_type="unknown_card"`, `success=False`, `error_reason="card_not_registered"`.
- طالب بدون جلسة نشطة: `scan_type="no_session"`, `success=False`.
- بطاقة منتهية: `scan_type="expired_card"`, `success=False`.
- بطاقة دكتور في قاعة غير مجدولة له: `scan_type="wrong_hall"`, `success=False`.

### 3.2 مسارات جديدة في `api/routes/management_routes.py`

```python
GET  /api/scan-logs?from=YYYY-MM-DD&to=YYYY-MM-DD&hall_id=&student_id=&doctor_id=&q=&success=&page=1&per_page=50
GET  /api/scan-logs/halls-today        # تجميع log اليوم لكل قاعة (عداد نجاح/فشل)
```

تُرجع: قائمة sجلات + عناصر مرتبطة (اسم الطالب/الدكتور/القاعة) + pagination.

### 3.3 مسارات الإعدادات / محاكاة الوقت

ملف جديد: `api/routes/settings_routes.py` (أو إضافة لـ `management_routes`):

```python
GET  /api/settings                     # كل الإعدادات
POST /api/settings                     # تحديث مفاتيح متعددة
POST /api/settings/sim-time            # body: {"mode": "freeze"|"offset"|"off", "frozen_at": "...", "offset_seconds": N}
POST /api/settings/sim-time/reset      # إعادة للوقت الحقيقي
```

كل تغيير محاكاة وقت يحفظ بالـ DB ويستدعي:
- `time_provider.freeze_at(dt)` أو `time_provider.set_offset(seconds)` أو `time_provider.reset()`.

عند إقلاع `api/app.py` نقرأ هذه المفاتيح ونطبّقها على `time_provider` لاستمرار الحالة بعد إعادة التشغيل.

### 3.4 مسارات الجدول البصري (Visual Schedule)

موجود فعلاً: `POST /api/schedules`, `DELETE /api/schedules/<id>`. نحتاج إضافة:

```python
PUT  /api/schedules/<id>               # تعديل day_of_week / start_time / end_time / hall_id
GET  /api/schedules/conflicts          # body: course_id, hall_id, day, start, end (للتحقق قبل الإضافة)
```

التحقق من التعارض: لا يجوز وجود مادة أخرى في نفس القاعة في نفس الفترة + لا تعارض في جدول طلاب المادة.

### 3.5 مسارات تنزيل المواد (Enrollment) — موجودة لكن ناقصة UI

موجود:
- `GET /api/enrollments?student_id=&course_id=`
- `POST /api/enrollments`, `POST /api/enrollments/bulk`
- `POST /api/enrollments/check-conflict`
- `DELETE /api/enrollments/<id>`

نضيف helper جديد:
```python
GET  /api/students/<student_id>/courses-detailed
# يرجع: المواد المسجلة + إجمالي الساعات الأسبوعية + قائمة الجداول المرتبطة
```

---

## 4. تعديلات الـ UI

### 4.1 إصلاح `ui/login_window.py` — تحسين الزر

**التغييرات**:
- زيادة `padx` للزر إلى 40 (الحالي 0) لإبرازه.
- إضافة أيقونة قبل النص: `text=f"🔓  {t('login')}"`.
- `font` أكبر: من `FONTS["body_bold"]` إلى font مخصص أكبر (مثلاً `("Segoe UI", 13, "bold")`).
- زيادة `pady` من 12 إلى 14.
- إضافة hover effect عبر `<Enter>` و `<Leave>` bindings لتغيير اللون.
- توسيع البطاقة من `400x480` إلى `420x520` لراحة بصرية.
- استبدال `text=t("login.exit")` بـ `text=t("exit")` (المفتاح `exit` موجود فعلاً).
- إضافة مفتاح `login.exit` إلى `ar.json`/`en.json` كاحتياط.

### 4.2 إصلاح `ui/course_enrollment.py` — إعادة كتابة

**المشكلات**:
- لا يستورد `t()`.
- نصوص hard-coded.
- لا يوجد بحث في الطلاب أو المواد.
- لا توضح للمستخدم اسم القسم/الكلية/كم المواد المسجلة.

**التحسين**:
- استيراد `t()` واستبدال كل النصوص الحرفية بـ `t("enroll.*")`.
- إضافة Entry للبحث عن الطالب بالاسم/الرقم الأكاديمي (مع debounce).
- إظهار شارة (Badge) أعلى الصفحة بإجمالي المواد المسجلة + إجمالي الساعات الأسبوعية.
- زر "تنزيل دفعة من Excel" يفتح Dialog لاختيار طلاب متعددين دفعة واحدة.
- زر "نسخ جدول مواد طالب آخر" يسرع التسجيل لطلاب في نفس الفئة.
- استدعاء `/api/enrollments/check-conflict` قبل التنزيل وإظهار تحذير بصري قبل الحفظ.
- استخدام `messagebox` مع نصوص مترجمة.

### 4.3 ملف جديد: `ui/visual_schedule_editor.py`

شبكة بصرية (Grid) أيام × ساعات لإدارة جدول مادة:

**الشكل**:
```
              السبت  الأحد  الاثنين  ...
08:00–09:30   [    ] [    ] [CS201 ] ...
09:30–11:00   [CS101] [    ] [    ] ...
...
```

**الميزات**:
- Combobox فوق الشبكة لاختيار:
  - عرض حسب: مادة معينة / قاعة معينة / كل المواد.
- نقر أيسر على خلية فارغة → Dialog إضافة (يطلب: المادة، القاعة، الساعة الفعلية).
- نقر يمين على خلية ممتلئة → قائمة سياقية: تعديل / حذف / عرض الطلاب المسجلين.
- ألوان مختلفة لكل مادة (hash-based ثابت).
- التحقق المباشر من التعارضات (يطلب `/api/schedules/conflicts` قبل الحفظ).

**التكامل**: تُضاف هذه الصفحة كـ تبويبة ثالثة في `course_management.py` (بجانب tab1=المواد و tab2=الجدول النصي) أو كبديل لـ `weekly_timetable.py`. قرار: نضيفها كتبويبة ثالثة `t("course.visual_schedule_tab")`.

### 4.4 توسيع `ui/settings_window.py` — قسم محاكاة الوقت

قسم جديد `t("settings.time_simulation")`:

```
☐  وضع المحاكاة:  [ معطّل | تجميد | إزاحة ]
   تاريخ ووقت التجميد:  [2026-05-12]  [08:00:00]   (مفعّل فقط عند "تجميد")
   إزاحة بالثواني:      [0]                          (مفعّل فقط عند "إزاحة")
   [💾 تطبيق]   [↺ العودة للوقت الحقيقي]
   حالة حالية:  الوقت الحقيقي 2026-05-12 14:23  |  الوقت المحاكى: ...
```

**ربط**: عند الضغط على "تطبيق" → `POST /api/settings/sim-time`. عرض الحالة الحالية يقرأ من `/api/settings/sim-time`.

### 4.5 صفحة جديدة: `ui/attendance_logs.py`

تبويبة جديدة في القائمة الجانبية: `t("attendance_logs.title")` = "سجلات الحضور / Take Attendance Logs"

**الأقسام**:

1. **شريط فلاتر علوي**:
   - بحث نصي (UID hint / اسم طالب / اسم دكتور)
   - فلتر القاعة (Combobox)
   - فلتر نوع السجل (الكل / دخول طالب / فتح جلسة / إغلاق جلسة / بطاقة خاطئة / بطاقة غير معروفة / منتهية)
   - فلتر النجاح (نجح / فشل / الكل)
   - تواريخ من ... إلى ...
   - زر "بحث" + زر "تصدير CSV"

2. **بطاقات قاعات اليوم** (أعلى الجدول):
   - بطاقة لكل قاعة تعرض: عدد المحاولات الناجحة، عدد الفاشلة، آخر مسح
   - النقر على بطاقة يصفّي الجدول بهذه القاعة فقط

3. **الجدول الرئيسي** (TreeView مع Pagination):
   - الأعمدة: التاريخ والوقت، القاعة، الجهاز، النوع، الحالة (✓/✗)، الاسم (طالب/دكتور)، UID hint، سبب الفشل.
   - تلوين الصفوف: نجاح أخضر، فشل أحمر.
   - نقر مزدوج → Dialog تفاصيل كاملة (مع معلومات الجلسة المرتبطة إن وُجدت).

**التحديث المباشر**: زر "تحديث تلقائي كل 5 ثواني" لمتابعة الحضور الجاري.

### 4.6 إصلاح واجهة تعديل دكتور (`ui/doctor_management.py:360-517`)

**المشاكل المرصودة**:
- لا تعرض `first_name` / `last_name` (الموجودة في النموذج).
- حقل UID فارغ بالكامل (مفروض يظهر "البطاقة الحالية مسجلة" مع زر "تغيير").
- زر "تخصيص بطاقة" يفتح dialog منفصل مع status feedback ضعيف.

**التحسينات**:
- إظهار: الاسم الأول، الاسم الأخير، الاسم الكامل، حالة البطاقة (مرتبطة/غير مرتبطة)، حساب المستخدم المرتبط (إن وُجد).
- استبدال زر "Scan" بحقل واضح: "بطاقة حالية: ✓ مرتبطة" مع زر "تغيير البطاقة" يفتح RFIDScanDialog ويُحدّث الـ Entry على الفور بـ UID المخدوم بـ hint.
- إضافة قسم "نوع التدريس" (theory/practical) كـ Combobox.
- اختبار: بعد الحفظ، استدعاء refresh ثم تحديد نفس الصف.
- معالجة خطأ "uid_already_in_use" بشكل واضح.

### 4.7 إصلاح واجهة تعديل طالب (`ui/student_management.py:499-638`)

**المشاكل المرصودة**:
- لا تعرض `first_name` / `father_name` / `mother_name` / `last_name`.
- لا تعرض القسم (Branch).
- لا تعرض حالة "بطاقة مؤقتة" أو تاريخ انتهائها.
- زر "Scan New Card" feedback ضعيف.

**التحسينات**:
- إضافة حقول لكل أجزاء الاسم.
- إضافة Combobox للقسم (يُحمَّل من `/api/branches`).
- إضافة Checkbox "بطاقة مؤقتة" + DatePicker لتاريخ الانتهاء (يظهر فقط إن كانت مؤقتة).
- عرض حالة بصرية للبطاقة الحالية مع إمكانية مسح بطاقة بديلة.
- معالجة خطأ "uid_already_in_use".
- تحديث API endpoint `PUT /api/student/<id>` لقبول كل هذه الحقول.

### 4.8 إضافة تبويبة "سجلات الحضور" في القائمة الجانبية

في `ui/main_window.py:215-247`، إضافة في قسم `attendance_section`:
```python
("attendance_logs", self.load_attendance_logs),
```

ودالة جديدة:
```python
def load_attendance_logs(self):
    self.clear()
    self._page_title(t("attendance_logs.title"))
    from ui.attendance_logs import AttendanceLogsPanel
    AttendanceLogsPanel(self.content)
```

---

## 5. ملفات الترجمة (i18n)

### 5.1 إضافة المفاتيح المفقودة لقسم `course.*`

في **`ui/locales/ar.json`** و **`ui/locales/en.json`** نضيف قسماً كاملاً (التمرير على القائمة في تقرير الاستكشاف ينتج 60+ مفتاح):

```json
"course.manage_title": "إدارة المواد",
"course.add_course": "إضافة مادة",
"course.day_mon": "الاثنين",
"course.day_tue": "الثلاثاء",
"course.day_wed": "الأربعاء",
"course.day_thu": "الخميس",
"course.day_fri": "الجمعة",
"course.day_sat": "السبت",
"course.day_sun": "الأحد",
"course.col_id": "م",
"course.col_code": "الكود",
"course.col_type": "النوع",
"course.col_weeks": "الأسابيع",
"course.col_doctor": "الدكتور",
"course.col_students": "المسجلون",
"course.col_course": "المادة",
"course.col_hall": "القاعة",
"course.col_start": "البداية",
"course.col_end": "النهاية",
"course.courses_tab": "المواد",
"course.schedules_tab": "الجدول",
"course.visual_schedule_tab": "الجدول البصري",
"course.add_schedule": "+ إضافة جدول",
"course.assign_doctor": "تعيين دكتور",
"course.enroll_students_btn": "تسجيل طلاب",
"course.delete_schedule_btn": "حذف الجدول",
"course.confirm_delete_schedule": "هل تريد حذف هذا الجدول؟",
"course.schedule_deleted": "تم حذف الجدول",
"course.loading": "جاري التحميل…",
"course.courses_count": "{n} مادة",
"course.students_count": "{n} طالب",
"course.theory": "نظري",
"course.practical": "عملي",
"course.lab": "مخبري",
"course.no_doctor": "بدون دكتور",
"course.select_course_first": "اختر مادة أولاً",
"course.select_schedule_first": "اختر جدولاً أولاً",
"course.add_new_title": "إضافة مادة جديدة",
"course.code_name_required": "الكود والاسم مطلوبان",
"course.weeks_must_number": "عدد الأسابيع يجب أن يكون رقماً",
"course.course_added": "تمت إضافة المادة",
"course.course_updated": "تم تحديث المادة",
"course.course_deleted": "تم حذف المادة",
"course.confirm_unenroll": "هل تريد إزالة تسجيل الطلاب المحددين؟",
"course.hall_label": "القاعة:",
"course.no_halls_warning": "لا توجد قاعات معرّفة",
"course.weekly_repeat_note": "ملاحظة: الجدول يتكرر أسبوعياً",
"course.select_hall": "اختر القاعة",
"course.select_day": "اختر اليوم",
"course.times_required": "البداية والنهاية مطلوبتان",
"course.added_title": "تمت الإضافة",
"course.deleted_title": "تم الحذف",
"course.schedule_added_msg": "تمت إضافة الجدول",
"course.confirm_title": "تأكيد",
"course.choose_doctor": "اختر الدكتور",
"course.select_doctor": "اختر دكتوراً",
"course.doctor_assigned": "تم تعيين الدكتور",
"course.work_schedule": "جدول العمل",
"course.all_students": "كل الطلاب",
"course.enrolled_in_course": "المسجلون في المادة",
"course.col_enrollment_id": "م",
"course.col_name_short": "الاسم",
"course.col_student_name": "اسم الطالب",
"course.enroll_selected": "تسجيل المحدد",
"course.select_enrollments": "اختر تسجيلاً للحذف",
"course.select_students": "اختر طلاباً",
"course.enrolled_ok": "تم التسجيل بنجاح",
"course.enrolled_fail": "فشل التسجيل",
"course.refresh": "تحديث",
"course.done": "تم",
"course.load_failed": "فشل التحميل",
"course.enroll_title": "تسجيل طلاب في {course}",
```

### 5.2 مفاتيح جديدة للتبويبات والصفحات الجديدة

```json
"attendance_logs.title": "سجلات الحضور",
"attendance_logs.filter_type": "نوع السجل",
"attendance_logs.filter_hall": "القاعة",
"attendance_logs.filter_date_from": "من تاريخ",
"attendance_logs.filter_date_to": "إلى تاريخ",
"attendance_logs.filter_search": "بحث (اسم/UID)",
"attendance_logs.filter_status": "الحالة",
"attendance_logs.all": "الكل",
"attendance_logs.success": "ناجح",
"attendance_logs.failure": "فاشل",
"attendance_logs.type_doctor_open": "فتح جلسة (دكتور)",
"attendance_logs.type_doctor_close": "إغلاق جلسة (دكتور)",
"attendance_logs.type_student_in": "دخول طالب",
"attendance_logs.type_unknown_card": "بطاقة غير معروفة",
"attendance_logs.type_wrong_hall": "قاعة خاطئة",
"attendance_logs.type_no_session": "لا توجد جلسة نشطة",
"attendance_logs.type_expired_card": "بطاقة منتهية",
"attendance_logs.export_csv": "تصدير CSV",
"attendance_logs.auto_refresh": "تحديث تلقائي",
"attendance_logs.no_results": "لا توجد نتائج",
"attendance_logs.today_summary": "ملخص اليوم",

"settings.time_simulation": "محاكاة الوقت",
"settings.sim_mode": "وضع المحاكاة",
"settings.sim_mode_off": "معطّل (الوقت الحقيقي)",
"settings.sim_mode_freeze": "تجميد عند وقت محدد",
"settings.sim_mode_offset": "إزاحة عن الوقت الحقيقي",
"settings.sim_frozen_at": "تاريخ ووقت التجميد",
"settings.sim_offset_seconds": "إزاحة بالثواني",
"settings.sim_apply": "تطبيق",
"settings.sim_reset": "العودة للوقت الحقيقي",
"settings.sim_current_real": "الوقت الحقيقي",
"settings.sim_current_simulated": "الوقت المحاكى",

"enroll.title": "تنزيل المواد",
"enroll.search_student": "ابحث عن طالب (اسم / رقم أكاديمي)",
"enroll.available_courses": "المواد المتاحة",
"enroll.enrolled_courses": "المواد المسجل بها",
"enroll.enroll_btn": "تنزيل المختار",
"enroll.unenroll_btn": "إزالة المحدد",
"enroll.total_weekly_hours": "إجمالي الساعات الأسبوعية: {h}",
"enroll.total_courses": "إجمالي المواد: {n}",
"enroll.select_student_first": "اختر طالباً أولاً",
"enroll.conflict_warning": "تحذير: تعارض زمني",
"enroll.copy_from_other": "نسخ من طالب آخر",

"login.exit": "خروج",

"doctor.first_name": "الاسم الأول",
"doctor.last_name": "الاسم الأخير",
"doctor.teaching_type": "نوع التدريس",
"doctor.card_linked": "بطاقة مرتبطة",
"doctor.card_not_linked": "بطاقة غير مرتبطة",
"doctor.change_card": "تغيير البطاقة",
"doctor.uid_already_in_use": "هذه البطاقة مرتبطة بشخص آخر",

"student.first_name": "الاسم الأول",
"student.father_name": "اسم الأب",
"student.mother_name": "اسم الأم",
"student.last_name": "الاسم الأخير",
"student.branch": "القسم",
"student.temporary_card": "بطاقة مؤقتة",
"student.card_expiry": "تاريخ انتهاء البطاقة",
"student.card_linked": "بطاقة مرتبطة",
"student.card_not_linked": "بطاقة غير مرتبطة",
"student.change_card_btn": "تغيير البطاقة",
"student.uid_already_in_use": "هذه البطاقة مرتبطة بشخص آخر",
```

(يُكرر كل مفتاح في `en.json` بترجمته الإنجليزية.)

### 5.3 إصلاح `ui/course_enrollment.py` لاستخدام `t()`
استيراد `from ui.i18n import t` واستبدال كل النصوص بمفاتيح `enroll.*`.

---

## 6. السيدر — `database/seed_demo.py` (إعادة هيكلة)

### الهدف
إنشاء بيانات وهمية واضحة بـ UIDs قابلة للاستبدال لاحقاً من واجهة التعديل.

### المحتوى المُحدّث
- **3 أقسام** (CS, IT, NET) — موجود.
- **5 قاعات** (A101, A102, B201, Lab1, Lab2) + 5 أجهزة — موجود.
- **8 دكاترة** مع `hashed_uid = hash("PLACEHOLDER_DOC_001")` ... وهكذا. اسم الدكتور يتضمن `[يحتاج بطاقة حقيقية]` في الـ description أو في حقل ملاحظات.
- **30 طالباً** بنفس الآلية: `hashed_uid = hash("PLACEHOLDER_STD_202310001")` ... وهكذا.
- **10 مواد** موزعة على الدكاترة.
- **enrollments**: كل طالب مسجل في 3-4 مواد.
- **schedules**: 10 جداول دراسية موزعة على الأسبوع.
- **3 عطل**.
- **إعدادات الإقلاع** بما فيها الـ sim_time الافتراضية (`off`).

### آلية UID Placeholder
- نضيف ثابت في أعلى `seed_demo.py`:
  ```python
  PLACEHOLDER_PREFIX = "PLACEHOLDER_"  # سهل التمييز
  ```
- في واجهة تعديل دكتور/طالب، إذا كان `hashed_uid` يطابق نتيجة hash لقيمة تبدأ بـ `PLACEHOLDER_`، نُظهر شارة "بطاقة وهمية — استبدلها".
- ⚠️ ملاحظة تطبيقية: بما أن `hashed_uid` مشفّر، نحتاج عَلَم منفصل أو نخزّن `PLACEHOLDER_` كقيمة hash مباشرة (بدون تشفير لـ placeholders) ويتم التمييز بـ prefix. هذا التطبيق: في `seed_demo.py` نخزّن `hashed_uid="__PLACEHOLDER__doctor_1"` صراحةً (بدون مرور بـ hash) ونعدّل validator في `register-card` ليرفض إنشاء بطاقات بهذا الـ prefix.

### تشغيل السيدر
- Endpoint: `POST /api/admin/seed-demo` (محمي للـ admin فقط) → يستدعي `seed_demo.seed_demo_data()`.
- زر في `settings_window.py` تحت قسم `t("settings.dev_tools")`: "تشغيل بيانات تجريبية".
- CLI: `python -m database.seed_demo`.

---

## 7. خطة التنفيذ بالترتيب

> الترتيب يأخذ بالاعتبار الاعتمادية وسهولة الاختبار في كل خطوة.

### المرحلة 1: قاعدة البيانات والترجمة (أساسات لا تعطّل الواجهة الحالية)
1. إضافة جدول `ScanLog` في `database/models.py`.
2. إنشاء `database/migrations/002_add_scan_logs.py` وتفعيله في `database/__init__.py`.
3. إضافة كل مفاتيح `course.*` و `attendance_logs.*` و `settings.*` و `enroll.*` و `login.*` و الحقول الجديدة لـ `doctor.*` و `student.*` في `ui/locales/ar.json` و `ui/locales/en.json`.
4. تشغيل `python scripts/check_i18n.py` للتأكد من اتساق ar/en.

### المرحلة 2: Backend
1. إضافة `_log_scan` في `scanner_routes.py` ودَمج الاستدعاءات في كل القرارات.
2. مسارات `/api/scan-logs` و `/api/scan-logs/halls-today` في `management_routes.py`.
3. مسارات `/api/settings/sim-time` (تطبيق + إعادة ضبط) وقراءتها عند الإقلاع في `api/app.py`.
4. مسار `PUT /api/schedules/<id>` و `GET /api/schedules/conflicts`.
5. توسعة `PUT /api/student/<id>` و `PUT /api/doctors/<id>` لقبول الحقول الجديدة (first_name, father_name, mother_name, last_name, branch_id, is_temporary_card, card_expiry_date, teaching_type).
6. مسار `POST /api/admin/seed-demo`.

### المرحلة 3: السيدر
1. إعادة كتابة `database/seed_demo.py` بآلية PLACEHOLDER الموضحة.
2. تجربة: `python -m database.seed_demo` ثم فتح الواجهة والتحقق من ظهور 30 طالب و 8 دكاترة.

### المرحلة 4: الواجهات الأساسية
1. إصلاح `ui/login_window.py` (تحسين الزر).
2. إعادة كتابة `ui/course_enrollment.py` (مع `t()` + بحث + badges).
3. إصلاح dialog تعديل الدكتور (`ui/doctor_management.py:360`).
4. إصلاح dialog تعديل الطالب (`ui/student_management.py:499`).

### المرحلة 5: الواجهات الجديدة
1. إنشاء `ui/visual_schedule_editor.py` ودمجه كتبويبة في `course_management.py`.
2. إنشاء `ui/attendance_logs.py` وإضافته كتبويبة في `main_window.py`.
3. توسيع `ui/settings_window.py` بقسم محاكاة الوقت + زر تشغيل السيدر.

### المرحلة 6: التحقق
- تشغيل النظام يدوياً واختبار كل سيناريو (تفاصيل في القسم التالي).

---

## 8. ملفات حرجة (Critical Files)

| الملف | نوع التعديل | المرحلة |
|---|---|---|
| `database/models.py` | إضافة `ScanLog` | 1 |
| `database/migrations/002_add_scan_logs.py` | جديد | 1 |
| `database/__init__.py` | تشغيل migration | 1 |
| `database/seed_demo.py` | إعادة كتابة | 3 |
| `ui/locales/ar.json` | إضافة 100+ مفتاح | 1 |
| `ui/locales/en.json` | إضافة 100+ مفتاح | 1 |
| `api/routes/scanner_routes.py` | إضافة `_log_scan` ودمجها | 2 |
| `api/routes/management_routes.py` | إضافة `/api/scan-logs`, schedules PUT, conflicts | 2 |
| `api/routes/settings_routes.py` | جديد (sim-time) | 2 |
| `api/app.py` | تسجيل blueprint جديد + قراءة sim-time عند الإقلاع | 2 |
| `api/controllers/attendance_controller.py` | لا تغيير جوهري | — |
| `utils/time_provider.py` | لا تغيير (موجود فعلاً) | — |
| `ui/login_window.py` | تحسين الزر | 4 |
| `ui/course_enrollment.py` | إعادة كتابة | 4 |
| `ui/doctor_management.py` (361-517) | إصلاح edit dialog | 4 |
| `ui/student_management.py` (499-638) | إصلاح edit dialog | 4 |
| `ui/course_management.py` | إضافة تبويبة الجدول البصري | 5 |
| `ui/visual_schedule_editor.py` | جديد | 5 |
| `ui/attendance_logs.py` | جديد | 5 |
| `ui/settings_window.py` | قسم محاكاة الوقت + زر السيدر | 5 |
| `ui/main_window.py` (215-247) | إضافة تبويبة attendance_logs | 5 |

---

## 9. وظائف موجودة يجب إعادة استخدامها

| الوظيفة | المكان | الاستخدام في الخطة |
|---|---|---|
| `time_provider.freeze_at()` / `set_offset()` / `reset()` | `utils/time_provider.py` | محاكاة الوقت (المرحلة 2.3) |
| `create_styled_treeview()` | `ui/theme.py` | كل الجداول الجديدة |
| `RFIDScanDialog` | `ui/rfid_scanner_dialog.py` | تعديل البطاقات |
| `apply_theme()` / `COLORS` / `FONTS` | `ui/theme.py` | كل الواجهات |
| `side_start()`, `anchor_start()`, `text_justify()` | `ui/rtl_helper.py` | الدعم العربي |
| `t()` | `ui/i18n.py` | كل النصوص |
| `verify_password()` / `hash_password()` | `security/security_manager.py` | إذا أضفنا حسابات في السيدر |
| `is_session_expired()` | `utils/date_utils.py` | باقٍ على ما هو |
| `check_attendance_alerts()` | `api/controllers/alert_controller.py` | تكامل مع scan logs |

---

## 10. التحقق (Verification)

### اختبارات يدوية أساسية

1. **تسجيل دخول**: زر "تسجيل الدخول" بارز وبأيقونة، نصوص بالعربية والإنجليزية صحيحة.
2. **إدارة المواد**: فتح التبويبة → كل العناوين والأزرار مترجمة (لا تظهر مفاتيح `course.xxx`).
3. **الجدول البصري**: نقر على خلية فارغة → فتح dialog → إضافة مادة → الخلية تتعبأ. نقر يمين → تعديل/حذف يعمل.
4. **تنزيل مواد**: بحث عن طالب بالاسم → اختياره → تنزيل 3 مواد دفعة واحدة → ظهور تحذير تعارض إذا وُجد.
5. **محاكاة الوقت**: في الإعدادات، اختيار "تجميد" + تاريخ 2026-05-12 ساعة 08:00 → تطبيق → فتح الحضور المباشر → الوقت المعروض يطابق المحاكى → إعادة ضبط يرجع للوقت الحقيقي.
6. **سجلات الحضور**:
   - مسح بطاقة دكتور (إذا متوفر) → ظهور سجل `doctor_open` ناجح.
   - مسح بطاقة غير مسجلة → ظهور سجل `unknown_card` فاشل بلون أحمر.
   - بحث بتاريخ معين → النتائج تنحصر فيه.
   - تصدير CSV → ملف يفتح في Excel ويحتوي البيانات.
7. **تعديل دكتور**:
   - فتح dialog → ظهور first_name, last_name مع قيمها الحالية، حالة البطاقة "مرتبطة"، نوع التدريس.
   - تعديل الاسم + ضغط حفظ → التغيير ينعكس فوراً في القائمة.
   - مسح بطاقة جديدة → "✓ تم استبدال البطاقة".
8. **تعديل طالب**: نفس الفكرة، تشمل ظهور أجزاء الاسم، القسم، حالة البطاقة المؤقتة.
9. **السيدر**:
   - تشغيل من Settings → "تشغيل بيانات تجريبية" → ظهور 30 طالب و 8 دكاترة في القوائم.
   - كل دكتور/طالب يظهر بشارة "بطاقة وهمية — استبدلها".
   - فتح dialog تعديل وإسناد بطاقة حقيقية → الشارة تختفي.

### اختبارات تقنية
- `python scripts/check_i18n.py` → 0 مفاتيح مفقودة.
- `python -m database.seed_demo` ينجح بدون أخطاء على DB فارغة وعلى DB قائمة.
- `python -m database.migrations.002_add_scan_logs` (أو الاستدعاء التلقائي) ينجح بدون خطأ.
- استدعاء كل endpoint جديد عبر `curl` أو `Postman` ومراجعة كود الحالة + بنية JSON.

### نقاط الإقلاع (سهلة النسيان)
- بعد تشغيل migration، إعادة تشغيل `api/app.py` لقراءة إعدادات `sim_time_*` من DB.
- التأكد من أن `api/app.py` يسجّل blueprint `settings_routes` الجديد إن فُصِل عن `management_routes`.
- مفتاح `attendance_logs` يجب أن يُضاف لـ `main_window` nav مع آيقونة مناسبة 📋.

---

## 11. ملاحظات للمنفذ

- **عدم خرق التوافقية**: لا تحذف حقولاً قديمة. أضف فقط.
- **اللون الأحمر للبطاقات الخاطئة في `attendance_logs`** يجب أن يستخدم `COLORS["error"]` للاتساق.
- **عند إضافة scan log فاشل**، لا تُرجع HTTP 200 — أعد كود الخطأ المناسب مع رسالة واضحة، لكن لا تُسقط الـ log.
- **محاكاة الوقت تؤثر على فتح/إغلاق الجلسات** — تأكد أن `attendance_controller.py` يستعمل `time_provider.now()` فعلاً وليس `datetime.now()` مباشرة. (إذا لاحظت `datetime.now()` بدّلها إلى `time_provider.now()` كجزء من المرحلة 2.)
- **عند تنفيذ Visual Schedule**، ابدأ بـ MVP بسيط (شبكة ثابتة 7 أيام × 8 خانات ساعتين) ثم وسّع.
- **السيدر**: استخدم `--force` flag لإعادة تشغيله على DB غير فارغة بأمان (حذف فقط `PLACEHOLDER_*`).

---

تم.
