# ImplementationPlan05 — إصلاحات ما بعد التشغيل (Bug-fix sweep)

## 1. السياق (Context)

بعد تنفيذ ImplementationPlan04، ظهرت 8 مشاكل سلوكية/UI أثناء الاستخدام الفعلي:

1. **قائمة الطلاب**: لا يوجد عمود يعرض رقم/حالة بطاقة RFID. في تعديل الطالب، البطاقة الـ placeholder تظهر بنص "بطاقة وهمية" — المستخدم يفضّل "لا يوجد بطاقة".
2. **تنزيل المواد**: عند اختيار طالب، الجدولان (المتاحة/المسجّلة) يظهران لكن أزرار "تنزيل المختار" و "إزالة المحدد" غير مرئية للمستخدم (مشكلة layout — يأخذ الجدول كل الارتفاع).
3. **الإعدادات — Checkboxes**: كل `ttk.Checkbutton` لا تتفاعل بصرياً (الـ system style يطغى على الـ dark theme: المربع أبيض غير مرئي + علامة الصح غير واضحة).
4. **محاكاة الوقت لا تنعكس على الواجهة**: السيرفر يطبّق التعديل في `time_provider`، لكن واجهات الـ UI (Live Attendance, Dashboard, Recent Scans, last_update labels) تستخدم `datetime.now()` المحلي مباشرة — فيظهر للمستخدم الوقت الحقيقي رغم تطبيق المحاكاة.
5. **قائمة الدكاترة**: لا يوجد عمود لرقم/حالة البطاقة.
6. **تعديل دكتور + بطاقة مسجّلة لدكتور آخر**: الـ backend يرجع رسالة الخطأ، لكن لا يظهر للمستخدم حواراً واضحاً "البطاقة مسجلة للدكتور X — هل تريد المتابعة؟" مع إمكانية القبول.
7. **تعديل طالب + بطاقة هي نفس بطاقته الحالية أو لطالب آخر**: يرجع خطأ نصي صغير — يجب تنبيه واضح بـ messagebox.
8. **الجدول التفاعلي البصري**: الإضافة تعمل، لكن الحذف غير مرئي للمستخدم (يتطلب نقر يمين على خلية ممتلئة — لا أحد يكتشفه). يجب إضافة زر حذف بارز.

**الهدف**: حلّ هذه المشاكل بأقل تدخل ممكن، دون كسر السلوك القائم.

---

## 2. الإصلاحات بالتفصيل

### 2.1 قائمة الطلاب: عمود RFID + تعديل النص

**ملف**: [`ui/student_management.py`](ui/student_management.py)

**التغييرات في `StudentList`**:
- إضافة عمود `card` بين `branch` و `temporary` في `cols`:
  ```python
  cols = ("id", "academic_id", "full_name", "branch", "card", "temporary", "expiry")
  hdrs = {
      ...
      "card": (t("student.col_card"), 110, "center"),
      ...
  }
  ```
- في `refresh()` حلقة الإدراج: قيمة `card`:
  - إذا `s.get("is_placeholder_card")` أو UID مفقود → `t("student.no_card")` ("لا يوجد")
  - وإلا → `s.get("card_hint")` (آخر 4 خانات) أو `"✓ مرتبطة"`

**ملف**: [`api/routes/secretary_routes.py`](api/routes/secretary_routes.py)

**التغيير في `GET /api/students`** (سطر ~316-327): إضافة الحقول الجديدة إلى dict كل طالب:
```python
"hashed_uid": s.hashed_uid,
"is_placeholder_card": bool(s.hashed_uid and str(s.hashed_uid).startswith("__PLACEHOLDER__")),
"card_hint": (s.hashed_uid or "")[-4:] if s.hashed_uid and not str(s.hashed_uid).startswith("__PLACEHOLDER__") else None,
```
(card_hint يعرض آخر 4 خانات من الـ hash كمؤشر بدون كشف الـ UID الكامل).

**تعديل نص "بطاقة وهمية"**:
- في `_edit` dialog [`ui/student_management.py`](ui/student_management.py:642+): استبدال:
  ```python
  if student.get("is_placeholder_card"):
      status_text = t("student.placeholder_card_warning")  # "بطاقة وهمية — استبدلها"
  ```
  بـ:
  ```python
  if student.get("is_placeholder_card"):
      status_text = f"⚠ {t('student.no_card')}"  # "لا يوجد بطاقة"
  ```
- نفس الشيء في `ui/doctor_management.py` (dialog تعديل الدكتور).
- ترجمة جديدة: `student.no_card` = "لا يوجد بطاقة", `student.col_card` = "البطاقة", `doctor.no_card`, `doctor.col_card`.

---

### 2.2 تنزيل المواد: إظهار الأزرار

**ملف**: [`ui/course_enrollment.py`](ui/course_enrollment.py:127-145)

**المشكلة**: `btn_frame.pack(fill=tk.X, pady=(12, 0))` بعد `panels.pack(fill=tk.BOTH, expand=True)` — تكتمل المساحة قبل وصول أزرار. أيضاً height=15 للـ tree.

**الحل**:
- تقليل `height=12` للـ treeviews بدل 15.
- نقل packing الأزرار قبل `panels` العاكسية باستخدام `pack(side=tk.BOTTOM)` أولاً ثم `panels.pack(side=tk.TOP, fill=tk.BOTH, expand=True)`، بحيث الأزرار محجوزة في الأسفل وما يتبقى يذهب للجدولين.
- زيادة `pady` للأزرار + رفع padding الـ Frame لجعلها بارزة.
- إضافة زر إضافي "نسخ من طالب آخر" (موجود في الترجمة `enroll.copy_from_other`) للمستقبل (اختياري — يمكن تأجيل التطبيق).

**التطبيق**:
```python
# wrap children order:
# 1. top (search/student select) — pack(top)
# 2. info badges — pack(top)
# 3. btn_frame — pack(bottom)   ← يحجز مساحته أولاً
# 4. panels — pack(top, fill=BOTH, expand=True)
```

---

### 2.3 الإعدادات: Checkboxes تعمل بصرياً

**ملف**: [`ui/theme.py`](ui/theme.py) + استبدال في عدة ملفات.

**المشكلة**: `ttk.Checkbutton` بدون style مخصص يستعمل نظام الألوان الافتراضي. في الـ dark theme، المربع شفاف وعلامة الصح بيضاء على أبيض.

**الحل**: إضافة ttk style مخصص.

**في [`ui/theme.py`](ui/theme.py)** ضمن `apply_theme()` (أو إنشاء `_configure_checkbox_style()`):
```python
style = ttk.Style()
style.configure("Dark.TCheckbutton",
                background=COLORS["bg_card"],
                foreground=COLORS["text_primary"],
                focuscolor=COLORS["accent"])
style.map("Dark.TCheckbutton",
          background=[("active", COLORS["bg_card"]),
                      ("selected", COLORS["bg_card"])],
          foreground=[("active", COLORS["accent"])])
```

**استخدامه** في كل `ttk.Checkbutton(...)` بإضافة `style="Dark.TCheckbutton"`:
- [`ui/student_management.py`](ui/student_management.py:180,628)
- [`ui/doctor_management.py`](ui/doctor_management.py:297,541)
- [`ui/attendance_logs.py`](ui/attendance_logs.py:142)

**بديل آمن**: استبدال `ttk.Checkbutton` بـ `tk.Checkbutton` (يستجيب لـ `bg/fg/selectcolor` مباشرة):
```python
tk.Checkbutton(parent, text=...,
               variable=var, command=cmd,
               bg=COLORS["bg_card"], fg=COLORS["text_primary"],
               selectcolor=COLORS["bg_dark"],
               activebackground=COLORS["bg_card"],
               activeforeground=COLORS["accent"],
               font=FONTS["body"])
```
هذا الخيار **مُوصى به** لأنه لا يعتمد على نجاح Style.configure.

---

### 2.4 محاكاة الوقت تنعكس في كل التطبيق

**المشكلة**: السيرفر يطبّق `time_provider.freeze_at(dt)` لكن الـ UI Python (Tkinter client) يستخدم `datetime.now()` محلياً في:
- [`ui/live_attendance.py`](ui/live_attendance.py): سطور 136 (elapsed), 153 (last_update), 290, 293, 297.
- [`ui/main_window.py`](ui/main_window.py): إن وُجد.
- [`ui/attendance_logs.py`](ui/attendance_logs.py): timestamp formatting fallback.
- [`ui/student_management.py`](ui/student_management.py): إن وُجد.

**الحل المُوصى به**: إنشاء `ui/client_time.py` ينشئ آلية مزامنة مع السيرفر.

```python
# ui/client_time.py
import threading, time, requests, config
from datetime import datetime, timedelta

_offset = timedelta(0)
_frozen_at = None
_last_sync = 0
API_BASE = config.API_BASE

def _sync():
    global _offset, _frozen_at, _last_sync
    try:
        r = requests.get(f"{API_BASE}/api/settings/sim-time", timeout=3).json()
        if r.get("success"):
            mode = r.get("mode", "off")
            sim_iso = r.get("simulated_time")
            real_iso = r.get("real_time")
            if mode == "freeze" and sim_iso:
                _frozen_at = datetime.fromisoformat(sim_iso)
                _offset = timedelta(0)
            elif mode == "offset":
                _frozen_at = None
                if sim_iso and real_iso:
                    _offset = datetime.fromisoformat(sim_iso) - datetime.fromisoformat(real_iso)
            else:
                _frozen_at = None
                _offset = timedelta(0)
            _last_sync = time.time()
    except Exception:
        pass

def now():
    if _frozen_at:
        return _frozen_at
    return datetime.now() + _offset

def start_sync_thread():
    def loop():
        while True:
            _sync()
            time.sleep(10)  # كل 10 ثوانٍ
    t = threading.Thread(target=loop, daemon=True)
    t.start()
```

**الإدماج**:
- في [`main.py`](main.py) أو [`ui/main_window.py`](ui/main_window.py) عند الإقلاع: استدعاء `client_time.start_sync_thread()` بعد فتح النافذة الرئيسية.
- استبدال `datetime.now()` في كل ملف UI بـ `client_time.now()` بدءاً من:
  - [`ui/live_attendance.py`](ui/live_attendance.py:136,153,290,293,297)
  - أي مكان آخر يعرض الوقت الحالي للمستخدم.

**Strict locations to update** (لا تلمس استخدامات `datetime.now()` المرتبطة بفعل DB مباشر — تلك الـ backend مسؤول عنها):
- العرض الفقط (display): استبدل بـ `client_time.now()`
- التسجيل المحلي للأحداث (مثل badge "آخر تحديث") → `client_time.now()`

**مع تغيير صغير في `restore_sim_time_from_db`** ([`api/routes/settings_routes.py`](api/routes/settings_routes.py)): التأكد من أنه يُستدعى أيضاً قبل كل request إذا تم ضبط الإعدادات من thread آخر — حالياً يُستدعى مرة عند الإقلاع فقط. الحل البسيط: داخل `POST /api/settings/sim-time`، استدعاء `restore_sim_time_from_db()` بعد commit. هذا ضامن أن كل threads/workers ترى التحديث.

أيضاً: التحقق من `api/controllers/attendance_controller.py` و `api/routes/scanner_routes.py` يستخدمان `tp_now()` فعلاً (تم التأكد) — لا حاجة لتعديل.

---

### 2.5 قائمة الدكاترة: عمود البطاقة

**ملف**: [`ui/doctor_management.py`](ui/doctor_management.py)

**التغييرات**:
- إضافة عمود `card` في `cols` (سطر 78):
  ```python
  cols = ("id", "full_name", "card", "courses", "has_account")
  hdrs = {
      ...
      "card": (t("doctor.col_card"), 110, "center"),
      ...
  }
  ```
- في `refresh()` (سطر ~110): استخدام بيانات `is_placeholder_card` و `hashed_uid` من `GET /api/doctors` (تم إضافتها سابقاً) لاحتساب قيمة العمود:
  ```python
  if d.get("is_placeholder_card"):
      card_val = t("doctor.no_card")
  elif d.get("hashed_uid"):
      card_val = (d["hashed_uid"] or "")[-4:]
  else:
      card_val = t("doctor.no_card")
  ```

**ترجمة**: `doctor.no_card` = "لا يوجد", `doctor.col_card` = "البطاقة".

---

### 2.6 تعديل دكتور: حوار تأكيد عند بطاقة مستخدمة

**المشكلة**: لما المستخدم يمسح بطاقة جديدة في تعديل دكتور وكانت البطاقة مسجلة لدكتور آخر، الـ backend يرجع `{success: False, error: "هذه البطاقة مستخدمة من قبل الدكتور: X"}`. الواجهة تعرضه كـ `messagebox.showerror` بسيط — المستخدم يريد حوار askyesno مع اسم الدكتور وخيار الانتقال.

**التصميم**:
1. أضف `GET /api/cards/lookup?uid=<raw_uid>` (في `api/routes/management_routes.py`) يرجع:
   ```json
   { "linked_to": "doctor"|"student"|null,
     "id": 123, "name": "د. أحمد", "is_self": false }
   ```
2. في dialog تعديل الدكتور ([`ui/doctor_management.py`](ui/doctor_management.py:530+) في `save()`):
   ```python
   new_uid = uid_e.get().strip()
   if new_uid:
       # تحقق مسبق قبل PUT
       lookup = requests.get(f"{API_BASE}/api/cards/lookup", params={"uid": new_uid}).json()
       if lookup.get("linked_to") == "doctor" and lookup.get("id") != did:
           if not messagebox.askyesno(t("warning"),
               t("doctor.card_used_confirm").format(name=lookup["name"]),
               parent=win):
               return
           # المستخدم وافق — لكن backend الحالي يرفض. نحتاج إضافة flag force=True.
   ```
3. في `PUT /api/doctors/<id>`: قبول معامل `force_uid_change: True` لتجاوز فحص التكرار + **إفراغ بطاقة الدكتور الآخر** (تعيين `hashed_uid = None`) أو **رفض المتابعة**. الخيار الأفضل: مسح بطاقة الدكتور الآخر (الواقعي: نقل البطاقة) — لكن SQL constraint على `hashed_uid` (unique nullable). الحل التطبيقي:
   ```python
   if data.get("force_uid_change"):
       existing = session.query(Doctor).filter(
           Doctor.hashed_uid == new_hash,
           Doctor.id != doctor_id).first()
       if existing:
           existing.hashed_uid = f"__PLACEHOLDER__doctor_reassigned_{existing.id}"
       # ثم تنفيذ التعيين العادي
   ```
4. نفس المنطق للطلاب (`api/routes/secretary_routes.py` PUT student).

**ترجمات جديدة**:
- `doctor.card_used_confirm` = "هذه البطاقة مسجلة للدكتور: {name}\nهل تريد نقلها لهذا الدكتور؟"
- `student.card_used_confirm` = "هذه البطاقة مسجلة للطالب: {name}\nهل تريد نقلها لهذا الطالب؟"
- `doctor.card_used_self` = "هذه البطاقة هي نفس بطاقتك الحالية"
- `student.card_used_self` = "هذه البطاقة هي نفس بطاقة الطالب الحالية"

---

### 2.7 تعديل طالب: تنبيه على بطاقة مكررة

**ملف**: [`ui/student_management.py`](ui/student_management.py:730+) — دالة `save()` في `_edit`.

نفس آلية 2.6 لكن للطالب:
1. قبل PUT، استدعاء `/api/cards/lookup?uid=<raw>`.
2. الحالات:
   - `linked_to == "student"` و `id == student_id`: عرض `messagebox.showinfo(t("warning"), t("student.card_used_self"))` ولا تتقدم.
   - `linked_to == "student"` و `id != student_id`: عرض `askyesno(t("warning"), t("student.card_used_confirm").format(name=...))` — إن قبل، أضف `force_uid_change=True` للـ payload.
   - `linked_to == "doctor"`: عرض `askyesno` مع رسالة "البطاقة مسجلة للدكتور..." — حالياً نرفض (لا ندعم التحويل بين أدوار).
   - `linked_to == null`: تابع PUT عادياً.

---

### 2.8 الجدول التفاعلي: زر حذف بارز

**ملف**: [`ui/visual_schedule_editor.py`](ui/visual_schedule_editor.py)

**المشكلة**: حالياً الحذف عبر right-click فقط — غير واضح.

**الحل**:
1. في كل خلية ممتلئة، إضافة زر صغير ✖ في الزاوية يستدعي `_delete_schedule(s)`:
   ```python
   if hits:
       s = hits[0]
       # ... existing code ...
       delete_btn = tk.Label(cell_frame, text="✖",
                              font=("Segoe UI", 10, "bold"),
                              bg=color, fg="#a00000", cursor="hand2",
                              padx=4)
       delete_btn.place(relx=1.0, rely=0.0, anchor="ne")
       delete_btn.bind("<Button-1>", lambda e, sched=s: self._delete_schedule(sched))
   ```
2. الاحتفاظ بـ right-click كخيار إضافي.

أيضاً: إضافة **زر تعديل** ✎ بنفس الطريقة في الزاوية الأخرى (يفتح `_edit_dialog`).

---

## 3. ملخص الملفات المتأثرة

| الملف | التغيير |
|---|---|
| `api/routes/secretary_routes.py` | `GET /api/students` يعيد `card_hint` + `is_placeholder_card`؛ `PUT /api/student` يقبل `force_uid_change` |
| `api/routes/management_routes.py` | `GET /api/doctors` يعيد `card_hint` (موجودة جزئياً)؛ مسار جديد `GET /api/cards/lookup`؛ `PUT /api/doctors` يقبل `force_uid_change` |
| `api/routes/settings_routes.py` | بعد `set_sim_time` استدعاء صريح لـ `restore_sim_time_from_db` (ضامن انتشار التحديث على كل threads) |
| `ui/student_management.py` | عمود `card`؛ نص "لا يوجد بطاقة"؛ `tk.Checkbutton`؛ pre-check بطاقة قبل PUT |
| `ui/doctor_management.py` | عمود `card`؛ نص "لا يوجد بطاقة"؛ `tk.Checkbutton`؛ pre-check بطاقة قبل PUT |
| `ui/course_enrollment.py` | إعادة ترتيب pack: btn_frame قبل panels؛ تقليل height |
| `ui/attendance_logs.py` | `tk.Checkbutton` لـ auto_refresh |
| `ui/theme.py` | اختياري: style ttk أو لا |
| `ui/client_time.py` | جديد — مزامنة الوقت مع `/api/settings/sim-time` |
| `ui/live_attendance.py` | استبدال `datetime.now()` بـ `client_time.now()` في الأماكن المحددة |
| `ui/main_window.py` أو `main.py` | استدعاء `client_time.start_sync_thread()` عند بدء التطبيق |
| `ui/visual_schedule_editor.py` | زر ✖ و ✎ في كل خلية ممتلئة |
| `ui/locales/ar.json` و `en.json` | ترجمات جديدة (`*.no_card`, `*.col_card`, `*.card_used_confirm`, `*.card_used_self`) |

---

## 4. خطة التنفيذ بالترتيب

> الترتيب يقلل المخاطر ويسمح بالاختبار التدريجي.

### المرحلة 1 — Backend (لا تكسر الواجهة الحالية)
1. **`api/routes/management_routes.py`**:
   - إضافة `GET /api/cards/lookup`.
   - تعديل `PUT /api/doctors/<id>` لقبول `force_uid_change`.
2. **`api/routes/secretary_routes.py`**:
   - `GET /api/students` يعيد `card_hint` و `is_placeholder_card`.
   - `PUT /api/student/<id>` يقبل `force_uid_change`.
3. **`api/routes/settings_routes.py`**:
   - استدعاء `restore_sim_time_from_db()` آخر `set_sim_time` و `reset_sim_time`.

### المرحلة 2 — ترجمات
4. إضافة كل المفاتيح الجديدة لـ `ar.json` و `en.json`. تشغيل `python scripts/check_i18n.py`.

### المرحلة 3 — UI fixes الصغيرة
5. **`ui/student_management.py`**:
   - عمود `card` + قيمة "لا يوجد"/hint.
   - استبدال نص "بطاقة وهمية" بـ "لا يوجد بطاقة".
   - استبدال `ttk.Checkbutton` بـ `tk.Checkbutton`.
   - pre-check `lookup` في `save()` مع `askyesno`.
6. **`ui/doctor_management.py`**: نفس الـ 4 تغييرات.
7. **`ui/attendance_logs.py`**: استبدال `ttk.Checkbutton` بـ `tk.Checkbutton`.
8. **`ui/course_enrollment.py`**: إعادة ترتيب pack + تقليل height.
9. **`ui/visual_schedule_editor.py`**: أزرار ✖ و ✎ في الخلايا الممتلئة.

### المرحلة 4 — مزامنة الوقت
10. **`ui/client_time.py`** جديد.
11. **`main.py` / `ui/main_window.py`**: استدعاء `start_sync_thread()` عند بدء النافذة الرئيسية.
12. **`ui/live_attendance.py`**: استبدال 5 مواضع `datetime.now()` بـ `client_time.now()`.

### المرحلة 5 — التحقق
13. تشغيل التطبيق:
    - فتح قائمة الطلاب → التأكد من ظهور عمود البطاقة بقيم "لا يوجد" للوهميين.
    - فتح تعديل طالب → التأكد من اختفاء كلمة "وهمية".
    - تنزيل المواد → اختيار طالب → الأزرار مرئية.
    - الإعدادات → checkboxes تستجيب بصرياً.
    - الإعدادات → محاكاة الوقت: تجميد عند 2026-05-12 08:00 → تطبيق → فتح Live Attendance → "آخر تحديث" يعرض 08:00.
    - تعديل دكتور → مسح بطاقة دكتور آخر → ظهور askyesno مع اسمه.
    - تعديل طالب → مسح بطاقة طالب آخر → ظهور askyesno مع اسمه.
    - الجدول البصري → خلية ممتلئة → نقر ✖ → الخلية تختفي.

---

## 5. نقاط حرجة (Gotchas)

- **`tk.Checkbutton` selectcolor**: يجب أن يكون لوناً مختلفاً عن `bg` ليكون المربع مرئياً. استخدم `COLORS["bg_dark"]` على خلفية `COLORS["bg_card"]`.
- **`client_time.now()` ثابت داخل freeze**: لا تستخدمه لحساب `elapsed` (الفرق بين بداية الجلسة والآن) لأن freeze يجعل الفرق 0. للحساب الزمني للمدة، استخدم وقت السيرفر القادم من `/api/live/state` (موجود في الحقل `elapsed_seconds`).
- **`force_uid_change`**: ينقل البطاقة من شخص لآخر، لذا يصبح ذاك الشخص بدون بطاقة. هذا سلوك واعٍ — اشرح في الـ confirm message.
- **`/api/cards/lookup` يستقبل raw UID** ثم يحسب `hash_rfid_uid(uid)` داخلياً للمقارنة. لا تكشف الـ hash للعميل.
- **عرض `card_hint`**: 4 خانات من الـ hash لا تكشف الـ UID الفعلي لكنها كافية للتمييز البصري بين بطاقات مختلفة.

---

## 6. اختبارات تقنية سريعة

```bash
# 1. i18n parity
python scripts/check_i18n.py

# 2. Backend smoke
python -c "import api.app; print('OK')"

# 3. lookup endpoint
curl "http://127.0.0.1:5000/api/cards/lookup?uid=ABCD1234"
# expected: {"success": true, "linked_to": null} OR with linked_to + id + name

# 4. sim time propagation
curl -X POST http://127.0.0.1:5000/api/settings/sim-time \
     -H "Content-Type: application/json" \
     -d '{"mode":"freeze","frozen_at":"2026-05-12T08:00:00"}'
curl http://127.0.0.1:5000/api/settings/sim-time
# expected: simulated_time == 2026-05-12T08:00:00
```

---

تم.
