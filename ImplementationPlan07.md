# ImplementationPlan07 — الإصلاحات النهائية + إعادة هيكلة UI + الأدوار

## 1. السياق (Context)

بعد التطبيق الفعلي لخطط 04–06، يحتاج النظام **3 موجات إصلاح كبيرة**:

### الموجة أ — مشاكل تقنية متبقية
- تحقق RTL غير كامل في كل الواجهات الجديدة (`attendance_logs.py`, `visual_schedule_editor.py`, `diagnostics_panel.py`, `client_time.py`-المرتبطة، tabs الـ `course_management`).
- بعض `tk.Frame.pack(side=...)` تستخدم `tk.LEFT/RIGHT` ثابتاً بدل `side_start()/side_end()`.
- `treeview` لا يلتفت لاتجاه الـ headers في اللغة العربية.
- الأخطاء التي ظهرت في الجولة السابقة (TclError بعد إغلاق صفحة، 500 من السكانر — الحلول في خطة 06).

### الموجة ب — UI عصري (Modern Redesign)
الواجهات الحالية بنيت على `tk.Frame/Label/Button` مباشرة بدون نظام تصميم موحد. المطلوب:
- نظام مكوّنات (Components) موحّد: Card, Button, Input, Badge, Table, Dialog.
- ألوان أحدث (CSS-like palette) مع وضعَي light/dark متينين.
- Spacing system (4/8/12/16/24/32) بدل الأرقام العشوائية.
- Typography hierarchy واضح (heading/title/body/caption).
- Hover/focus/active states.
- Empty states + loading skeletons.

### الموجة ج — نظام الأدوار والصلاحيات
الـ DB حالياً يدعم `role = "admin"|"doctor"|"dean"|"secretary"` لكن:
- **لا يوجد دور `dean_assistant`** (نائبة العميدة).
- **لا توجد حسابات منفصلة** للعميدة/نائبة/سكرتيرة بسجلات فعلية (فقط `admin/secretary` افتراضياً).
- **الصلاحيات لا تُفرض على السيرفر**: `request.args.get("_role", "")` غير موثوق — العميل يحدّد الـ role بنفسه. لا توجد جلسات/توكنات.
- **حساب الدكتور بدون لوحة مخصصة**: عند تسجيل دخوله لا يرى مواده ولا طلابه ولا يستطيع إضافة ملاحظات.

---

## 2. تصميم الأدوار والصلاحيات

### 2.1 الأدوار النهائية

| Role | الوصف | الصلاحيات |
|---|---|---|
| `admin` | المدير العام | كل شيء — بما فيه: إنشاء/حذف الحسابات، seed data، إعدادات السيرفر |
| `dean` | العميدة | كل شيء **ما عدا** إعدادات السيرفر العميقة و wipe data. **يحقّ لها** تبرير الغياب |
| `dean_assistant` | نائبة العميدة | كل ما يحقّ للعميدة (يشمل تبرير الغياب). **لا يحقّ** له إنشاء/حذف حسابات |
| `secretary` | السكرتيرة | إدارة طلاب/دكاترة/مواد/جداول/قاعات، تقارير، رفع Excel، **لا تستطيع** تبرير الغياب. تقرأ ملاحظات الدكاترة |
| `doctor` | الدكتور | يرى **فقط** مواده، طلابه، سجلات حضور موادّه، يضيف ملاحظات على طلابه. **لا يرى** صفحات الإدارة |

### 2.2 ماتركس الصلاحيات

| الصفحة/الإجراء | admin | dean | dean_assistant | secretary | doctor |
|---|---|---|---|---|---|
| Dashboard | ✓ | ✓ | ✓ | ✓ | ✓ (مخصص له) |
| Students CRUD | ✓ | ✓ | ✓ | ✓ | ✗ |
| Doctors CRUD | ✓ | ✓ | ✓ | ✓ | ✗ |
| Courses CRUD | ✓ | ✓ | ✓ | ✓ | (read-only للخاصة به) |
| Schedule (visual) | ✓ | ✓ | ✓ | ✓ | ✗ |
| Enrollments | ✓ | ✓ | ✓ | ✓ | ✗ |
| Halls | ✓ | ✓ | ✓ | ✓ | ✗ |
| Live Attendance | ✓ | ✓ | ✓ | ✓ | ✓ (موادّه فقط) |
| Attendance Reports | ✓ | ✓ | ✓ | ✓ | ✓ (موادّه فقط) |
| Attendance Logs | ✓ | ✓ | ✓ | ✓ | ✓ (موادّه فقط) |
| Alerts (view) | ✓ | ✓ | ✓ | ✓ | ✓ (طلابه فقط) |
| **Justify Absence** | ✓ | ✓ | ✓ | ✗ | ✗ |
| Holidays | ✓ | ✓ | ✓ | ✗ | ✗ |
| Backup | ✓ | ✓ | ✗ | ✗ | ✗ |
| Settings (system) | ✓ | ✗ | ✗ | ✗ | ✗ |
| Sim-time | ✓ | ✗ | ✗ | ✗ | ✗ |
| Seed/Wipe data | ✓ | ✗ | ✗ | ✗ | ✗ |
| Manage Accounts | ✓ | ✓ | ✗ | ✗ | ✗ |
| **Doctor Notes (write)** | ✗ | ✗ | ✗ | ✗ | ✓ (لطلابه) |
| **Doctor Notes (read)** | ✓ | ✓ | ✓ | ✓ | ✓ (الخاصة به) |
| My Courses (Doctor) | ✗ | ✗ | ✗ | ✗ | ✓ |
| My Students (Doctor) | ✗ | ✗ | ✗ | ✗ | ✓ |

### 2.3 آلية فرض الصلاحيات (Server-side)

**المشكلة الحالية**: `_role` يُمرّر في body/args — غير آمن.

**الحل**: إضافة authentication header موقّع.

#### الخيار A (الأقل عملاً، الأنسب لتطبيق محلي): X-User-Id + X-Session-Token
- عند `POST /api/auth/login`، السيرفر يعيد `session_token` ويخزّنه في جدول جديد `UserSession`.
- كل request يرسل `X-Session-Token` في الـ headers.
- `decorator @require_role(*allowed_roles)` يفحص الـ token ويرجع 401/403 إذا غير مصرّح.

#### الخيار B (مبسط جداً): الحفاظ على `_role` لكن إضافة decorator مركزي
أبقي البنية الحالية لكن أضمن أن كل route يفحص الـ role بـ decorator. هذا لا يحمي من client مزوّر لكن يبسط المنطق.

**القرار**: **الخيار A** — أبسط للتنفيذ من إعادة بناء كل شيء، يكفي لمنع مستخدم مسجَّل من تنفيذ إجراءات لا يحقّ له بها.

### 2.4 نموذج DB

**`User`** (موجود): يحتاج فقط قبول قيمة `dean_assistant` في عمود `role`. لا migration ضروري (`String(20)`).

**جديد `UserSession`**:
```python
class UserSession(Base):
    __tablename__ = "user_sessions"
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    token = Column(String(128), unique=True, nullable=False, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime, nullable=False)
    last_seen = Column(DateTime, default=datetime.utcnow)
    user = relationship("User")
```

**جديد `DoctorNote`** (ملاحظات الدكتور على الطالب):
```python
class DoctorNote(Base):
    __tablename__ = "doctor_notes"
    id = Column(Integer, primary_key=True, autoincrement=True)
    doctor_id = Column(Integer, ForeignKey("doctors.id"), nullable=False, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False, index=True)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=True, index=True)
    note = Column(Text, nullable=False)
    severity = Column(String(20), default="info")  # info | warning | critical
    is_read_by_secretary = Column(Boolean, default=False, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    doctor = relationship("Doctor")
    student = relationship("Student")
    course = relationship("Course")
```

**Migration**: `database/migrations/003_add_roles_and_notes.py`:
1. ينشئ `user_sessions` و `doctor_notes`.
2. ينشئ حسابات افتراضية إن لم تكن موجودة:
   - `dean` / `dean123` (role=dean)
   - `dean_assistant` / `assistant123` (role=dean_assistant)
3. (سكرتيرة موجودة بالفعل)

### 2.5 Backend — مسارات + decorator

**ملف جديد `api/auth.py`**:
```python
from functools import wraps
from flask import request, jsonify, g
from database import get_session
from database.models import UserSession
from datetime import datetime, timedelta
import secrets

SESSION_DURATION = timedelta(hours=12)

def generate_token():
    return secrets.token_urlsafe(48)

def get_current_user():
    """Resolve current user from X-Session-Token header; cached on g."""
    if hasattr(g, "current_user"):
        return g.current_user
    token = request.headers.get("X-Session-Token", "")
    if not token:
        g.current_user = None
        return None
    s = get_session()
    try:
        sess = s.query(UserSession).filter_by(token=token).first()
        if not sess or sess.expires_at < datetime.utcnow():
            g.current_user = None
            return None
        sess.last_seen = datetime.utcnow()
        s.commit()
        user = sess.user
        g.current_user = {
            "id": user.id, "username": user.username, "role": user.role,
            "doctor_id": user.doctor.id if user.doctor else None,
        }
        return g.current_user
    finally:
        s.close()

def require_role(*allowed):
    def deco(fn):
        @wraps(fn)
        def inner(*args, **kw):
            user = get_current_user()
            if not user:
                return jsonify({"success": False, "error": "unauthorized"}), 401
            if user["role"] not in allowed and "admin" not in allowed_implies(user["role"]):
                return jsonify({"success": False, "error": "forbidden",
                                "your_role": user["role"]}), 403
            return fn(*args, **kw)
        return inner
    return deco

# Roles that inherit "admin can do everything":
ADMIN_BYPASS = {"admin"}
def allowed_implies(role):
    return ADMIN_BYPASS if role == "admin" else set()
```

**استخدامه** في `api/routes/dean_routes.py`:
```python
@dean_bp.route("/api/justifications", methods=["POST"])
@require_role("admin", "dean", "dean_assistant")
def add_justification():
    ...
```

**ملف جديد `api/routes/auth_routes.py`**:
```python
POST /api/auth/login      # body: {username, password} → {token, user}
POST /api/auth/logout     # headers: X-Session-Token
GET  /api/auth/me         # current user info
POST /api/auth/refresh    # extend session
```

**ملفات جديدة `api/routes/doctor_portal_routes.py`** (مسارات الدكتور):
```python
GET  /api/doctor/me/courses              # موادّه فقط
GET  /api/doctor/me/students             # طلابه (union enrollments من موادّه)
GET  /api/doctor/me/attendance           # سجلات حضور موادّه
GET  /api/doctor/me/notes                # ملاحظاته
POST /api/doctor/me/notes                # إضافة ملاحظة (body: student_id, course_id, note, severity)
DELETE /api/doctor/me/notes/<id>         # حذف ملاحظته
GET  /api/students/<id>/notes            # كل ملاحظات الدكاترة (للسكرتيرة)
POST /api/doctor-notes/<id>/mark-read    # السكرتيرة تعلّم ملاحظة كمقروءة
```

### 2.6 UI Frontend — جلسة + توجيه حسب الدور

**`security/security_manager.py`**: إضافة store للـ token (في memory أو `data/session.json`).

**`ui/login_window.py`**: بعد نجاح الدخول، استدعاء `POST /api/auth/login` بدل القراءة المباشرة من DB. حفظ الـ token في `config._session_token` ومتاح لكل HTTP calls.

**ملف جديد `ui/http_client.py`** (helper):
```python
def api_get(path, **params):
    headers = {"X-Session-Token": _get_token()}
    return requests.get(f"{API_BASE}{path}", params=params, headers=headers, timeout=8)
def api_post(path, json_body=None):
    headers = {"X-Session-Token": _get_token()}
    return requests.post(f"{API_BASE}{path}", json=json_body, headers=headers, timeout=8)
# ... api_put, api_delete
```
ثم **استبدال** كل `requests.get(...)` و `requests.post(...)` في 15+ ملف UI بـ `api_get`/`api_post`. (refactor كبير لكن مباشر).

**`ui/main_window.py`**: عند بناء القائمة الجانبية:
```python
def _build_sidebar(self):
    nav = self._nav_for_role(self.user.role)
    ...
def _nav_for_role(self, role):
    if role == "doctor":
        return self._doctor_nav()
    elif role in ("dean", "dean_assistant"):
        return self._dean_nav()
    elif role == "secretary":
        return self._secretary_nav()
    else:  # admin
        return self._admin_nav()
```

كل دالة تُرجع نفس الـ structure الحالي لكن مع العناصر المسموح بها فقط.

### 2.7 لوحة الدكتور (Doctor Portal)

**ملف جديد `ui/doctor_dashboard.py`**:
- بطاقة "موادي" (clickable) → قائمة + جدول كل مادة (طلاب، جدول، سجل حضور).
- بطاقة "طلابي" — البحث بالاسم/الرقم الأكاديمي.
- بطاقة "ملاحظاتي" — جدول الملاحظات.
- زر "إضافة ملاحظة" يفتح dialog (اختيار طالب من قائمة طلابه + مستوى + النص).

**ملف جديد `ui/doctor_notes_panel.py`**:
- جدول الملاحظات مع تصفية (طالب/مادة/مستوى).
- زر إضافة + حذف.

### 2.8 لوحة السكرتيرة — قراءة ملاحظات الدكاترة

في `ui/alerts_panel.py` (أو ملف جديد `ui/notes_inbox.py`):
- تبويبة جديدة "ملاحظات الدكاترة" تعرض كل الملاحظات غير المقروءة.
- نقر على ملاحظة → تفاصيل (الدكتور، الطالب، المادة، التاريخ، النص، الخطورة) + زر "تعليم كمقروءة".
- شارة في القائمة الجانبية: `📋 الملاحظات (N)` حيث N = عدد غير المقروء.

### 2.9 لوحة العميدة/نائبتها

نفس لوحة admin لكن بدون:
- إعدادات النظام (sim-time, RFID mode, network).
- Seed/Wipe data.
- Backup (للنائبة فقط).

تحتفظ بـ:
- كل CRUD.
- **تبرير الغياب** (حصرياً على هؤلاء).
- Holidays.
- التشخيص.

---

## 3. الموجة أ — إصلاحات RTL ومشاكل تقنية

### 3.1 RTL audit شامل

**الملفات لمراجعة**:
- `ui/attendance_logs.py`: 4+ `side_start/side_end` صحيحة لكن `padx=(0, 12)` يستخدم tuple (left, right) — في RTL يجب عكسها.
- `ui/visual_schedule_editor.py`: شبكة days × times — أعمدة الأيام مرتبة Sat→Fri لكن في RTL يفترض أن تظهر السبت في **اليمين**. تحقق من `grid(column=col)` — قد تحتاج `column = (6-col)` في الـ RTL mode.
- `ui/diagnostics_panel.py`: scrolled text + buttons — تحقق من تعديل الـ Text orientation.
- `ui/client_time.py`: لا UI، تجاهل.
- `ui/course_enrollment.py`: التحقق من ترتيب panels الجانبية (المتاحة/المسجلة).

**الحل الموحّد**: helper جديد في `ui/rtl_helper.py`:
```python
def pad_x(start, end):
    """Returns (left, right) tuple, swapping if RTL is active."""
    return (end, start) if is_rtl() else (start, end)
```
ثم استبدال `padx=(0, 12)` بـ `padx=pad_x(0, 12)` في كل المواضع التي يهم فيها الاتجاه.

### 3.2 Treeview headings في RTL

`ttk.Treeview` لا يدعم RTL مباشرة. الحل:
- استخدام `anchor="e"` لكل عمود بدل `anchor="center"` عند RTL لمحاذاة المحتوى.
- عكس ترتيب الأعمدة في تعريف `columns=(...)` عند `is_rtl()` (lookup في helper).

```python
# ui/theme.py
def rtl_columns(*cols):
    return tuple(reversed(cols)) if is_rtl() else cols
```

### 3.3 المشاكل المتبقية من الجولات السابقة

- **`safe_after` يستخدم في settings و attendance_logs فقط** — يجب تطبيقه في `live_attendance.py:_refresh_loop` و `main_window.py:_tick` و `recent_scans.py` إن وُجد.
- **`process_student_scan` بدون try/except + log.exception** — لفّه كما في `scan_card`.
- **حذف `unhandled_exception` المكرر** في `api/app.py` (السطور 71-80).
- **تفعيل `/api/diagnostics/log`** + `ui/diagnostics_panel.py` (موجود لكن غير مربوط بالـ nav). إضافة `(t("main.nav_diagnostics"), self.load_diagnostics)` في قسم النظام.

---

## 4. الموجة ب — إعادة تصميم UI عصري

### 4.1 نظام التصميم الجديد (Design System)

**ملف جديد `ui/design_system.py`**:
```python
# Color palette - inspired by modern dashboards (Linear / Vercel / shadcn)
PALETTE_DARK = {
    "bg_canvas":     "#0a0a0f",   # very dark
    "bg_surface":    "#13131a",   # cards
    "bg_elevated":   "#1c1c25",   # hover/elevated
    "bg_input":      "#1a1a22",
    "border":        "#2a2a35",
    "border_strong": "#3a3a4a",

    "text_primary":   "#f5f5f7",
    "text_secondary": "#a8a8b3",
    "text_muted":     "#6b6b78",

    "accent":          "#a78bfa",    # purple
    "accent_strong":   "#8b5cf6",
    "accent_subtle":   "#a78bfa20",  # 12% opacity (composited)

    "success":         "#10b981",
    "warning":         "#f59e0b",
    "error":           "#ef4444",
    "info":            "#3b82f6",

    "role_admin":      "#ef4444",
    "role_dean":       "#8b5cf6",
    "role_dean_asst":  "#a78bfa",
    "role_secretary":  "#3b82f6",
    "role_doctor":     "#10b981",
}

PALETTE_LIGHT = {  # mirror set, lighter values
    ...
}

# Type scale
FONT_FAMILY = "Segoe UI"  # Tajawal for Arabic if installed
TYPE = {
    "display":   (FONT_FAMILY, 28, "bold"),
    "heading":   (FONT_FAMILY, 20, "bold"),
    "title":     (FONT_FAMILY, 16, "bold"),
    "subtitle":  (FONT_FAMILY, 14, "bold"),
    "body":      (FONT_FAMILY, 12, "normal"),
    "body_bold": (FONT_FAMILY, 12, "bold"),
    "caption":   (FONT_FAMILY, 10, "normal"),
    "mono":      ("Cascadia Mono", 11, "normal"),
}

# Spacing (4-pt grid)
SPACE = {"xs": 4, "sm": 8, "md": 12, "lg": 16, "xl": 24, "xxl": 32, "xxxl": 48}

# Radius
RADIUS = {"sm": 4, "md": 8, "lg": 12, "xl": 16, "full": 9999}
```

### 4.2 مكتبة المكونات

**ملف جديد `ui/components/__init__.py`** يصدّر:

- `Card(parent, title=None, subtitle=None, padding="lg")` — بطاقة بظل خفيف، corner radius.
- `Button(parent, label, variant="primary"|"secondary"|"ghost"|"danger", icon=None, size="md"|"sm"|"lg")` — مع hover/focus states.
- `IconButton(parent, icon, tooltip=None, ...)` — زر مربع مع أيقونة فقط.
- `Input(parent, label=None, placeholder=None, type="text"|"password", icon=None, error=None)` — حقل مدخل بحدود واضحة، عنوان فوقه، رسالة خطأ تحته.
- `Combobox(parent, label, options, value=None)` — قائمة منسدلة بنفس النمط.
- `Badge(parent, text, variant="info"|"success"|"warning"|"error"|"neutral")` — شارة صغيرة.
- `Avatar(parent, name_or_initials, color=None, size=32)` — دائرة بأحرف أو لون.
- `Tabs(parent, tabs=[(label, builder_fn), ...])` — تبويبات عصرية بـ underline.
- `Table(parent, columns, rows, on_row_click=None, empty_state=None)` — جدول مع zebra striping، hover.
- `EmptyState(parent, icon, title, description, action=None)` — حالة "لا يوجد" واضحة.
- `Dialog(parent, title, body_fn, actions)` — نافذة modal مع header/body/footer.
- `Toast(parent, message, variant="success"|"error", duration=3000)` — رسالة طافية مؤقتة.
- `Sidebar(parent, items, active=None, on_select=None)` — قائمة جانبية بأقسام.
- `PageHeader(parent, title, subtitle=None, actions=None)` — رأس صفحة موحد.
- `Skeleton(parent, lines=3)` — placeholder loading.

كل مكوّن يستجيب لـ `theme/rtl/lang` تلقائياً.

### 4.3 إعادة بناء الصفحات تدريجياً

**الترتيب** (من الأقل عرضة للكسر إلى الأكثر):
1. `login_window.py` — أصغر صفحة، أعد بناءها بـ `Card + Input + Button`.
2. `dashboard` — `PageHeader` + 4 بطاقات إحصائيات + Activity Feed.
3. `student_management.py` — `PageHeader` + `Table` + Dialogs بـ `Input` الجديد.
4. `doctor_management.py` — مثل الطلاب.
5. `course_management.py` — `Tabs` الجديد + Cards.
6. `settings_window.py` — `Card`s + `Toggle` لكل خيار.
7. `alerts_panel.py` — `Badge`s ملوّنة + `Table`.
8. `attendance_logs.py` — Filter Bar محدّث + `Table` مع color rows.
9. `visual_schedule_editor.py` — Grid مع لون مادة، badge للقاعة.
10. `live_attendance.py` — Cards حية لكل جلسة.
11. `doctor_dashboard.py` (جديد) — Cards + بحث + Tabs.

### 4.4 خصائص العصرية المضافة

- **Dark mode افتراضي + Light mode متين** (المتقدم بالأبيض). زر تبديل في الـ header.
- **Animations خفيفة**: عند تحميل صفحة، fade-in 200ms عبر `widget.after()` + Alpha (tkinter لا يدعم alpha مباشرة في كل widgets، لكن يمكن عبر `wm_attributes("-alpha", ...)` للنوافذ).
- **Keyboard shortcuts**: `Ctrl+K` = بحث سريع، `Ctrl+1..9` = تبديل أقسام، `Esc` = إغلاق dialogs.
- **Empty states** بصورة/أيقونة + نص "لا توجد بيانات بعد" + زر إجراء.
- **Loading skeletons** بدل "loading…" نصية.
- **Toast notifications** بدل `messagebox.showinfo` للإجراءات الناجحة.
- **Color-coded role badges** في الـ header.
- **Compact mode** اختياري للأجهزة الصغيرة.

---

## 5. ملفات حرجة (Summary)

| الفئة | الملف | حالة |
|---|---|---|
| **DB** | `database/models.py` | إضافة `UserSession`, `DoctorNote` |
| | `database/migrations/003_add_roles_and_notes.py` | جديد |
| **Auth** | `api/auth.py` | جديد |
| | `api/routes/auth_routes.py` | جديد |
| | `api/app.py` | تسجيل `auth_bp` |
| **Backend permissions** | `api/routes/dean_routes.py` | `@require_role` على justifications |
| | `api/routes/secretary_routes.py` | فصل CRUD يحقّ لها، حماية wipe/seed |
| | `api/routes/management_routes.py` | فحص role |
| | `api/routes/settings_routes.py` | sim-time للـ admin فقط |
| **Doctor portal** | `api/routes/doctor_portal_routes.py` | جديد |
| **UI Auth** | `ui/login_window.py` | استخدام `/api/auth/login` |
| | `ui/http_client.py` | جديد + استبدال في 15+ ملف |
| | `ui/main_window.py` | nav حسب role |
| **Doctor UI** | `ui/doctor_dashboard.py` | جديد |
| | `ui/doctor_notes_panel.py` | جديد |
| **Notes inbox** | `ui/notes_inbox.py` | جديد (سكرتيرة + admin) |
| **Design system** | `ui/design_system.py` | جديد |
| | `ui/components/__init__.py` + 10+ ملفات مكوّنات | جديد |
| **Redesigned pages** | 11 صفحة | إعادة بناء |
| **RTL** | `ui/rtl_helper.py` | إضافة `pad_x()`, `rtl_columns()` |
| | كل ملفات UI | استبدال الـ paddings الثابتة |
| **Fixes** | `api/app.py` | حذف الـ handler المكرر |
| | `api/routes/scanner_routes.py` | try/except على `process_student_scan` |
| | `ui/live_attendance.py`, `ui/main_window.py`, `ui/recent_scans.py` | `safe_after` |
| | `ui/main_window.py` | إضافة nav لـ diagnostics |
| **i18n** | `ui/locales/{ar,en}.json` | مفاتيح جديدة (role labels, doctor portal, notes, components) |

---

## 6. مفاتيح ترجمة جديدة (مختصرة)

```json
"role.admin": "مدير",
"role.dean": "العميدة",
"role.dean_assistant": "نائبة العميدة",
"role.secretary": "السكرتيرة",
"role.doctor": "دكتور",

"auth.invalid_credentials": "اسم المستخدم أو كلمة المرور غير صحيحة",
"auth.session_expired": "انتهت الجلسة، الرجاء تسجيل الدخول من جديد",
"auth.forbidden": "ليس لديك صلاحية لهذا الإجراء",

"doctor_portal.my_courses": "موادي",
"doctor_portal.my_students": "طلابي",
"doctor_portal.my_attendance": "سجل حضور موادي",
"doctor_portal.my_notes": "ملاحظاتي",
"doctor_portal.add_note": "إضافة ملاحظة",
"doctor_portal.search_student": "ابحث عن طالب",

"notes.severity_info": "معلومة",
"notes.severity_warning": "تنبيه",
"notes.severity_critical": "حرج",
"notes.added": "تمت إضافة الملاحظة",
"notes.deleted": "تم الحذف",
"notes.mark_read": "تم القراءة",
"notes.inbox_title": "ملاحظات الدكاترة",
"notes.unread_n": "{n} غير مقروءة",
"notes.empty_state": "لا توجد ملاحظات بعد",

"accounts.title": "إدارة الحسابات",
"accounts.create_btn": "+ حساب جديد",
"accounts.role_label": "الدور",
"accounts.username_label": "اسم المستخدم",
"accounts.password_label": "كلمة المرور",
"accounts.created": "تم إنشاء الحساب",
"accounts.deleted": "تم حذف الحساب",

"main.nav_doctor_dashboard": "لوحتي",
"main.nav_my_courses": "موادي",
"main.nav_my_students": "طلابي",
"main.nav_my_notes": "ملاحظاتي",
"main.nav_notes_inbox": "صندوق الملاحظات",
"main.nav_accounts": "الحسابات",
"main.nav_diagnostics": "التشخيص"
```

---

## 7. خطة التنفيذ بالترتيب

> 5 مراحل، كل واحدة قابلة للاختبار قبل الانتقال للتالية.

### المرحلة 1 — إصلاحات الموجة أ (سريعة، تثبيت ما بُني)
1. حذف `unhandled_exception` المكرر في `api/app.py`.
2. لفّ `process_student_scan` بـ try/except + log.exception.
3. تطبيق `safe_after` في `live_attendance.py`, `main_window.py:_tick`, `recent_scans.py`.
4. إضافة `pad_x()` و `rtl_columns()` في `rtl_helper.py`.
5. مراجعة RTL لكل الصفحات الجديدة الثلاث (`attendance_logs`, `visual_schedule_editor`, `diagnostics_panel`).
6. ربط `diagnostics_panel` بـ القائمة الجانبية (`load_diagnostics`).

### المرحلة 2 — الأدوار والصلاحيات (Backend)
7. `database/models.py`: `UserSession` + `DoctorNote`.
8. `database/migrations/003_add_roles_and_notes.py`.
9. `api/auth.py` + `api/routes/auth_routes.py`.
10. ربط `auth_bp` في `api/app.py`.
11. تطبيق `@require_role` على كل route حساس.
12. `api/routes/doctor_portal_routes.py` (8 endpoints).
13. اختبار يدوي عبر `curl`/Postman.

### المرحلة 3 — تكامل الـ Frontend مع الـ Auth
14. `ui/http_client.py` + استبدال في كل ملف يستخدم `requests` مباشرة.
15. `ui/login_window.py` يستدعي `/api/auth/login`.
16. `security/security_manager.py` يحفظ/يقرأ `session_token`.
17. `ui/main_window.py` يبني nav حسب الدور.
18. اختبار: تسجيل دخول بكل دور ومراجعة الـ nav.

### المرحلة 4 — لوحات الأدوار الجديدة
19. `ui/doctor_dashboard.py` + `ui/doctor_notes_panel.py`.
20. `ui/notes_inbox.py` (للسكرتيرة/admin).
21. صفحة `ui/accounts_management.py` (للـ admin/dean) لإنشاء حسابات.
22. اختبار end-to-end: دكتور يضيف ملاحظة → سكرتيرة تراها.

### المرحلة 5 — Design System + إعادة بناء UI
23. `ui/design_system.py` (palette, typography, spacing).
24. `ui/components/*.py` (12 مكوّن).
25. إعادة بناء `login_window.py` بالـ system الجديد.
26. إعادة بناء dashboard + student/doctor management.
27. إعادة بناء باقي الصفحات تدريجياً.
28. اختبار dark/light theme + ar/en + كل دور.

---

## 8. اختبارات نهائية

- `python scripts/check_i18n.py` → 0 missing keys.
- تسجيل دخول لكل دور → القائمة الجانبية تطابق الـ matrix في 2.2.
- محاولة الوصول لمسار محظور → 403.
- دكتور يضيف ملاحظة → تظهر في صندوق السكرتيرة.
- نائبة عميدة تبرّر غياباً → ينجح.
- سكرتيرة تحاول تبرير غياب → 403.
- العميدة تنشئ حساب دكتور جديد → ينجح.
- تبديل اللغة من عربي لإنجليزي → كل التخطيط (LTR/RTL) ينعكس صحيحاً.
- تبديل theme من dark إلى light → كل الصفحات تستجيب.
- خطأ من السكانر → يظهر في `data/errors.log` + في صفحة التشخيص.

---

## 9. نقاط حرجة

- **استبدال 15+ ملف لاستخدام `http_client`** عمل ميكانيكي لكنه واسع — قسّمه في commits صغيرة.
- **Design system لا يجب أن يكسر الصفحات القائمة** — بدّل صفحة واحدة في كل مرة، احتفظ بالقديم حتى التبديل.
- **token expiration**: تأكد أن السيرفر يرفض tokens منتهية، وأن الـ UI يعيد توجيه للـ login.
- **`tkinter` لا يدعم rounded corners أصلياً**: استخدام Canvas مع `create_round_rectangle` لـ Cards (مفيد لكن أبطأ). البديل: حدود ملوّنة فقط.
- **خط Tajawal للعربية**: إن لم يكن مثبت، نسخ TTF في `ui/fonts/` ومحاولة تحميله عبر `tkinter.font`.
- **اختبار دكتور بدون مواد**: لوحته يجب أن تعرض empty state، لا تخطئ.
- **migration 003** يجب أن يكون idempotent — يضيف حسابات إن لم تكن موجودة فقط.

---

## 10. الترتيب الموصى به للبدء

ابدأ بـ **المرحلة 1** كاملة (تثبيت + RTL fixes) — أصغر مخاطرة، تكشف مشاكل مخفية.
ثم **المرحلة 2** (Backend auth) — تكسر الـ UI مؤقتاً لكن سريع التتبع.
ثم **3 و 4** سوياً (UI + لوحات الأدوار).
**Design system (المرحلة 5)** يمكن تأجيله لو رغبت بإصدار MVP أولاً للأدوار، ثم تجميله لاحقاً.

تم.
