# ImplementationPlan09 — الإصلاحات الأخيرة قبل الإصدار

## 1. السياق (Context)

بعد فحص شامل للمشروع بعد خطط 04–08، الحالة العامة:

✅ **يعمل**: 27 وحدة تستورد، 85/85 زر لها `command=`، i18n متزامن، `@require_role` مطبق في 7/8 ملفات routes (64 موضع)، معالجة 401 موجودة في `http_client` + `main_window`.

🟡 **متبقّي** — تجميع كل ما لم يكتمل من 04→08:
1. **4 مواضع `requests` خام** متناثرة في `excel_import.py`, `client_time.py`, `main_window.py` — هذه طلبات لا ترسل `X-Session-Token` فستفشل عند فرض `@require_role`.
2. **اختبار يدوي للأدوار الـ5 لم يتم** (مذكور في خطة 08، لم يُنفّذ).
3. **Design System كاملاً مؤجَّل** من خطة 07.
4. **رابط حساب الدكتور بسجل الـ Doctor** غير واضح — هل واجهة `accounts_management` تسمح بربط `User.id` بـ `Doctor.user_id`؟
5. **مفاتيح ترجمة محتملة ناقصة** قد تظهر فقط عند التشغيل الفعلي للأدوار.
6. **RTL polish** لم يكتمل: `pad_x()` غير مطبَّق في كل المواضع التي تستخدم `padx=(left, right)`.
7. **بعض المسارات قد لا تزال بدون `@require_role`** — يجب التحقق المتعمق (`secretary_routes.py` فيه 7، `dean_routes.py` فيه 6، هل غطّت كل routes؟).

**الهدف**: إغلاق كل البنود أعلاه ووضع المشروع جاهزاً للإصدار النهائي.

---

## 2. الإصلاحات

### 2.1 [حرج — دقائق] استبدال `requests` المتبقية بـ `http_client`

#### `ui/excel_import.py`
السطر 177:
```python
r = requests.post(f"{API_BASE}/api/import/excel", files=files, data={...})
```
**التحويل**: `http_client` يحتاج دعم `files=` (multipart upload). إذا لم يدعمها بعد، أضف:
```python
# ui/http_client.py
def api_post_file(path, files, data=None):
    headers = {"X-Session-Token": _token}
    return requests.post(f"{API_BASE}{path}", files=files, data=data,
                         headers=headers, timeout=30)
```
ثم في `excel_import.py`:
```python
r = http_client.api_post_file("/api/import/excel", files=files, data={...})
```

السطر 229 (تنزيل القالب):
```python
r = http_client.api_get("/api/template/download", stream=True)
```
يحتاج `http_client.api_get` يدعم `stream=True` ويعيد كامل الـ Response object.

#### `ui/client_time.py`
السطر 28: `/api/settings/sim-time` يتطلب admin فقط الآن (`@require_role("admin")`). لكن `client_time.py` يعمل في **كل** الأدوار لمزامنة الوقت — يجب جعل المسار **بدون auth** للقراءة (GET فقط)، أو إنشاء مسار عام:

**خيار A** (الموصى به): إنشاء `GET /api/time/current` بدون auth يرجع `{real_time, simulated_time, mode}`:
```python
# api/routes/settings_routes.py
@settings_bp.route("/api/time/current", methods=["GET"])
def get_current_time():
    # No auth required - public endpoint
    return jsonify({
        "real_time": datetime.now().isoformat(timespec="seconds"),
        "simulated_time": time_provider.now().isoformat(timespec="seconds"),
        "mode": _get_setting_value("sim_time_mode", "off"),
    })
```
وفي `client_time.py` يستدعي `/api/time/current` بدل `/api/settings/sim-time`.

**خيار B**: استخدام `http_client.api_get` في `client_time.py` — لكن قبل تسجيل الدخول، لا يوجد token، فسيفشل. لذلك **A أفضل**.

#### `ui/main_window.py`
السطر 466: `/api/dev/time` — هذا قديم من قبل sim-time. استبدله بـ `/api/time/current` العام.
السطر 490: `/api/status` — health check، **لا يحتاج auth** أصلاً. اتركها مع `requests` مباشرة لكن أضف تعليق توضيحي:
```python
# Public health endpoint - no auth required
r = requests.get(f"{API_BASE}/api/status", timeout=2)
```

### 2.2 [حرج] تأكيد `@require_role` على كل routes الحساسة

**Audit يدوي مطلوب** للملفات السبعة. الصلاحيات المتوقَّعة:

#### `api/routes/dean_routes.py`
- `POST /api/justifications` → admin, dean, dean_assistant
- `DELETE /api/justifications/<id>` → admin, dean, dean_assistant
- `GET /api/justifications` → admin, dean, dean_assistant, secretary
- `POST /api/holidays` → admin, dean, dean_assistant
- `DELETE /api/holidays/<id>` → admin, dean, dean_assistant
- `GET /api/students/search` → admin, dean, dean_assistant, secretary, doctor

#### `api/routes/secretary_routes.py`
- `POST /api/admin/seed-demo` → **admin فقط**
- `POST /api/admin/wipe-data` → **admin فقط**
- `POST/PUT/DELETE` على students/courses → admin, dean, dean_assistant, secretary
- `GET` على نفسها → كل الأدوار (يقرأ الدكتور أيضاً)
- `POST /api/attendance/manual` → admin, dean, dean_assistant, secretary
- Backup endpoints → admin, dean

#### `api/routes/management_routes.py`
- CRUD على Doctors → admin, dean, dean_assistant, secretary
- CRUD على Courses/Schedules/Halls/Enrollments → نفس الأربعة
- `GET /api/scan-logs` → كل الأدوار (الدكتور يصفّيها للخاصة به)
- `GET /api/cards/lookup` → admin, dean, dean_assistant, secretary
- `POST /api/admin/seed-demo` → admin

#### `api/routes/settings_routes.py`
- `POST/GET /api/settings/sim-time` → **admin فقط**
- `POST /api/settings/sim-time/reset` → admin
- `GET /api/time/current` (جديد، 2.1) → **public** (لا decorator)

#### `api/routes/scanner_routes.py`
- `POST /api/scan` → **public** (device_token check بدلاً من session)
- `GET /api/scan/recent` → كل الأدوار
- `GET /api/live/state` → كل الأدوار
- `POST /api/scan/register-card`, `GET /api/scan/pending-card`, `POST /api/scan/clear-pending` → admin, dean, dean_assistant, secretary

#### `api/routes/auth_routes.py`
- `POST /api/auth/login` → public
- `POST /api/auth/logout` → أي مستخدم مسجَّل (decorator خاص أو get_current_user)
- `GET /api/auth/me` → أي مستخدم مسجَّل
- `POST /api/auth/refresh` → أي مستخدم مسجَّل
- `GET /api/accounts` + CRUD → admin, dean

#### `api/routes/doctor_portal_routes.py`
- كل `/api/doctor/me/*` → **doctor فقط** (والـ admin للاختبار)
- `GET /api/students/<id>/notes` → admin, dean, dean_assistant, secretary, doctor (لطلابه)
- `POST /api/doctor-notes/<id>/mark-read` → admin, dean, dean_assistant, secretary

**التحقق العملي**: شغّل script يلتقط كل routes ويتحقق من وجود decorator:
```python
# scripts/audit_routes.py
from api.app import app
for rule in app.url_map.iter_rules():
    func = app.view_functions[rule.endpoint]
    has_role = hasattr(func, "__wrapped__") or "_role_check" in func.__qualname__
    print(f"{rule.rule}  methods={list(rule.methods - {'HEAD','OPTIONS'})}  guarded={has_role}")
```

### 2.3 [حرج] اختبار يدوي شامل للأدوار (E2E)

**ملف جديد**: `tests/E2E_role_tests.md` يوثق كل سيناريو + نتيجته.

**السيناريوهات الـ7** (نفس خطة 08):

1. **admin** → كل القوائم + Settings + Seed
2. **dean** → كل شيء ما عدا Settings/Seed + يحقّ له تبرير غياب
3. **dean_assistant** → مثل dean لكن بدون Backup/Accounts
4. **secretary** → CRUD + Reports + Notes Inbox + **403 على تبرير غياب**
5. **doctor** → موادّه فقط + يضيف ملاحظة + تظهر للسكرتيرة
6. **session expiry** → حذف token من DB → التطبيق يعرض رسالة ويعيد للـ login
7. **language toggle** → ar↔en → RTL/LTR ينعكس صحيحاً في كل صفحة

**أداة المساعدة**: ملف `tests/curl_tests.sh` (bash) أو `tests/test_roles.ps1` (PowerShell) يحتوي على كل أوامر cURL للاختبار التلقائي:

```bash
# tests/curl_tests.sh
BASE=http://127.0.0.1:5000
SECRETARY_TOKEN=$(curl -s -X POST $BASE/api/auth/login \
    -H "Content-Type: application/json" \
    -d '{"username":"secretary","password":"secretary123"}' | jq -r .token)

DEAN_TOKEN=$(curl -s -X POST $BASE/api/auth/login \
    -H "Content-Type: application/json" \
    -d '{"username":"dean","password":"dean123"}' | jq -r .token)

# Secretary cannot justify
echo "Test: Secretary justifies (should be 403):"
curl -s -X POST $BASE/api/justifications \
     -H "X-Session-Token: $SECRETARY_TOKEN" \
     -H "Content-Type: application/json" \
     -d '{"student_id":1,"from_date":"2026-01-01","to_date":"2026-01-05","reason":"x"}' | jq

# Dean can justify
echo "Test: Dean justifies (should be 200):"
curl -s -X POST $BASE/api/justifications \
     -H "X-Session-Token: $DEAN_TOKEN" \
     -H "Content-Type: application/json" \
     -d '{"student_id":1,"from_date":"2026-01-01","to_date":"2026-01-05","reason":"x"}' | jq
```

### 2.4 [مهم] ربط حساب الدكتور بسجل Doctor

**المشكلة المحتمَلة**: `accounts_management.py` ينشئ User بدور `doctor`، لكن من يربط هذا الـ User بـ `Doctor` record في `users.doctors` table عبر `doctor.user_id`؟

**الحل المطلوب**:
- في `ui/accounts_management.py`: عند إنشاء حساب بدور `doctor`، عرض Combobox لاختيار سجل دكتور موجود (من `/api/doctors`)، ثم تحديث `Doctor.user_id` بعد إنشاء الـ User.
- في الـ backend: مسار `POST /api/accounts` يقبل `link_doctor_id` ويُسند `Doctor.user_id = new_user.id` في نفس المعاملة.

**Alternative**: السماح للـ admin بربط دكتور موجود لـ user موجود لاحقاً عبر `PUT /api/doctors/<id>` (يقبل `user_id`) — موجود فعلاً في `management_routes.py`؟ تحقق.

### 2.5 [متوسط] RTL polish

**Audit عبر grep**:
```bash
grep -rn "padx=(" ui/*.py | grep -v "pad_x(" | wc -l
```
كل المواضع المتبقية يجب فحصها يدوياً — لو الـ tuple يقصد left/right فعلياً، استبدله بـ `pad_x(start, end)`.

**Treeview columns**: تطبيق `rtl_columns()` في كل تعريف `columns=(...)` (15+ موضع تقريباً).

### 2.6 [متوسط] مفاتيح ترجمة محتملة ناقصة

التشغيل الفعلي مع تبديل ar↔en قد يكشف مفاتيح مثل:
- `main.page_live_attendance` (مذكور في تقرير التنفيذ)
- ربما `auth.welcome_back`, `auth.logout_btn`, `accounts.role_doctor_link_label`
- المفاتيح المرتبطة بـ Toast/EmptyState/Badge (إن أضيفت)

**أداة مساعدة**: إضافة wrapper حول `t()` يسجل المفاتيح المفقودة:
```python
# ui/i18n.py
_missing_keys = set()
def t(key, default=None):
    if key not in _translations:
        _missing_keys.add(key)
    ...

def get_missing_keys():
    return sorted(_missing_keys)
```
ثم في `diagnostics_panel.py` تبويبة جديدة "Missing i18n keys" تعرض القائمة.

### 2.7 [اختياري] Design System — أساسات فقط

**هدف متواضع** (لا إعادة بناء كاملة):

#### 2.7.1 `ui/components/toast.py`
```python
def show_toast(parent, message, variant="info", duration=3000):
    """Floating non-blocking notification at bottom of window."""
```
استخدامها بدلاً من `messagebox.showinfo` في:
- نجاح حفظ طالب/دكتور/مادة
- نجاح تبرير غياب
- نجاح إضافة ملاحظة دكتور

#### 2.7.2 `ui/components/empty_state.py`
```python
def empty_state(parent, icon, title, description, action=None):
    """Centered empty-state with optional CTA button."""
```
استخدامها في:
- `notes_inbox` عند 0 ملاحظات
- `doctor_dashboard` عند 0 مواد للدكتور
- `attendance_logs` عند 0 نتائج بحث
- `accounts_management` عند 0 حسابات

#### 2.7.3 `ui/components/role_badge.py`
```python
def role_badge(parent, role):
    """Small colored badge: admin=red, dean=purple, dean_asst=light-purple,
       secretary=blue, doctor=green."""
```
استعمالها في:
- شريط الـ header بجانب اسم المستخدم
- صفحة `accounts_management` بجانب كل صف

#### 2.7.4 (اختياري متقدم) `ui/components/skeleton.py`
```python
def skeleton(parent, lines=3):
    """Loading placeholder while data is being fetched."""
```

### 2.8 [نظافة] تحديث المستندات

- تحديث `IMPLEMENTATION_REPORT.md` بنتائج 09.
- إنشاء `README_USAGE.md` يصف الأدوار الـ5 وحسابات الدخول.
- ضمان `setup.bat`/`setup.ps1` يشغّل migration 003.

---

## 3. خطة التنفيذ بالترتيب

> الترتيب صارم. **لا تتجاوز مرحلة قبل اكتمالها بـ green tests.**

### المرحلة 1 — `requests` المتبقية + endpoint عام للوقت (دقائق)
1. إضافة `GET /api/time/current` بدون auth في `settings_routes.py`.
2. تحويل `ui/client_time.py` لاستخدامه.
3. تحويل `ui/main_window.py` السطر 466 لـ `/api/time/current`.
4. توسيع `http_client.api_post_file` و `http_client.api_get(stream=True)`.
5. تحويل `ui/excel_import.py` (السطران 177, 229).
6. **اختبار**: تشغيل التطبيق، فتح كل صفحة، لا 401 غير مرغوب.

### المرحلة 2 — Audit `@require_role` (نصف ساعة)
7. إنشاء `scripts/audit_routes.py` وتشغيله.
8. مراجعة كل route ضد ماتركس الصلاحيات في 2.2.
9. إضافة `@require_role` على أي مسار غير محمي.
10. **اختبار**: تشغيل `tests/curl_tests.sh` كاملاً.

### المرحلة 3 — ربط حسابات الدكاترة
11. تحديث `accounts_management.py` لإضافة "ربط بدكتور".
12. تحديث `POST /api/accounts` يقبل `link_doctor_id`.
13. اختبار: إنشاء حساب دكتور جديد، ربطه بسجل دكتور، تسجيل دخوله، التأكد أنه يرى موادّه.

### المرحلة 4 — اختبار E2E يدوي
14. تنفيذ السيناريوهات الـ7 (2.3).
15. توثيق في `tests/E2E_role_tests_results.md`.
16. إصلاح كل مشكلة تظهر.

### المرحلة 5 — RTL polish
17. تشغيل grep audit، تحويل كل `padx=(...)` لـ `pad_x(...)` حيث ينطبق.
18. تطبيق `rtl_columns()` على كل Treeview.
19. اختبار بصري: تبديل لغة في كل صفحة.

### المرحلة 6 — i18n hardening
20. إضافة `_missing_keys` tracking في `ui/i18n.py`.
21. إضافة تبويبة "Missing i18n" في `diagnostics_panel.py`.
22. تشغيل التطبيق بكل دور وكل صفحة، جمع المفاتيح المفقودة، إضافتها.

### المرحلة 7 — Design System أساسي (اختياري)
23. `ui/components/toast.py` + `empty_state.py` + `role_badge.py`.
24. استبدال `messagebox.showinfo` بـ `show_toast` في 5–8 مواضع واضحة.
25. وضع `empty_state` في 4 مواضع.
26. `role_badge` في الـ header.

### المرحلة 8 — مستندات
27. تحديث `IMPLEMENTATION_REPORT.md`.
28. إنشاء `README_USAGE.md`.
29. التأكد من `setup.*` يشغّل migrations.

---

## 4. ملفات حرجة

| الفئة | الملف | المرحلة |
|---|---|---|
| Backend | `api/routes/settings_routes.py` | 1 (+ `/api/time/current`) |
| | `api/routes/auth_routes.py` | 3 (link_doctor_id) |
| | باقي routes (audit) | 2 |
| | جديد `scripts/audit_routes.py` | 2 |
| Frontend | `ui/http_client.py` | 1 (file upload, stream) |
| | `ui/client_time.py` | 1 |
| | `ui/main_window.py` | 1 |
| | `ui/excel_import.py` | 1 |
| | `ui/accounts_management.py` | 3 |
| | كل ملفات UI لـ RTL | 5 |
| | `ui/i18n.py` | 6 (missing key tracking) |
| | `ui/diagnostics_panel.py` | 6 (missing keys tab) |
| Design System | `ui/components/toast.py` | 7 |
| | `ui/components/empty_state.py` | 7 |
| | `ui/components/role_badge.py` | 7 |
| Tests | `tests/E2E_role_tests.md` | 4 |
| | `tests/E2E_role_tests_results.md` | 4 |
| | `tests/curl_tests.sh` أو `.ps1` | 2 |
| Docs | `IMPLEMENTATION_REPORT.md` | 8 |
| | `README_USAGE.md` | 8 |
| Migration | إذا حتاج migration جديد | — |

---

## 5. اختبارات التحقق النهائي (Acceptance)

### 5.1 تقنية
```bash
python -m compileall -q .                    # 0 errors
python scripts/check_i18n.py                 # in sync
python scripts/audit_routes.py               # كل routes الحساسة محمية
python -c "from api.app import app; print('OK')"
```

### 5.2 وظيفية (curl)
- `secretary` يحاول `/api/justifications POST` → 403
- `dean` يحاول `/api/justifications POST` → 200
- `doctor` يحاول `/api/students/<other-student>/notes` → 403
- `doctor` يطلب `/api/doctor/me/courses` → موادّه فقط
- بدون token: `/api/students` → 401
- بدون token: `/api/time/current` → 200 (public)
- بدون token: `/api/auth/login` → 200 (public)

### 5.3 يدوية
- تسجيل دخول 5 أدوار → القائمة الجانبية كل واحدة مختلفة وصحيحة
- دكتور يضيف ملاحظة → سكرتيرة تراها مع badge "غير مقروء"
- session expiry simulation → رسالة + إعادة توجيه
- تبديل ar↔en → كل التخطيط ينعكس
- محاكاة الوقت من admin → تنعكس في live attendance + recent scans

---

## 6. نقاط حرجة

- **مهم جداً**: لا تطبق `@require_role` على route قبل التأكد أن كل صفحات UI المستدعية له تستخدم `http_client`. أي قفز يعطّل صفحة.
- **`/api/time/current`** public — لا يكشف بيانات حساسة، فقط الوقت. لكن لا تكشف `mode` لو حسبتها حساسة (مثلاً، الـ admin يريد إخفاء حقيقة المحاكاة).
- **ربط الدكتور**: عند ربط User بـ Doctor، تحقق أن لا يوجد دكتور آخر مربوط بنفس الـ user (constraint `unique` على `doctor.user_id` غير موجود حالياً — أضفه إن لزم).
- **Toast on Tkinter**: استخدام `Toplevel` بـ `overrideredirect=True` و `wm_attributes("-topmost", True)` + تموضع تلقائي. اختبر على Windows لأن الـ `-alpha` قد لا يدعم على Linux.
- **RTL audit script**: قبل تحويل آلي بـ regex، تأكد أن `padx=(0, 12)` يخص اتجاه أفقي فعلاً — أحياناً tuple يستخدم لأمور أخرى.
- **Missing keys tracking**: لا تنسى مسح الـ set بين الجلسات لتجنب تجمع مفاتيح قديمة.

---

## 7. الترتيب الموصى به

1. **المرحلة 1 + 2** سوياً (1 ساعة) — إنهاء البنية التحتية، إصلاح الأمان.
2. **المرحلة 3** (30 دقيقة) — ربط الدكاترة، شرط لاختبار دور الدكتور.
3. **المرحلة 4** (1 ساعة) — اختبار E2E. **هنا قد تظهر مشاكل غير متوقعة** — اترك وقتاً للإصلاحات.
4. **المرحلة 5 + 6** (30 دقيقة) — تحسينات صغيرة.
5. **المرحلة 7** اختيارية — إذا الوقت سمح، 1–2 ساعة لأبسط 3 مكوّنات.
6. **المرحلة 8** — وثائق نهائية.

**إجمالي زمن الإصدار**: 3–4 ساعات بدون Design System، 5–6 معه.

بعد هذه الخطة، المشروع يصبح **جاهزاً للنشر والاستخدام الفعلي**.

تم.
