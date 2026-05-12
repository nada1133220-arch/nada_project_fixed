# ImplementationPlan06 — تثبيت التطبيق + سجلات الأخطاء

## 1. السياق (Context)

أثناء التشغيل الفعلي ظهرت 3 فئات من المشاكل:

### أ. خطأ Tkinter متكرر بعد إغلاق صفحات
```
_tkinter.TclError: invalid command name ".!frame3.!frame3.!canvas2.!frame.!labelframe2.!label"
File "ui/settings_window.py", line 656, in update
    self.sim_status_label.config(text=text)
```
وأيضاً في [`ui/attendance_logs.py`](ui/attendance_logs.py):
```
File "ui/attendance_logs.py", line 394, in _schedule_auto_refresh
    self.refresh()
File "ui/attendance_logs.py", line 231, in refresh
    for r in self.tree.get_children():
_tkinter.TclError: invalid command name ".!frame6.!frame3.!frame14.!frame3.!treeview"
```
**السبب**: كل من `_refresh_sim_time_status()` و `_schedule_auto_refresh()` يستدعي `self.parent.after(N, self_method)` مما يجعلهم يستمرون بمحاولة تعديل widgets بعد أن يغيّر المستخدم تبويبة (وتُمسح الـ widgets). الـ closure `update()` يحمل مرجعاً لـ `self.sim_status_label` المحذوف.

### ب. خطأ HTTP 500 من جهاز السكانر
```
[RFID] بطاقة: 80831655
[HTTP] إرسال GET... 80831655
[HTTP] الجواب: 500
[HTTP] خطأ: 500
```
السجل `data/scan_debug.log` يُظهر فقط أن الطلب وصل:
```
uid=80831655 device=DEVICE001 token=FXaDz7bb340z56qdJvkveA5m9ElkXpv5 role=HALL
```
**لا يوجد أي stack trace** — لأن Flask debug=off ولا يوجد file logger. الـ exception يحدث في `process_doctor_scan()` بسبب توقع `device.get("device_id", "")` لكن `device` ينتج من `validate_device()` بحقول مختلفة. سنتحقق ونوثق.

### ج. لا توجد لوحة مرئية للسجلات داخل التطبيق
المستخدم سأل: **"وين أراجع السجلات حتى الخطأ 500 يظهر بالسجلات؟"** الجواب الحالي: `data/scan_debug.log` (بدائي + غير محمي + لا يحتوي على stack traces). نحتاج:
- ملف `data/errors.log` مخصص للأخطاء مع stack trace.
- زر "فتح مجلد السجلات" في الإعدادات.
- صفحة "تشخيص" تعرض آخر 200 سطر من ملفات السجل داخل الواجهة.

---

## 2. الإصلاحات بالتفصيل

### 2.1 إصلاح TclError في `settings_window.py` و `attendance_logs.py`

**الفكرة**: قبل كل `after()` recursive، تحقق أن الـ widget لا يزال موجوداً بـ `winfo_exists()` + خزن flag `_destroyed` على المكوّن.

**`ui/settings_window.py`** — السطر ~640-660 (`_refresh_sim_time_status`):

```python
def _refresh_sim_time_status(self):
    # Stop if the widget tree was destroyed
    try:
        if not self.sim_status_label.winfo_exists():
            return
    except (tk.TclError, AttributeError):
        return

    def do():
        try:
            r = requests.get(f"{API_BASE}/api/settings/sim-time", timeout=5).json()
            if not r.get("success"):
                return
            real = r.get("real_time", "")
            sim = r.get("simulated_time", "")
            mode = r.get("mode", "off")
            text = (f"{t('settings.sim_current_real')}: {real}\n"
                    f"{t('settings.sim_current_simulated')}: {sim}  ({mode})")

            def update():
                # Re-check inside the UI thread
                try:
                    if not self.sim_status_label.winfo_exists():
                        return
                    self.sim_status_label.config(text=text)
                    self.sim_mode_var.set(mode)
                    # ... rest
                except tk.TclError:
                    return
            self.parent.after(0, update)
        except Exception:
            pass
    threading.Thread(target=do, daemon=True).start()

    # Reschedule only if still alive
    try:
        if self.sim_status_label.winfo_exists():
            self.parent.after(3000, self._refresh_sim_time_status)
    except tk.TclError:
        pass
```

**`ui/attendance_logs.py`** — السطر ~388-395 (`_schedule_auto_refresh`):

```python
def _schedule_auto_refresh(self):
    try:
        if not self.tree.winfo_exists():
            return
    except (tk.TclError, AttributeError):
        return
    if not self._auto_refresh.get():
        return
    self.refresh()
    self._auto_refresh_job = self.parent.after(5000, self._schedule_auto_refresh)
```

وفي `refresh()` نضيف protection مماثل في بداية الدالة.

**حل أعم وأنظف**: إضافة `WidgetGuard` helper في `ui/theme.py`:

```python
def safe_after(widget, delay_ms, callback):
    """Like widget.after(), but stops if widget is destroyed before the call."""
    def wrapped():
        try:
            if widget.winfo_exists():
                callback()
        except tk.TclError:
            pass
    return widget.after(delay_ms, wrapped)
```

ثم استبدال كل `self.parent.after(N, self.method)` في:
- `ui/settings_window.py` (sim time)
- `ui/attendance_logs.py` (auto refresh)
- `ui/live_attendance.py` (تحديث elapsed)
- `ui/main_window.py` (_tick)
- أي ملف آخر فيه `.after(`

---

### 2.2 سبب الخطأ 500 وإصلاحه

أحد الأسباب المحتملة في [`api/routes/scanner_routes.py:235`](api/routes/scanner_routes.py#L235) (داخل `process_doctor_scan`):

```python
def process_doctor_scan(doctor, device, *, hashed_uid=None, uid_hint=None):
    session = get_session()
    try:
        hall_id = device["hall_id"]
        device_id_str = device.get("device_id", "")
```

دالة `validate_device()` ترجع:
```python
return True, {"id": device.id, "hall_id": hall_id, "device_id": device_id}, "OK"
```

— الحقول صحيحة. لكن في الـ `scan_card()`:

```python
is_valid, device, message = validate_device(device_id, device_token)
...
hashed_uid = hash_rfid_uid(uid)
card_type, card_holder = identify_card_type(hashed_uid)
uid_hint = _uid_hint(uid)
hall_id = device.get("hall_id") if device else None

if card_type == "doctor":
    _add_recent_scan(...)
    return process_doctor_scan(card_holder, device, hashed_uid=hashed_uid, uid_hint=uid_hint)
```

هذا الجزء سليم. **السبب الأرجح**: عند جلسة دكتور مفتوحة بالفعل، `close_session(sid)` يفشل بسبب قيد في DB أو exception من `check_attendance_alerts()`. أو: الكود الجديد في `_log_scan` يستخدم `time_provider.now()` الذي قد يكون `None` بسبب bug.

**الحل المضمون**: إضافة logging شامل ليطبع كامل الـ stack trace في كل route.

---

### 2.3 نظام Logging شامل

**ملف جديد**: [`utils/logger.py`](utils/logger.py)

```python
"""Central logging configuration. Writes to data/errors.log + console."""
import logging
import os
from logging.handlers import RotatingFileHandler

_LOG_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
os.makedirs(_LOG_DIR, exist_ok=True)

_ERROR_LOG = os.path.join(_LOG_DIR, "errors.log")
_APP_LOG = os.path.join(_LOG_DIR, "app.log")

_configured = False


def setup_logging():
    global _configured
    if _configured:
        return
    _configured = True

    fmt = logging.Formatter(
        "[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Error log (rotating, 5MB × 3 files)
    err_handler = RotatingFileHandler(_ERROR_LOG, maxBytes=5*1024*1024,
                                       backupCount=3, encoding="utf-8")
    err_handler.setLevel(logging.WARNING)
    err_handler.setFormatter(fmt)

    # App log (rotating, 10MB × 3)
    app_handler = RotatingFileHandler(_APP_LOG, maxBytes=10*1024*1024,
                                       backupCount=3, encoding="utf-8")
    app_handler.setLevel(logging.INFO)
    app_handler.setFormatter(fmt)

    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.addHandler(err_handler)
    root.addHandler(app_handler)

    # Quieter library loggers
    logging.getLogger("werkzeug").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)


def get_logger(name):
    setup_logging()
    return logging.getLogger(name)
```

**التطبيق في `api/app.py`**:
```python
from utils.logger import setup_logging, get_logger
setup_logging()
log = get_logger("api.app")

@app.errorhandler(500)
def server_error(e):
    log.exception("500 Internal Server Error")  # كامل stack trace
    return jsonify({"success": False, "error": "Internal server error"}), 500

@app.errorhandler(Exception)
def unhandled_exception(e):
    log.exception(f"Unhandled exception: {e}")
    return jsonify({"success": False, "error": str(e)}), 500
```

**التطبيق في `api/routes/scanner_routes.py`** (وكل route):
```python
from utils.logger import get_logger
log = get_logger("scanner")

@scanner_bp.route("/api/scan", methods=["POST", "GET"])
def scan_card():
    try:
        # ... existing code
    except Exception:
        log.exception("scan_card failed: uid=%s device=%s", uid, device_id)
        return jsonify({"success": False, "error": "internal"}), 500
```

وكذلك نلف الـ `process_doctor_scan` و `process_student_scan` بـ `try/except` يسجل stack trace.

---

### 2.4 صفحة تشخيص داخل التطبيق (Diagnostics Panel)

**ملف جديد**: [`ui/diagnostics_panel.py`](ui/diagnostics_panel.py)

ميزات:
- 3 تبويبات: `errors.log`, `app.log`, `scan_debug.log`.
- زر "تحديث" يقرأ آخر 200 سطر.
- زر "فتح المجلد" يفتح `data/` في Explorer.
- زر "مسح" يفرغ الملف (مع تأكيد).
- زر "تصدير" يحفظ نسخة باسم `logs_export_YYYYMMDD.zip`.

**إدماج**: تبويبة جديدة في القائمة الجانبية ضمن `t("main.nav_system_section")` باسم `t("diagnostics.title")`.

**نقطة API مساعدة** (`api/routes/management_routes.py`):
```python
@mgmt_bp.route("/api/diagnostics/log", methods=["GET"])
def get_log_tail():
    """Return last N lines of a named log file."""
    name = request.args.get("name", "errors")
    lines = int(request.args.get("lines", 200))
    log_files = {
        "errors": "data/errors.log",
        "app": "data/app.log",
        "scan": "data/scan_debug.log",
    }
    path = log_files.get(name)
    if not path or not os.path.exists(path):
        return jsonify({"success": True, "content": "", "path": path})
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            content = f.readlines()[-lines:]
        return jsonify({"success": True, "content": "".join(content), "path": path})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500
```

---

### 2.5 إصلاح ملف `scan_debug.log` (الترميز + الحجم)

ملاحظات على الموجود في [`api/routes/scanner_routes.py:113-122`](api/routes/scanner_routes.py#L113):
- يفتح بـ append بدون encoding → قد يتعطّل على Windows مع نصوص عربية.
- يدوّر الملف يدوياً إلى `.old` فقط (يفقد التاريخ).

**الحل**: استبدال هذا الـ block بـ logger من `utils/logger.py`:
```python
log_scan = get_logger("scan_debug")
log_scan.info("uid=%s device=%s token=%s role=%s",
              uid, device_id, device_token, device_role)
```
يستخدم `RotatingFileHandler` تلقائياً مع 3 نسخ.

---

### 2.6 (إضافي) عرض رسائل خطأ السكانر في الواجهة

عند 500، الجهاز يطبع "خطأ: 500" — مفيد إذا الواجهة كشفت ذلك أيضاً في **Recent Scans**. التعديل في `_add_recent_scan` لإضافة "server_error" detail عند Exception.

---

## 3. مكان السجلات (إجابة سؤال المستخدم)

**بعد تطبيق هذه الخطة**، ستجد السجلات في:

| الملف | محتواه | متى يُكتب فيه |
|---|---|---|
| `data/errors.log` | **كل الـ exceptions** مع stack trace + الـ 500 errors | تلقائياً عند أي خطأ خادم |
| `data/app.log` | INFO + سجلات النظام العامة | كل عمليات الـ API |
| `data/scan_debug.log` | كل عملية مسح بطاقة (uid/device/token/result) | عند كل `/api/scan` |
| `data/server.log` | stdout الخادم | عند تشغيل `run.bat` |
| جدول `scan_logs` في DB | كل محاولة مسح بنتيجة + سبب الفشل | عبر `_log_scan()` |

**واجهة التطبيق** بعد المرحلة 2.4:
- القائمة الجانبية → النظام → **التشخيص** → فتح آخر 200 سطر من أي ملف.

**فتح يدوي**:
```
C:\Users\acer\Documents\المشاريع\مشروعي2\nada_project_fixed\data\errors.log
```

---

## 4. خطة التنفيذ بالترتيب

### المرحلة 1 — Logging أساسي (يجب أن تأتي أولاً لكشف باقي المشاكل)
1. إنشاء [`utils/logger.py`](utils/logger.py).
2. استدعاء `setup_logging()` في رأس [`api/app.py`](api/app.py).
3. تسجيل `@app.errorhandler(500)` و `@app.errorhandler(Exception)` ليكتبا stack trace.
4. لف `scan_card()`, `process_doctor_scan()`, `process_student_scan()` بـ try/except + log.exception.
5. **تجربة فورية**: إعادة تشغيل الخادم، تمرير بطاقة دكتور → يجب أن يظهر السبب الفعلي في `data/errors.log`.

### المرحلة 2 — إصلاح 500 (بعد كشف السبب)
6. بناءً على ما يظهر في errors.log، تطبيق الإصلاح المناسب. السيناريوهات الأرجح:
   - **سيناريو A**: `close_session()` يفشل بسبب `time_provider.now()` المجمَّد (يطبق `end_timestamp < start_timestamp` → exception). الحل: في `close_session`، لو وقت الانتهاء قبل البداية، استخدم `start_timestamp + 1` بدل الرفض.
   - **سيناريو B**: `check_attendance_alerts()` يفشل بسبب DB lock. الحل: تشغيله async في thread.
   - **سيناريو C**: `_log_scan()` ينشئ session ثانية على نفس DB → SQLite locked. الحل: تمرير الـ session الحالية.
   - الإصلاح يُحدّد بعد قراءة الـ stack trace.

### المرحلة 3 — إصلاح Tkinter TclError
7. إضافة `safe_after()` helper في `ui/theme.py`.
8. استبدال كل recursive `after()` callbacks في:
   - `ui/settings_window.py` (`_refresh_sim_time_status`)
   - `ui/attendance_logs.py` (`_schedule_auto_refresh`)
   - `ui/live_attendance.py` (إن وُجد)
9. إضافة `winfo_exists()` guards داخل callbacks.

### المرحلة 4 — صفحة التشخيص
10. مسار `GET /api/diagnostics/log` في [`management_routes.py`](api/routes/management_routes.py).
11. ملف [`ui/diagnostics_panel.py`](ui/diagnostics_panel.py).
12. إضافة التبويبة في [`ui/main_window.py`](ui/main_window.py) ضمن قسم النظام.
13. ترجمات `diagnostics.*`.

### المرحلة 5 — تحقق
14. تشغيل التطبيق، فتح صفحات الإعدادات وسجلات الحضور، تغيير التبويبة بسرعة → **لا أخطاء TclError**.
15. مسح بطاقة دكتور → النجاح أو رسالة خطأ واضحة.
16. فتح صفحة التشخيص → ظهور آخر الـ logs.

---

## 5. ملفات حرجة

| الملف | التغيير | المرحلة |
|---|---|---|
| `utils/logger.py` | جديد | 1 |
| `api/app.py` | setup_logging + errorhandlers | 1 |
| `api/routes/scanner_routes.py` | try/except + log.exception على كل route | 1 |
| `api/controllers/attendance_controller.py` | إصلاح close_session حسب السبب | 2 |
| `ui/theme.py` | إضافة `safe_after()` | 3 |
| `ui/settings_window.py` | winfo_exists guards | 3 |
| `ui/attendance_logs.py` | winfo_exists guards | 3 |
| `api/routes/management_routes.py` | `/api/diagnostics/log` | 4 |
| `ui/diagnostics_panel.py` | جديد | 4 |
| `ui/main_window.py` | تبويبة التشخيص | 4 |
| `ui/locales/ar.json` + `en.json` | `diagnostics.*` | 4 |

---

## 6. مفاتيح ترجمة جديدة

```json
"diagnostics.title": "التشخيص / سجلات النظام",
"diagnostics.tab_errors": "الأخطاء (errors.log)",
"diagnostics.tab_app": "النظام (app.log)",
"diagnostics.tab_scan": "مسح البطاقات (scan_debug.log)",
"diagnostics.refresh": "تحديث",
"diagnostics.open_folder": "فتح المجلد",
"diagnostics.clear": "مسح الملف",
"diagnostics.export": "تصدير",
"diagnostics.clear_confirm": "هل تريد مسح هذا السجل؟ لا يمكن التراجع.",
"diagnostics.lines_loaded": "تم تحميل {n} سطر",
"diagnostics.empty": "السجل فارغ",
"diagnostics.path_label": "المسار: {path}",
"main.nav_diagnostics": "التشخيص"
```

---

## 7. نقاط حرجة

- **قبل الإصلاح**: شغّل المرحلة 1 (logger) فقط أولاً → أعد تشغيل الخادم → كرر مسح البطاقة → افتح `data/errors.log` → ابعث/الصق محتواه. الإصلاح في المرحلة 2 يعتمد على ذلك.
- **`safe_after()` ليس وقاية كاملة**: حتى مع `winfo_exists()`، الـ widget قد يُمسح بين الفحص والـ `.config()`. ضع `try/except tk.TclError` حول الاستدعاء أيضاً.
- **logger في multithread**: `logging` في Python آمن thread-wise، لكن `RotatingFileHandler` على Windows قد يقفل الملف عند الـ rotation. حدد `delay=True` في الـ handler إن حصل issue.
- **مسار `data/`**: تأكد من وجوده قبل أي محاولة كتابة (يفعله `setup_logging`).

---

تم. ابدأ بالمرحلة 1 (logger) لتحصل على stack trace فعلي لمشكلة الـ 500.
