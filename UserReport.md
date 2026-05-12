# تقرير تشخيص مشكلة عدم وصول طلبات الـ Arduino للخادم

**التاريخ:** 2026-05-07
**المشروع:** نظام الحضور الجامعي الذكي — AUST
**المشكلة:** جهاز ESP8266 (سكانر القاعة) يرسل طلبات HTTP POST إلى الخادم لكنها لا تصل

---

## ملخص سريع

تم اكتشاف **مشكلتين حرجتين** تمنعان وصول الطلبات، و **مشكلتين محتملتين** قد تسببان فشل حتى بعد حل المشكلتين الأساسيتين.

| # | الخطورة | الملف | المشكلة |
|---|---------|-------|---------|
| 1 | 🔴 حرج | `config.py` سطر 16 | الخادم يستمع على `127.0.0.1` فقط — لا يقبل اتصالات خارجية |
| 2 | 🔴 حرج | `scanner_hall.ino` سطر 43 + DB | توكن الجهاز `"01"` لا يطابق التوكن المخزّن بقاعدة البيانات |
| 3 | 🟡 متوسط | Windows Firewall | المنفذ 5000 قد يكون محظوراً بجدار الحماية |
| 4 | 🟢 معلومي | `scanner_hall.ino` سطر 40 | عنوان IP ثابت — يتغير مع DHCP |

---

## 🔴 المشكلة الأولى: الخادم يستمع على Localhost فقط

### الملف المتأثر
```
config.py → السطر 16
```

### الكود الحالي
```python
SERVER_HOST = "127.0.0.1"   # ← المشكلة هنا
```

### الشرح
عندما يكون `SERVER_HOST = "127.0.0.1"`، خادم Flask يستمع **على واجهة Loopback فقط**. هذا يعني:
- ✅ الطلبات من نفس الكمبيوتر (مثل المتصفح) تعمل
- ❌ أي طلب من جهاز آخر على الشبكة **يُرفض تماماً**

الـ ESP8266 يرسل الطلب إلى `http://10.204.231.121:5000/api/scan` لكن الخادم لا يستمع على هذا الـ IP — هو يستمع على `127.0.0.1` فقط.

### الحل
```python
SERVER_HOST = "0.0.0.0"     # يستمع على كل واجهات الشبكة
```

### مكان التطبيق في الكود
```python
# config.py
SERVER_HOST = "0.0.0.0"   # بدل "127.0.0.1"
SERVER_PORT = 5000
```

عند تغييرها، `main.py` يمررها لـ Flask:
```python
# main.py سطر 33-38
app.run(
    host=config.SERVER_HOST,    # "0.0.0.0"
    port=config.SERVER_PORT,    # 5000
    debug=False,
    use_reloader=False,
)
```

---

## 🔴 المشكلة الثانية: توكن الجهاز غير متطابق

### الملفات المتأثرة
```
arduino/scanner_hall/scanner_hall.ino → السطر 43
security/security_manager.py → دالة generate_device_token()
```

### الكود في Arduino
```cpp
#define DEVICE_TOKEN   "01"   // ← توكن قصير جداً
```

### كيف يعمل التوكن في النظام
```python
# security_manager.py — توليد التوكن
def generate_device_token(length: int = 32) -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))
    # يُنتج نص عشوائي مثل: "a7Xk9Bm3Qp2RnWjL5tY8vC4FgH1DsE0U"
```

```python
# security_manager.py — التحقق من التوكن
def verify_device_token(device_id: str, token: str, stored_token: str) -> bool:
    return hmac.compare_digest(token, stored_token)   # مقارنة نصية دقيقة
```

### المشكلة
النظام يولّد توكن من **32 حرفاً عشوائياً** (أحرف + أرقام). التوكن `"01"` المرسل من Arduino **لا يمكن أن يكون** التوكن الحقيقي المخزّن في قاعدة البيانات.

### ماذا يحدث عند وصول الطلب (لو وصل):
```python
# scanner_routes.py → validate_device()
device = session.query(Device).filter_by(device_id=device_id).first()
if not verify_device_token(device_id, "01", device.device_token):
    # "01" ≠ "a7Xk9Bm3Qp2RnWjL5tY8vC4FgH1DsE0U"
    return False, None, "Invalid device token"   # ← فشل 401
```

### الحل
**الخيار A:** استخراج التوكن الصحيح من قاعدة البيانات ووضعه في Arduino:
```cpp
// استبدل بالتوكن الحقيقي من جدول devices في قاعدة البيانات
#define DEVICE_TOKEN   "a7Xk9Bm3Qp2RnWjL5tY8vC4FgH1DsE0U"
```

**الخيار B:** تحديث قاعدة البيانات لتطابق التوكن `"01"`:
```sql
UPDATE devices SET device_token = '01' WHERE device_id = 'DEVICE001';
```

> ⚠️ الخيار A أفضل أمنياً — لكن الخيار B أبسط للتجربة السريعة.

---

## 🟡 المشكلة المحتملة الثالثة: جدار حماية Windows

### الشرح
حتى بعد تغيير `SERVER_HOST` إلى `"0.0.0.0"`، قد يحظر **Windows Firewall** الاتصالات الواردة على المنفذ 5000.

### كيفية التحقق
شغّل هذا في PowerShell كمسؤول:
```powershell
# إضافة قاعدة للمنفذ 5000
netsh advfirewall firewall add rule name="AUST Server" dir=in action=allow protocol=TCP localport=5000
```

أو مؤقتاً:
```powershell
# تعطيل جدار الحماية مؤقتاً للاختبار فقط
netsh advfirewall set allprofiles state off
```

---

## 🟢 ملاحظة: عنوان IP ثابت

```cpp
#define SERVER_IP      "10.204.231.121"   // IP الكمبيوتر
```

هذا الـ IP يتغير إذا كان الكمبيوتر يستخدم DHCP. إذا تغير، يجب تحديث الكود وإعادة رفعه للـ ESP8266.

**نصيحة:** ثبت الـ IP على الكمبيوتر أو استخدم عنوان IP ثابت.

---

## تحليل كود Arduino — هل المشكلة منه؟

### النتيجة: **لا، كود Arduino سليم**

بعد تحليل كود `scanner_hall.ino` بالكامل (280 سطر):

| المكون | الحالة | ملاحظة |
|--------|--------|--------|
| اتصال WiFi | ✅ سليم | مهلة 15 ثانية، إعادة اتصال تلقائية |
| قراءة RFID | ✅ سليم | MFRC522، تبريد 2 ثانية ضد التكرار |
| بناء JSON | ✅ سليم | `uid` + `device_id` + `device_token` |
| إرسال HTTP POST | ✅ سليم | `WiFiClient` + `HTTPClient`، مهلة 6 ثوان |
| معالجة الاستجابة | ✅ سليم | يقرأ JSON ويعرض LEDs حسب النتيجة |
| صيغة UID | ✅ سليم | HEX بحروف كبيرة — يطابق ما يتوقعه Python |

### مسار الطلب من Arduino:
```
ESP8266 يقرأ البطاقة → يبني JSON → HTTP POST → http://10.204.231.121:5000/api/scan
                                                         ↓
                                              الخادم لا يستجيب (127.0.0.1)
                                                         ↓
                                              http.POST() يُرجع -1 (خطأ اتصال)
                                                         ↓
                                              Serial: "[HTTP] لا يوجد اتصال بالخادم"
                                                         ↓
                                              LED أحمر + بيبين
```

### ما يطبع على Serial Monitor:
إذا فتحت Serial Monitor على 115200 baud، سترى:
```
[WiFi] متصل!
[WiFi] IP: 10.204.231.xxx
الجهاز جاهز — قرب البطاقة...
[RFID] بطاقة: A1B2C3D4
[HTTP] إرسال... -1
[HTTP] لا يوجد اتصال بالخادم        ← هذا هو الدليل
```

الكود `-1` يعني `HTTPC_ERROR_CONNECTION_REFUSED` — أي أن الخادم رفض الاتصال أو لا يوجد أصلاً.

---

## خطة الإصلاح — بالترتيب

### الخطوة 1: تعديل `config.py`
```python
SERVER_HOST = "0.0.0.0"     # بدل "127.0.0.1"
```

### الخطوة 2: التأكد من التوكن
افتح قاعدة البيانات:
```bash
cd data
sqlite3 attendance.db "SELECT device_id, device_token FROM devices WHERE device_id='DEVICE001';"
```
ثم ضع التوكن الصحيح في كود Arduino:
```cpp
#define DEVICE_TOKEN   "التوكن_الحقيقي_من_قاعدة_البيانات"
```

### الخطوة 3: فتح المنفذ في Firewall
```powershell
netsh advfirewall firewall add rule name="AUST Server" dir=in action=allow protocol=TCP localport=5000
```

### الخطوة 4: إعادة التشغيل
1. أغلق الخادم
2. أعد تشغيله: `python main.py server`
3. تأكد أن IP الكمبيوتر لا يزال `10.204.231.121` (شغّل `ipconfig`)
4. إذا تغير — حدّث `SERVER_IP` في Arduino وأعد رفع الكود

### الخطوة 5: اختبار سريع
من أي جهاز على الشبكة (أو من المتصفح):
```
http://10.204.231.121:5000/api/status
```
يجب أن ترى:
```json
{"status": "online", "server_time": "2026-05-07T..."}
```

---

## ملخص

```
السبب الرئيسي: config.py → SERVER_HOST = "127.0.0.1"
                 ↓
الخادم يرفض أي اتصال من خارج الكمبيوتر
                 ↓
ESP8266 يحاول الاتصال بـ 10.204.231.121:5000
                 ↓
يحصل على connection refused (-1)
                 ↓
حتى لو وصل الطلب، التوكن "01" سيفشل التحقق
                 ↓
الحل: غيّر SERVER_HOST لـ "0.0.0.0" + صحّح التوكن
```
