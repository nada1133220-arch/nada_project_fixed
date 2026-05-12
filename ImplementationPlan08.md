# ImplementationPlan08 — إغلاق الثغرات الأمنية + اختبارات + تجميل UI

## 1. السياق (Context)

`IMPLEMENTATION_REPORT.md` يقول إن خطة 07 نُفّذت بنسبة كبيرة (المراحل 1–4)، لكن المراجعة الفعلية تكشف **3 ثغرات حرجة** تمنع الإصدار الفعلي:

| الثغرة | الحجم | الأثر |
|---|---|---|
| 22 ملف UI لا يزال يستخدم `requests.*` مباشرة بدون `X-Session-Token` | كبير | لو فعّلنا `@require_role`، الواجهة كلها ستعطل (401) |
| `@require_role` مطبق فقط في `auth_routes` و `doctor_portal_routes` (2/8 من ملفات routes) | كبير | أي مستخدم مسجّل يقدر يستدعي أي endpoint عبر cURL — السكرتيرة تستطيع تبرير الغياب نظرياً، الدكتور يقدر يحذف طلاباً |
| لا توجد معالجة 401 في UI — انتهاء الجلسة يكسر التطبيق صامتاً | متوسط | بعد 12 ساعة من الإقلاع، التطبيق يصبح غير قابل للاستخدام دون إعادة دخول يدوية |

إضافة لذلك:
- اختبارات end-to-end للأدوار لم تتم (مذكورة في القسم "متوسطة الأولوية" بالتقرير).
- Design System كاملاً مؤجل — يمكن البدء بأول قطعة منه (Toast notifications + Empty states) كأقل تدخل.

**الهدف**: إغلاق الثغرات الأمنية، إجراء اختبار شامل للأدوار، ووضع أساس Design System قابل للتوسع لاحقاً.

---

## 2. الإصلاحات

### 2.1 [حرج] تحويل كل ملفات UI إلى `http_client`

**الـ 22 ملف**:

| المجموعة | الملفات |
|---|---|
| تم تحويلها | `login_window.py`, `http_client.py`, `main_window.py`* (يحتاج توسيع) |
| تستخدم `requests` للـ API | `student_management.py`, `doctor_management.py`, `course_management.py`, `course_enrollment.py`, `hall_management.py`, `attendance_report.py`, `attendance_logs.py`, `alerts_panel.py`, `visual_schedule_editor.py`, `recent_scans.py`, `weekly_timetable.py`, `holidays_panel.py`, `backup_panel.py`, `settings_window.py`, `live_attendance.py`, `excel_import.py`, `diagnostics_panel.py` |
| Standalone (تتصل بأجهزة) | `rfid_scanner_dialog.py`, `client_time.py` — قد تحتاج token أو لا حسب الـ endpoint |

**الإجراء الميكانيكي** لكل ملف:
1. استبدال `import requests` بـ `from ui import http_client`.
2. استبدال:
   - `requests.get(f"{API_BASE}/api/...", params=..., timeout=...)` → `http_client.api_get("/api/...", params=...)`
   - `requests.post(...)` → `http_client.api_post(...)`
   - `requests.put(...)` → `http_client.api_put(...)`
   - `requests.delete(...)` → `http_client.api_delete(...)`
3. الاحتفاظ بـ `requests.exceptions.*` للـ exception handling (لا يستلزم استبدال).
4. التحقق أن `http_client` يحقن `X-Session-Token` تلقائياً.

**تحقق من تصميم `http_client`**: لو لم يتعامل مع 401 بإعادة توجيه للـ login، أضف ذلك:

```python
# ui/http_client.py
def _handle_response(r):
    if r.status_code == 401:
        _on_session_expired()  # callback registered by main_window
    return r

_session_expired_cb = None
def on_session_expired(cb):
    global _session_expired_cb
    _session_expired_cb = cb

def _on_session_expired():
    if _session_expired_cb:
        _session_expired_cb()
```

في `main_window.py`:
```python
http_client.on_session_expired(self._handle_session_expired)
def _handle_session_expired(self):
    messagebox.showwarning(t("warning"), t("auth.session_expired"))
    if self.on_logout:
        self.on_logout()
```

### 2.2 [حرج] تطبيق `@require_role` على باقي routes

**الملفات + المسارات**:

#### `api/routes/dean_routes.py`
```python
@dean_bp.route("/api/justifications", methods=["POST"])
@require_role("admin", "dean", "dean_assistant")
def add_justification(): ...

@dean_bp.route("/api/justifications/<int:jid>", methods=["DELETE"])
@require_role("admin", "dean", "dean_assistant")
def delete_justification(jid): ...

# GET justifications — يقرأها الجميع
@dean_bp.route("/api/justifications", methods=["GET"])
@require_role("admin", "dean", "dean_assistant", "secretary")
def get_justifications(): ...

# Holidays
@dean_bp.route("/api/holidays", methods=["POST", "DELETE"])
@require_role("admin", "dean", "dean_assistant")
```

#### `api/routes/settings_routes.py`
```python
@settings_bp.route("/api/settings/sim-time", methods=["POST"])
@require_role("admin")
def set_sim_time(): ...

@settings_bp.route("/api/settings/sim-time/reset", methods=["POST"])
@require_role("admin")
def reset_sim_time(): ...
```

#### `api/routes/secretary_routes.py`
```python
@secretary_bp.route("/api/admin/seed-demo", methods=["POST"])
@require_role("admin")
def seed_demo_endpoint(): ...

@secretary_bp.route("/api/admin/wipe-data", methods=["POST"])
@require_role("admin")
def wipe_data(): ...

# CRUD على الطلاب — للأدوار الإدارية
@secretary_bp.route("/api/students", methods=["POST"])
@secretary_bp.route("/api/student/<int:student_id>", methods=["PUT", "DELETE"])
@require_role("admin", "dean", "dean_assistant", "secretary")
```

#### `api/routes/management_routes.py`
- CRUD على الدكاترة/المواد/القاعات/الجداول/التسجيل: `@require_role("admin", "dean", "dean_assistant", "secretary")`.
- GET للقراءة: `@require_role("admin", "dean", "dean_assistant", "secretary", "doctor")` (الدكتور يقرأ لاطلاع).

#### `api/routes/scanner_routes.py`
- `/api/scan` — **لا** يحتاج role auth (يأتي من جهاز RFID بـ device_token).
- `/api/scan/recent`, `/api/live/state` — تحتاج role auth.

**ملاحظة**: عند تطبيق هذا، يجب تحويل `http_client` أولاً وإلا تنكسر الواجهة بالكامل. **الترتيب**: 2.1 → 2.2.

### 2.3 [متوسط] معالجة 401 في الـ UI

ذكرناه ضمن 2.1. ترجمات إضافية:
```json
"auth.session_expired": "انتهت الجلسة، الرجاء تسجيل الدخول من جديد",
"auth.reconnecting": "إعادة الاتصال..."
```

### 2.4 [متوسط] إصلاحات RTL المتبقية

في الـ TODO list بالتقرير:
- استبدال `padx=(0, 12)` بـ `padx=pad_x(0, 12)` في الملفات التي يهم فيها الاتجاه.
- استخدام `rtl_columns()` في تعريف أعمدة Treeview.

**الملفات الأكثر أولوية** (التي ظهرت فيها مشاكل بصرية):
- `ui/attendance_logs.py` — شريط الفلاتر فيه `padx=(0, 12)` متعدد.
- `ui/visual_schedule_editor.py` — شبكة الأيام (Sat → Fri).
- `ui/course_management.py` — تبويبات.
- `ui/student_management.py` — toolbar.

### 2.5 [اختبار] خطة الاختبار الشامل

**ملف جديد**: `tests/manual_role_tests.md` يوثق كل سيناريو:

1. **تسجيل دخول `admin`**:
   - القائمة تعرض: Dashboard, Students, Doctors, Courses, Halls, Visual Schedule, Live Attendance, Reports, Logs, Alerts, **Notes Inbox**, **Justify Absence**, Holidays, Backup, **Settings (sim-time)**, **Accounts**, Diagnostics.
   - `POST /api/settings/sim-time` ينجح.
   - إنشاء حساب جديد ينجح.

2. **تسجيل دخول `dean`**:
   - القائمة تعرض كل ما للـ admin **ما عدا** Settings (sim-time) و Seed/Wipe.
   - **يقدر** يبرّر غياباً.
   - **يقدر** ينشئ حسابات.

3. **تسجيل دخول `dean_assistant`**:
   - نفس `dean` **ما عدا**: لا يقدر إنشاء حسابات، لا يقدر backup.
   - يقدر يبرر غياب → يعمل.

4. **تسجيل دخول `secretary`**:
   - CRUD كامل، تقارير، Excel.
   - **يجب** أن يرى Notes Inbox.
   - **يحاول** `POST /api/justifications` عبر cURL → **403**.
   - **يحاول** فتح Accounts → 403 أو لا تظهر في الـ nav.

5. **تسجيل دخول `doctor`** (إنشاء حساب دكتور أولاً عبر admin):
   - القائمة تعرض: Dashboard, My Courses, My Students, My Notes, Live Attendance (موادّه), Reports (موادّه), Logs (موادّه), Alerts (طلابه).
   - **لا يرى** Students/Doctors/Courses CRUD.
   - يضيف ملاحظة → تظهر في `notes_inbox` للسكرتيرة.

6. **اختبار انتهاء الجلسة**:
   - تسجيل دخول، انتظار/حذف الـ token من DB يدوياً، محاولة إجراء → ظهور رسالة "انتهت الجلسة" وإعادة توجيه.

7. **اختبار اللغة**:
   - تبديل ar ↔ en، التحقق من RTL/LTR في كل صفحة، عدم وجود مفاتيح ترجمة معلَّقة (`*.title`).

### 2.6 [مؤجل من 07] أساسات Design System

**ملف جديد**: `ui/components/toast.py` (الأبسط وأكثر فائدة):
```python
def show_toast(parent, message, variant="info", duration=3000):
    """Floating notification at bottom-right; auto-dismiss after duration ms."""
```
- استبدال **بعض** `messagebox.showinfo()` بـ `show_toast()` للإجراءات السريعة (حفظ، حذف).
- الـ `messagebox` للأخطاء الحرجة فقط.

**ملف جديد**: `ui/components/empty_state.py`:
```python
def empty_state(parent, icon, title, description, action_label=None, action_cmd=None):
    """Display centered empty-state card with optional CTA button."""
```
استعمالها في:
- `notes_inbox` عند عدم وجود ملاحظات.
- `doctor_dashboard` عند عدم وجود مواد.
- `attendance_logs` عند نتائج فارغة.

**ملف جديد**: `ui/components/badge.py` لشارات الأدوار:
```python
def role_badge(parent, role):
    """Returns a small colored badge for the role."""
```
استعماله في:
- شريط الهيدر بجانب اسم المستخدم.
- صفحة الحسابات بجانب كل صف.

---

## 3. خطة التنفيذ بالترتيب

> **الترتيب صارم**: لا تنتقل لخطوة قبل إنهاء سابقتها لتجنب كسر التطبيق.

### المرحلة 1 — تحويل الـ UI لاستخدام `http_client` (الأولوية القصوى)
1. تأكد من `http_client.py` يدعم `on_session_expired` callback.
2. حدّث `main_window.py` ليسجل الـ callback.
3. حوّل الملفات بهذا الترتيب (الأقل خطورة إلى الأكثر استخداماً):
   - `diagnostics_panel.py`, `recent_scans.py`, `client_time.py`
   - `attendance_logs.py`, `attendance_report.py`, `weekly_timetable.py`
   - `backup_panel.py`, `holidays_panel.py`, `excel_import.py`
   - `hall_management.py`, `live_attendance.py`
   - `alerts_panel.py`, `course_enrollment.py`
   - `visual_schedule_editor.py`, `course_management.py`
   - `student_management.py`, `doctor_management.py`
   - `settings_window.py`, `rfid_scanner_dialog.py`
4. اختبار: تسجيل دخول → جميع الصفحات تعمل كما قبل.

### المرحلة 2 — تطبيق `@require_role` على كل routes
5. `dean_routes.py` — justifications + holidays.
6. `settings_routes.py` — sim-time.
7. `secretary_routes.py` — seed/wipe/CRUD.
8. `management_routes.py` — CRUD على كل الكيانات.
9. `scanner_routes.py` — recent/live (تستثني `/api/scan`).
10. اختبار كل مسار محظور عبر cURL: يجب 403.

### المرحلة 3 — اختبارات يدوية شاملة
11. تنفيذ السيناريوهات الـ 7 من 2.5.
12. توثيق النتائج في `tests/manual_role_tests_results.md`.
13. إصلاح أي مشاكل ظهرت.

### المرحلة 4 — RTL polish
14. تطبيق `pad_x()` و `rtl_columns()` على الملفات الأربعة المذكورة.
15. تبديل اللغة في كل صفحة والتحقق البصري.

### المرحلة 5 — أساسات Design System (اختياري لو الوقت سمح)
16. `ui/components/toast.py`.
17. `ui/components/empty_state.py`.
18. `ui/components/badge.py`.
19. استخدامها في 3–5 أماكن واضحة كنموذج.

---

## 4. ملفات حرجة

| الملف | التعديل | المرحلة |
|---|---|---|
| `ui/http_client.py` | إضافة `on_session_expired` hook | 1 |
| `ui/main_window.py` | تسجيل الـ hook | 1 |
| **17 ملف UI** | استبدال `requests` بـ `http_client` | 1 |
| `api/routes/dean_routes.py` | `@require_role` | 2 |
| `api/routes/settings_routes.py` | `@require_role` | 2 |
| `api/routes/secretary_routes.py` | `@require_role` | 2 |
| `api/routes/management_routes.py` | `@require_role` | 2 |
| `api/routes/scanner_routes.py` | `@require_role` على بعض المسارات | 2 |
| `tests/manual_role_tests.md` | جديد | 3 |
| `tests/manual_role_tests_results.md` | جديد | 3 |
| 4 ملفات UI | `pad_x`, `rtl_columns` | 4 |
| `ui/components/{toast,empty_state,badge}.py` | جديد | 5 |
| `ui/locales/{ar,en}.json` | `auth.session_expired`, `auth.reconnecting` | 1 |

---

## 5. اختبارات نهائية (Acceptance)

```bash
# 1. Syntax
python -m compileall -q .

# 2. i18n
python scripts/check_i18n.py

# 3. Auth flows
curl -X POST http://127.0.0.1:5000/api/auth/login \
     -d '{"username":"secretary","password":"secretary123"}' \
     -H "Content-Type: application/json"
# → token

curl -X POST http://127.0.0.1:5000/api/justifications \
     -H "X-Session-Token: <secretary-token>" \
     -d '{"student_id":1,"from_date":"2026-01-01","to_date":"2026-01-05","reason":"test"}'
# → 403 (السكرتيرة لا يحقّ لها)

curl -X POST http://127.0.0.1:5000/api/justifications \
     -H "X-Session-Token: <dean-token>" \
     -d '{"student_id":1,"from_date":"2026-01-01","to_date":"2026-01-05","reason":"test"}'
# → 200

# 4. Doctor portal
curl -H "X-Session-Token: <doctor-token>" \
     http://127.0.0.1:5000/api/doctor/me/courses
# → موادّه فقط

curl -H "X-Session-Token: <doctor-token>" \
     http://127.0.0.1:5000/api/students/all
# → 403
```

---

## 6. نقاط حرجة

- **قبل المرحلة 2 (`@require_role`)**: تأكد من إنهاء المرحلة 1 بالكامل. لو تجاوزت 2.1 وقفزت لـ 2.2، الواجهة كلها تعطّل.
- **`rfid_scanner_dialog.py`** يستخدم endpoints قد لا تحتاج auth (الجهاز يرسل device_token وليس session_token). اقرأ الكود قبل التحويل واترك endpoints الجهاز بدون token.
- **عند 401**: تأكد أن الـ callback لا يُستدعى من thread خلفي مباشرة — مرّره عبر `widget.after(0, ...)` لتجنب TclError.
- **اختبار الدكتور** يتطلب: (أ) إنشاء حساب دكتور عبر `accounts_management`، (ب) ربط الحساب بسجل دكتور موجود (`user_id` على `doctors` table). قد يكون منسي في الواجهة الحالية — تحقق من `accounts_management.py` يدعم هذا الربط.
- **الـ migration 003** ينشئ حسابات `dean` و `dean_assistant`. تأكد من قراءة `IMPLEMENTATION_REPORT.md` للحصول على كلمات المرور الافتراضية.
- **Design System (المرحلة 5) اختيارية تماماً** — لا تبدأ بها قبل اكتمال 1–4 ولا تستثمر فيها لو الوقت ضيق. هي تجميل ليس وظيفة.

---

## 7. ملاحظة على الخطة 07

الخطة 07 كانت طموحة ومنفّذة جيداً، لكنها تركت **شبه أمان** (security illusion): الـ backend عنده decorator موجود ومستخدم في ملفين، لكن باقي ملفات routes بدون حماية، والـ UI لا يرسل الـ token. النتيجة: الأمان غير مفعّل عملياً رغم وجود البنية التحتية له.

**خطة 08 تكمل هذا فقط** — لا تضيف ميزات جديدة، تربط ما بُني.

---

## 8. الترتيب الموصى به

ابدأ بـ **المرحلة 1** كاملة (تحويل UI). شغّل التطبيق وتأكد أن كل شيء يعمل **مع** token محقَن لكن **بدون** فرض role.
ثم **المرحلة 2** (`@require_role`) — هنا ستظهر مشاكل حقيقية يجب إصلاحها بسرعة.
ثم **3 + 4** سوياً.
**5 اختياري** أو مؤجل لخطة 09.

تم.
