import tkinter as tk
from tkinter import ttk, messagebox
from ui.theme import COLORS, FONTS, create_styled_treeview
from ui.rtl_helper import side_start, side_end, anchor_start, anchor_end, text_justify
from ui import http_client
import threading



class BackupPanel:
    def __init__(self, parent, user=None):
        self.parent = parent
        self.user = user
        c = COLORS
        wrap = tk.Frame(parent, bg=c["bg_dark"], padx=24, pady=16)
        wrap.pack(fill=tk.BOTH, expand=True)

        toolbar = tk.Frame(wrap, bg=c["bg_dark"])
        toolbar.pack(fill=tk.X, pady=(0, 16))

        tk.Button(toolbar, text="  إنشاء نسخة احتياطية", command=self._create_backup,
                  bg=c["primary"], fg="#ffffff", font=FONTS["body_bold"],
                  relief="flat", cursor="hand2", padx=16, pady=8, bd=0).pack(side=side_start(), padx=(0, 8))
        tk.Button(toolbar, text="  تحديث القائمة", command=self._load,
                  bg=c["bg_light"], fg=c["text_primary"], font=FONTS["body_bold"],
                  relief="flat", cursor="hand2", padx=14, pady=6, bd=0).pack(side=side_start())

        cols = ("filename", "size", "date", "action")
        self.tree = create_styled_treeview(wrap, columns=cols, show="headings", height=18)
        headers = {"filename": ("اسم الملف", 280, anchor_start()), "size": ("الحجم", 120, "center"),
                   "date": ("التاريخ", 200, "center"), "action": ("", 100, "center")}
        for col, (h, w, anch) in headers.items():
            self.tree.heading(col, text=h, anchor=anch)
            self.tree.column(col, width=w, anchor=anch)

        vsb = ttk.Scrollbar(wrap, orient=tk.VERTICAL, command=self.tree.yview)
        vsb.pack(side=side_end(), fill=tk.Y)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        info = tk.Label(wrap, text="ملاحظة: الاستعادة تتطلب إعادة تشغيل الخادم بعد الاستعادة.",
                        font=FONTS["small"], bg=c["bg_dark"], fg=c["warning"], anchor=anchor_start())
        info.pack(fill=tk.X, pady=(12, 0))

        self._load()

    def _load(self):
        for r in self.tree.get_children():
            self.tree.delete(r)

        def do():
            try:
                resp = http_client.api_get("/api/backup/list")
                data = resp.json()
            except Exception:
                return
            for b in data.get("backups", []):
                size_kb = b["size"] / 1024
                self.tree.insert("", tk.END, values=(
                    b["filename"],
                    f"{size_kb:.1f} KB",
                    b["date"][:19].replace("T", " "),
                    "استعادة",
                ))
        threading.Thread(target=do, daemon=True).start()

    def _create_backup(self):
        def do():
            try:
                resp = http_client.api_post("/api/backup/create")
                data = resp.json()
                if data.get("success"):
                    messagebox.showinfo("نجاح", f"تم إنشاء النسخة: {data.get('filename', '')}")
                    self._load()
                else:
                    messagebox.showerror("خطأ", data.get("error", "فشل"))
            except Exception as ex:
                messagebox.showerror("خطأ", str(ex))
        threading.Thread(target=do, daemon=True).start()

    def _restore(self, filename):
        if not messagebox.askyesno("تأكيد",
                "سيتم استبدال البيانات الحالية. هل أنت متأكد؟"):
            return
        def do():
            try:
                resp = http_client.api_post("/api/backup/restore", json_body={"filename": filename})
                data = resp.json()
                if data.get("success"):
                    messagebox.showinfo("نجاح",
                        "تمت الاستعادة. يرجى إعادة تشغيل الخادم.")
                    self._load()
                else:
                    messagebox.showerror("خطأ", data.get("error", "فشل"))
            except Exception as ex:
                messagebox.showerror("خطأ", str(ex))
        threading.Thread(target=do, daemon=True).start()
