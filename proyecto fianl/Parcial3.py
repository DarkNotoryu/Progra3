import json
import uuid
import os
from datetime import datetime, timedelta
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog

# ===== Archivos y formatos =====
DATA_FILE = "tasks.json"
SUBJECTS_FILE = "materias.json"
CONFIG_FILE = "config.json"
DATE_FORMAT = "%Y-%m-%d %H:%M"  # formato mostrado al usuario

# ===== Utilidades de JSON y fechas =====
def safe_load_json(path, default):
    if not os.path.exists(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default

def safe_save_json(path, data):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False

def load_tasks():
    return safe_load_json(DATA_FILE, [])

def save_tasks(tasks):
    safe_save_json(DATA_FILE, tasks)

def parse_date(datestr):
    try:
        return datetime.strptime(datestr.strip(), DATE_FORMAT)
    except Exception:
        return None

def iso(dt):
    return dt.isoformat()

def fromiso(s):
    try:
        return datetime.fromisoformat(s)
    except Exception:
        return None

# ===== Configuración del usuario =====
class ConfigManager:
    DEFAULTS = {
        "theme": "light",  # light | dark
        "default_reminder_minutes": 30,
        "export_dir": os.getcwd(),
        "popup_notifications": False,
        "ia_backend": "openai",  # simulado | openai | transformers (usaremos openai)
        "calendar_enabled": True
    }

    def __init__(self, path=CONFIG_FILE):
        self.path = path
        self.cfg = safe_load_json(self.path, self.DEFAULTS.copy())
        for k, v in self.DEFAULTS.items():
            self.cfg.setdefault(k, v)

    def get(self, key):
        return self.cfg.get(key, self.DEFAULTS.get(key))

    def set(self, key, value):
        self.cfg[key] = value
        safe_save_json(self.path, self.cfg)

# ===== Gestión de materias =====
class SubjectManager:
    def __init__(self, path=SUBJECTS_FILE):
        self.path = path
        self.subjects = safe_load_json(self.path, [])
        self.subjects = sorted(set(s.strip() for s in self.subjects if s.strip()))

    def save(self):
        safe_save_json(self.path, self.subjects)

    def list(self):
        return list(self.subjects)

    def add(self, name):
        name = name.strip()
        if not name:
            return False, "La materia no puede estar vacía."
        if name in self.subjects:
            return False, "La materia ya existe."
        self.subjects.append(name)
        self.subjects.sort()
        self.save()
        return True, None

    def remove(self, name):
        if name in self.subjects:
            self.subjects.remove(name)
            self.save()
            return True, None
        return False, "La materia no existe."

    def rename(self, old, new):
        new = new.strip()
        if not new:
            return False, "El nuevo nombre no puede estar vacío."
        if old not in self.subjects:
            return False, "La materia original no existe."
        if new in self.subjects and new != old:
            return False, "Ya existe una materia con ese nombre."
        idx = self.subjects.index(old)
        self.subjects[idx] = new
        self.subjects.sort()
        self.save()
        return True, None

class SubjectsDialog(simpledialog.Dialog):
    def __init__(self, parent, subject_mgr):
        self.subject_mgr = subject_mgr
        super().__init__(parent, title="Gestión de materias")

    def body(self, master):
        ttk.Label(master, text="Materias registradas:").grid(row=0, column=0, sticky="w")
        self.listbox = tk.Listbox(master, height=8, exportselection=False)
        self.listbox.grid(row=1, column=0, columnspan=3, sticky="nsew", padx=(0, 6))
        self.refresh()

        ttk.Button(master, text="Añadir", command=self.add).grid(row=2, column=0, sticky="w", pady=4)
        ttk.Button(master, text="Renombrar", command=self.rename).grid(row=2, column=1, sticky="w", pady=4)
        ttk.Button(master, text="Eliminar", command=self.delete).grid(row=2, column=2, sticky="w", pady=4)
        return self.listbox

    def refresh(self):
        self.listbox.delete(0, "end")
        for s in self.subject_mgr.list():
            self.listbox.insert("end", s)

    def add(self):
        name = simpledialog.askstring("Añadir materia", "Nombre de la materia:", parent=self)
        if name is None:
            return
        ok, err = self.subject_mgr.add(name)
        if not ok:
            messagebox.showerror("Materias", err, parent=self)
        self.refresh()

    def rename(self):
        sel = self.listbox.curselection()
        if not sel:
            messagebox.showwarning("Materias", "Selecciona una materia.", parent=self)
            return
        old = self.listbox.get(sel[0])
        new = simpledialog.askstring("Renombrar materia", f"Nuevo nombre para '{old}':", parent=self)
        if new is None:
            return
        ok, err = self.subject_mgr.rename(old, new)
        if not ok:
            messagebox.showerror("Materias", err, parent=self)
        self.refresh()

    def delete(self):
        sel = self.listbox.curselection()
        if not sel:
            messagebox.showwarning("Materias", "Selecciona una materia.", parent=self)
            return
        name = self.listbox.get(sel[0])
        if messagebox.askyesno("Eliminar materia", f"¿Eliminar '{name}'?", parent=self):
            ok, err = self.subject_mgr.remove(name)
            if not ok:
                messagebox.showerror("Materias", err, parent=self)
            self.refresh()

# ===== Calendario (tkcalendar opcional) =====
def import_tkcalendar():
    try:
        from tkcalendar import Calendar
        return Calendar
    except Exception:
        return None

class CalendarWindow(tk.Toplevel):
    def __init__(self, parent, tasks, cfg):
        super().__init__(parent)
        self.title("Calendario académico")
        self.geometry("500x420")
        self.tasks = tasks
        self.cfg = cfg
        self.Calendar = import_tkcalendar()

        if self.Calendar is None:
            ttk.Label(self, text="tkcalendar no está instalado.\nInstala con: pip install tkcalendar").pack(pady=20)
            ttk.Button(self, text="Cerrar", command=self.destroy).pack(pady=10)
            return

        today = datetime.today()
        self.cal = self.Calendar(self, selectmode="day", year=today.year, month=today.month, day=today.day)
        self.cal.pack(padx=10, pady=10, fill="both", expand=True)

        frm = ttk.Frame(self)
        frm.pack(fill="x", padx=10, pady=(0,10))
        ttk.Label(frm, text="Tareas del día seleccionado:").pack(anchor="w")
        self.listbox = tk.Listbox(frm, height=7)
        self.listbox.pack(fill="x")

        self.cal.bind("<<CalendarSelected>>", lambda e: self.refresh_day())
        self.refresh_day()

    def refresh_day(self):
        self.listbox.delete(0, "end")
        date_str = self.cal.get_date()  # mm/dd/yyyy por defecto
        try:
            month, day, year = [int(x) for x in date_str.split("/")]
            sel_date = datetime(year, month, day).date()
        except Exception:
            return

        for t in self.tasks:
            due_iso = t.get("due")
            if not due_iso:
                continue
            due_dt = fromiso(due_iso)
            if not due_dt:
                continue
            if due_dt.date() == sel_date:
                status = t.get("status", "Pendiente")
                self.listbox.insert("end", f"{due_dt.strftime('%H:%M')} - {t.get('title')} [{status}]")

# ===== IA Helper con OpenAI =====
class IAHelper:
    def __init__(self, backend="openai"):
        self.backend = backend
        self.openai = None
        if backend == "openai":
            try:
                import openai
                self.openai = openai
                self.openai.api_key = os.environ.get("OPENAI_API_KEY")
            except Exception:
                self.openai = None
                self.backend = "simulado"

    def generar_resumen(self, texto):
        texto = (texto or "").strip()
        if not texto:
            return "No hay contenido para resumir."
        if self.backend == "openai" and self.openai:
            try:
                response = self.openai.ChatCompletion.create(
                    model="gpt-4o-mini",
                    messages=[
                        {"role": "system", "content": "Eres un asistente que resume textos académicos de forma clara y estructurada."},
                        {"role": "user", "content": f"Resume el siguiente texto en 5 puntos clave:\n\n{texto}"}
                    ],
                    temperature=0.3,
                    max_tokens=400
                )
                return response.choices[0].message["content"].strip()
            except Exception as e:
                return f"Error al conectar con OpenAI: {e}"
        # Simulado sencillo si no hay backend
        sentences = [s.strip() for s in texto.split(".") if s.strip()]
        head = sentences[:3]
        bullets = [
            f"- Idea clave: {sentences[0][:120]}..." if sentences else "- Idea clave: sin contenido",
            f"- Longitud: {len(texto)} caracteres",
        ]
        return "\n".join(head + bullets)

    def generar_cuestionario(self, tema, n=5):
        tema = (tema or "").strip()
        if not tema:
            tema = "tema"
        if self.backend == "openai" and self.openai:
            try:
                response = self.openai.ChatCompletion.create(
                    model="gpt-4o-mini",
                    messages=[
                        {"role": "system", "content": "Genera preguntas de opción múltiple claras y útiles para estudiar."},
                        {"role": "user", "content": f"Crea {n} preguntas de opción múltiple sobre el tema: {tema}. Incluye 4 opciones y marca la correcta."}
                    ],
                    temperature=0.3,
                    max_tokens=800
                )
                return response.choices[0].message["content"].strip()
            except Exception as e:
                return f"Error al conectar con OpenAI: {e}"
        # Simulado sencillo
        out = []
        for i in range(n):
            out.append(f"{i+1}. Pregunta sobre {tema}\nOpciones: A) Concepto B) Ejemplo C) Proceso D) Aplicación\nRespuesta: A)\n")
        return "\n".join(out)

# ===== Diálogo de configuración =====
class ConfigDialog(simpledialog.Dialog):
    def __init__(self, parent, cfg: ConfigManager):
        self.cfg = cfg
        super().__init__(parent, title="Configuraciones")

    def body(self, master):
        ttk.Label(master, text="Tema:").grid(row=0, column=0, sticky="w")
        self.cmb_theme = ttk.Combobox(master, values=["light", "dark"], state="readonly", width=10)
        self.cmb_theme.set(self.cfg.get("theme"))
        self.cmb_theme.grid(row=0, column=1, sticky="w")

        ttk.Label(master, text="Recordatorio por defecto (min):").grid(row=1, column=0, sticky="w")
        self.entry_rem = ttk.Entry(master, width=8)
        self.entry_rem.insert(0, str(self.cfg.get("default_reminder_minutes")))
        self.entry_rem.grid(row=1, column=1, sticky="w")

        ttk.Label(master, text="Carpeta de exportación:").grid(row=2, column=0, sticky="w")
        self.entry_dir = ttk.Entry(master, width=36)
        self.entry_dir.insert(0, self.cfg.get("export_dir"))
        self.entry_dir.grid(row=2, column=1, sticky="w")
        ttk.Button(master, text="Elegir...", command=self.pick_dir).grid(row=2, column=2, sticky="w")

        ttk.Label(master, text="Backend IA:").grid(row=3, column=0, sticky="w")
        self.cmb_ia = ttk.Combobox(master, values=["openai", "simulado"], state="readonly", width=12)
        self.cmb_ia.set(self.cfg.get("ia_backend"))
        self.cmb_ia.grid(row=3, column=1, sticky="w")

        self.var_popups = tk.BooleanVar(value=self.cfg.get("popup_notifications"))
        ttk.Checkbutton(master, text="Usar ventanas emergentes para notificaciones", variable=self.var_popups).grid(row=4, column=0, columnspan=3, sticky="w", pady=(6,0))

        self.var_cal = tk.BooleanVar(value=self.cfg.get("calendar_enabled"))
        ttk.Checkbutton(master, text="Habilitar vista de calendario", variable=self.var_cal).grid(row=5, column=0, columnspan=3, sticky="w")

        return self.cmb_theme

    def pick_dir(self):
        d = filedialog.askdirectory(title="Selecciona carpeta de exportación")
        if d:
            self.entry_dir.delete(0, "end")
            self.entry_dir.insert(0, d)

    def validate(self):
        try:
            r = int(self.entry_rem.get().strip())
            if r < 0:
                raise ValueError
        except Exception:
            messagebox.showerror("Configuraciones", "El recordatorio debe ser entero >= 0.")
            return False
        return True

    def apply(self):
        self.cfg.set("theme", self.cmb_theme.get())
        self.cfg.set("default_reminder_minutes", int(self.entry_rem.get().strip()))
        self.cfg.set("export_dir", self.entry_dir.get().strip())
        self.cfg.set("popup_notifications", bool(self.var_popups.get()))
        self.cfg.set("ia_backend", self.cmb_ia.get())
        self.cfg.set("calendar_enabled", bool(self.var_cal.get()))

# ===== Diálogo de tarea =====
class TaskDialog(simpledialog.Dialog):
    def __init__(self, parent, title=None, task=None, subject_mgr: SubjectManager=None, cfg: ConfigManager=None):
        self.task = task
        self.subject_mgr = subject_mgr
        self.cfg = cfg
        super().__init__(parent, title)

    def body(self, master):
        ttk.Label(master, text="Título:").grid(row=0, column=0, sticky="w")
        self.entry_title = ttk.Entry(master, width=50)
        self.entry_title.grid(row=0, column=1, columnspan=3, pady=2, sticky="w")

        ttk.Label(master, text="Materia:").grid(row=1, column=0, sticky="w")
        self.cmb_subject = ttk.Combobox(master, values=self.subject_mgr.list(), state="readonly", width=30)
        self.cmb_subject.grid(row=1, column=1, pady=2, sticky="w")

        ttk.Label(master, text=f"Fecha límite ({DATE_FORMAT}):").grid(row=2, column=0, sticky="w")
        self.entry_due = ttk.Entry(master, width=25)
        self.entry_due.grid(row=2, column=1, pady=2, sticky="w")

        ttk.Label(master, text="Prioridad:").grid(row=3, column=0, sticky="w")
        self.cmb_priority = ttk.Combobox(master, values=["Alta", "Media", "Baja"], state="readonly", width=10)
        self.cmb_priority.grid(row=3, column=1, pady=2, sticky="w")

        ttk.Label(master, text="Recordatorio (minutos antes):").grid(row=4, column=0, sticky="w")
        self.entry_reminder = ttk.Entry(master, width=10)
        self.entry_reminder.grid(row=4, column=1, pady=2, sticky="w")

        ttk.Label(master, text="Estado:").grid(row=5, column=0, sticky="w")
        self.cmb_status = ttk.Combobox(master, values=["Pendiente", "Completa"], state="readonly", width=12)
        self.cmb_status.grid(row=5, column=1, pady=2, sticky="w")

        ttk.Label(master, text="Descripción:").grid(row=6, column=0, sticky="nw", pady=(6,0))
        self.txt_description = tk.Text(master, width=60, height=8, wrap="word")
        self.txt_description.grid(row=6, column=1, columnspan=3, pady=(6,0), sticky="w")

        if self.task:
            self.entry_title.insert(0, self.task.get("title", ""))
            self.cmb_subject.set(self.task.get("subject", ""))
            if self.task.get("due"):
                due_dt = fromiso(self.task.get("due"))
                if due_dt:
                    self.entry_due.insert(0, due_dt.strftime(DATE_FORMAT))
            self.cmb_priority.set(self.task.get("priority", "Media"))
            self.entry_reminder.insert(0, str(self.task.get("reminder_minutes", self.cfg.get("default_reminder_minutes"))))
            self.cmb_status.set(self.task.get("status", "Pendiente"))
            self.txt_description.insert("1.0", self.task.get("description", ""))
        else:
            self.cmb_priority.set("Media")
            self.cmb_status.set("Pendiente")
            self.entry_reminder.insert(0, str(self.cfg.get("default_reminder_minutes")))

        return self.entry_title

    def validate(self):
        title = self.entry_title.get().strip()
        if not title:
            messagebox.showerror("Validación", "El título es obligatorio.")
            return False

        subject = self.cmb_subject.get().strip()
        if not subject:
            messagebox.showerror("Validación", "Selecciona una materia.")
            return False

        due_str = self.entry_due.get().strip()
        if due_str:
            dt = parse_date(due_str)
            if not dt:
                messagebox.showerror("Validación", f"La fecha debe tener formato {DATE_FORMAT}")
                return False
            if dt < datetime.now():
                messagebox.showerror("Validación", "La fecha límite no puede estar en el pasado.")
                return False

        rem = self.entry_reminder.get().strip()
        if rem:
            try:
                r = int(rem)
                if r < 0:
                    raise ValueError
            except Exception:
                messagebox.showerror("Validación", "El recordatorio debe ser un número entero de minutos (>= 0).")
                return False
        return True

    def apply(self):
        title = self.entry_title.get().strip()
        subject = self.cmb_subject.get().strip()
        due_str = self.entry_due.get().strip()
        due_iso = None
        if due_str:
            dt = parse_date(due_str)
            if dt:
                due_iso = iso(dt)
        priority = self.cmb_priority.get() or "Media"
        reminder = int(self.entry_reminder.get().strip() or 0)
        status = self.cmb_status.get() or "Pendiente"
        description = self.txt_description.get("1.0", "end").strip()
        self.result = {
            "title": title,
            "subject": subject,
            "due": due_iso,
            "priority": priority,
            "reminder_minutes": reminder,
            "status": status,
            "description": description,
        }

# ===== App principal =====
class TaskManagerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Gestor de Tareas y Recordatorios")
        self.cfg = ConfigManager()
        self.subject_mgr = SubjectManager()
        self.tasks = load_tasks()
        self.ia = IAHelper(backend=self.cfg.get("ia_backend"))

        self.build_ui()
        self.apply_theme()
        self.refresh_filters()
        self.refresh_tree()

        self.status_var = tk.StringVar(value="Listo")
        self.statusbar = ttk.Label(self.root, textvariable=self.status_var, anchor="w")
        self.statusbar.pack(fill="x", padx=8, pady=(0,6))

        self.check_notifications()
        self.root.after(60 * 1000, self.periodic_check)

    # ---- UI ----
    def build_ui(self):
        self.build_menu()

        frm_top = ttk.Frame(self.root)
        frm_top.pack(fill="x", padx=8, pady=6)

        ttk.Button(frm_top, text="Añadir tarea", command=self.add_task_dialog).pack(side="left")
        ttk.Button(frm_top, text="Editar tarea", command=self.edit_task_dialog).pack(side="left", padx=(6,0))
        ttk.Button(frm_top, text="Eliminar tarea", command=self.delete_task).pack(side="left", padx=(6,0))
        ttk.Button(frm_top, text="Marcar/Desmarcar completa", command=self.toggle_complete).pack(side="left", padx=(6,0))

        ttk.Button(frm_top, text="Resumen IA", command=self.generar_resumen_ia).pack(side="left", padx=(6,0))
        ttk.Button(frm_top, text="Cuestionario IA", command=self.generar_cuestionario_ia).pack(side="left", padx=(6,0))

        frm_filters = ttk.Frame(self.root)
        frm_filters.pack(fill="x", padx=8, pady=(0,6))

        ttk.Label(frm_filters, text="Materia:").pack(side="left")
        self.cmb_subject = ttk.Combobox(frm_filters, values=["Todos"], state="readonly", width=20)
        self.cmb_subject.set("Todos")
        self.cmb_subject.pack(side="left", padx=(4, 12))
        self.cmb_subject.bind("<<ComboboxSelected>>", lambda e: self.on_filter_change())

        ttk.Label(frm_filters, text="Estado:").pack(side="left")
        self.cmb_status = ttk.Combobox(frm_filters, values=["Todos", "Pendiente", "Completa"], state="readonly", width=12)
        self.cmb_status.set("Todos")
        self.cmb_status.pack(side="left", padx=(4, 12))
        self.cmb_status.bind("<<ComboboxSelected>>", lambda e: self.on_filter_change())

        ttk.Button(frm_filters, text="Mostrar todo", command=self.clear_filters).pack(side="left")

        cols = ("title", "subject", "due", "priority", "status")
        self.tree = ttk.Treeview(self.root, columns=cols, show="headings", selectmode="browse")
        for c, label in zip(cols, ["Título", "Materia", "Fecha límite", "Prioridad", "Estado"]):
            self.tree.heading(c, text=label)

        self.tree.column("title", width=240, anchor="w")
        self.tree.column("subject", width=150, anchor="center")
        self.tree.column("due", width=160, anchor="center")
        self.tree.column("priority", width=90, anchor="center")
        self.tree.column("status", width=100, anchor="center")

        self.tree.tag_configure("Alta", background="#ffdede")
        self.tree.tag_configure("Media", background="#fff2cc")
        self.tree.tag_configure("Baja", background="#e8ffeb")
        self.tree.tag_configure("Vencida", background="#f2dede")
        self.tree.tag_configure("Completed", foreground="#6c6c6c")

        self.tree.pack(fill="both", expand=True, padx=8, pady=(0,8))
        self.tree.bind("<Double-1>", lambda e: self.edit_task_dialog())
        self.tree.bind("<<TreeviewSelect>>", lambda e: self.on_tree_select())

        frm_bottom = ttk.Frame(self.root)
        frm_bottom.pack(fill="x", padx=8, pady=(0,8))

        ttk.Label(frm_bottom, text="Descripción:").pack(anchor="w")
        self.txt_description = tk.Text(frm_bottom, height=4, wrap="word")
        self.txt_description.pack(fill="x")
        self.txt_description.configure(state="disabled")

    def build_menu(self):
        menubar = tk.Menu(self.root)
        m_archivo = tk.Menu(menubar, tearoff=0)
        m_archivo.add_command(label="Exportar CSV", command=self.export_csv)
        m_archivo.add_command(label="Exportar Excel", command=self.export_excel)
        m_archivo.add_separator()
        m_archivo.add_command(label="Calendario académico", command=self.open_calendar)
        m_archivo.add_separator()
        m_archivo.add_command(label="Salir", command=self.root.quit)
        menubar.add_cascade(label="Archivo", menu=m_archivo)

        m_conf = tk.Menu(menubar, tearoff=0)
        m_conf.add_command(label="Materias…", command=self.open_subjects)
        m_conf.add_command(label="Preferencias…", command=self.open_config)
        menubar.add_cascade(label="Configuraciones", menu=m_conf)

        m_help = tk.Menu(menubar, tearoff=0)
        m_help.add_command(label="Acerca de", command=lambda: messagebox.showinfo("Acerca de", "Gestor académico v1.2"))
        menubar.add_cascade(label="Ayuda", menu=m_help)

        self.root.config(menu=menubar)

    def apply_theme(self):
        style = ttk.Style()
        theme = self.cfg.get("theme")
        if theme == "dark":
            style.theme_use("clam")
            style.configure(".", background="#2b2b2b", foreground="#e6e6e6")
            style.configure("Treeview", fieldbackground="#2b2b2b", background="#2b2b2b", foreground="#e6e6e6")
            style.configure("TEntry", fieldbackground="#3a3a3a")
        else:
            style.theme_use("clam")

    # ---- Filtros y árbol ----
    def refresh_filters(self):
        subjects = self.subject_mgr.list()
        values = ["Todos"] + subjects
        self.cmb_subject['values'] = values
        if self.cmb_subject.get() not in values:
            self.cmb_subject.set("Todos")

    def refresh_tree(self):
        for it in self.tree.get_children():
            self.tree.delete(it)

        subject_filter = self.cmb_subject.get() if self.cmb_subject.get() and self.cmb_subject.get() != "Todos" else None
        status_filter = self.cmb_status.get() if self.cmb_status.get() and self.cmb_status.get() != "Todos" else None

        def sort_key(t):
            d = fromiso(t.get("due")) or datetime.max
            p = {"Alta": 0, "Media": 1, "Baja": 2}.get(t.get("priority", "Media"), 1)
            return (d, p)
        tasks_sorted = sorted(self.tasks, key=sort_key)

        now = datetime.now()
        for t in tasks_sorted:
            if subject_filter and t.get("subject") != subject_filter:
                continue
            if status_filter and t.get("status") != status_filter:
                continue
            title = t.get("title", "")
            subject = t.get("subject", "")
            due_dt = fromiso(t.get("due")) if t.get("due") else None
            due_str = due_dt.strftime(DATE_FORMAT) if due_dt else ""
            priority = t.get("priority", "Media")
            status = t.get("status", "Pendiente")
            tags = (priority,)
            if status == "Completa":
                tags = ("Completed",)
            else:
                if due_dt and due_dt < now:
                    tags = ("Vencida",)
            iid = t.get("id")
            self.tree.insert("", "end", iid=iid, values=(title, subject, due_str, priority, status), tags=tags)

    def on_tree_select(self):
        sel = self.tree.selection()
        self.txt_description.configure(state="normal")
        self.txt_description.delete("1.0", "end")
        if not sel:
            self.txt_description.configure(state="disabled")
            return
        iid = sel[0]
        task = self.find_task(iid)
        if task:
            desc = task.get("description", "")
            self.txt_description.insert("1.0", desc)
        self.txt_description.configure(state="disabled")

    def on_filter_change(self):
        self.refresh_tree()

    def clear_filters(self):
        self.cmb_subject.set("Todos")
        self.cmb_status.set("Todos")
        self.refresh_tree()

    # ---- Búsqueda y validaciones ----
    def find_task(self, task_id):
        for t in self.tasks:
            if t.get("id") == task_id:
                return t
        return None

    def is_duplicate_title(self, title, exclude_id=None):
        title_norm = title.strip().lower()
        for t in self.tasks:
            if exclude_id and t.get("id") == exclude_id:
                continue
            if t.get("title", "").strip().lower() == title_norm:
                return True
        return False

    # ---- CRUD tareas ----
    def add_task_dialog(self):
        d = TaskDialog(self.root, title="Añadir tarea", subject_mgr=self.subject_mgr, cfg=self.cfg)
        if d.result:
            new_task = d.result
            if self.is_duplicate_title(new_task["title"]):
                messagebox.showerror("Validación", "Ya existe una tarea con ese título.")
                return
            if new_task["due"]:
                due_dt = fromiso(new_task["due"])
                if due_dt and due_dt < datetime.now():
                    messagebox.showerror("Validación", "La fecha límite no puede estar en el pasado.")
                    return
            subj = new_task.get("subject", "")
            if subj and subj not in self.subject_mgr.list():
                messagebox.showerror("Validación", "La materia seleccionada no existe.")
                return

            new_task["id"] = str(uuid.uuid4())
            new_task.setdefault("status", "Pendiente")
            new_task.setdefault("notified", False)
            new_task.setdefault("overdue_notified", False)
            self.tasks.append(new_task)
            save_tasks(self.tasks)
            self.refresh_filters()
            self.refresh_tree()

    def edit_task_dialog(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Editar tarea", "Selecciona primero la tarea que quieres editar.")
            return
        iid = sel[0]
        task = self.find_task(iid)
        if not task:
            messagebox.showerror("Editar tarea", "No se encontró la tarea seleccionada.")
            return
        d = TaskDialog(self.root, title="Editar tarea", task=task, subject_mgr=self.subject_mgr, cfg=self.cfg)
        if d.result:
            updated = d.result
            if self.is_duplicate_title(updated["title"], exclude_id=task["id"]):
                messagebox.showerror("Validación", "Ya existe otra tarea con ese título.")
                return
            if updated["due"]:
                due_dt = fromiso(updated["due"])
                if due_dt and due_dt < datetime.now():
                    messagebox.showerror("Validación", "La fecha límite no puede estar en el pasado.")
                    return
            subj = updated.get("subject", "")
            if subj and subj not in self.subject_mgr.list():
                messagebox.showerror("Validación", "La materia seleccionada no existe.")
                return

            task.update({
                "title": updated.get("title"),
                "subject": updated.get("subject"),
                "description": updated.get("description"),
                "due": updated.get("due"),
                "priority": updated.get("priority"),
                "status": updated.get("status", task.get("status", "Pendiente")),
                "reminder_minutes": updated.get("reminder_minutes", task.get("reminder_minutes", self.cfg.get("default_reminder_minutes")))
            })
            task["notified"] = False
            task["overdue_notified"] = False

            save_tasks(self.tasks)
            self.refresh_filters()
            self.refresh_tree()

    def delete_task(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Eliminar tarea", "Selecciona primero la tarea que quieres eliminar.")
            return
        iid = sel[0]
        task = self.find_task(iid)
        if not task:
            return
        if messagebox.askyesno("Eliminar tarea", f"¿Seguro que quieres eliminar la tarea '{task.get('title')}'?"):
            self.tasks = [t for t in self.tasks if t.get("id") != iid]
            save_tasks(self.tasks)
            self.refresh_filters()
            self.refresh_tree()

    def toggle_complete(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Estado tarea", "Selecciona primero la tarea.")
            return
        iid = sel[0]
        task = self.find_task(iid)
        if not task:
            return
        task["status"] = "Completa" if task.get("status") != "Completa" else "Pendiente"
        save_tasks(self.tasks)
        self.refresh_tree()

    # ---- Notificaciones ----
    def notify(self, title, text, level="info"):
        if self.cfg.get("popup_notifications"):
            if level == "warn":
                messagebox.showwarning(title, text)
            else:
                messagebox.showinfo(title, text)
        else:
            self.status_var.set(f"{title}: {text}")

    def check_notifications(self):
        now = datetime.now()
        any_change = False
        for t in self.tasks:
            if t.get("status") == "Completa":
                continue
            due_s = t.get("due")
            if not due_s:
                continue
            due_dt = fromiso(due_s)
            if not due_dt:
                continue

            reminder = int(t.get("reminder_minutes", self.cfg.get("default_reminder_minutes")))
            notify_time = due_dt - timedelta(minutes=reminder) if reminder > 0 else None
            notified = t.get("notified", False)

            if notify_time and now >= notify_time and not notified:
                self.notify("Recordatorio", f"{t.get('title')} ({t.get('subject','')}) para {due_dt.strftime(DATE_FORMAT)}", level="info")
                t["notified"] = True
                any_change = True
            elif now >= due_dt and not t.get("overdue_notified", False):
                self.notify("Tarea vencida", f"{t.get('title')} ({t.get('subject','')}) venció a las {due_dt.strftime(DATE_FORMAT)}", level="warn")
                t["overdue_notified"] = True
                any_change = True
        if any_change:
            save_tasks(self.tasks)

    def periodic_check(self):
        self.check_notifications()
        self.refresh_tree()
        self.root.after(60 * 1000, self.periodic_check)

    # ---- Exportaciones ----
    def export_csv(self):
        outdir = self.cfg.get("export_dir")
        os.makedirs(outdir, exist_ok=True)
        path = os.path.join(outdir, "reporte_tareas.csv")
        import csv
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["Título", "Materia", "Fecha límite", "Prioridad", "Estado", "Recordatorio(min)", "Descripción"])
            for t in self.tasks:
                due_dt = fromiso(t.get("due")) if t.get("due") else None
                due_str = due_dt.strftime(DATE_FORMAT) if due_dt else ""
                w.writerow([
                    t.get("title",""),
                    t.get("subject",""),
                    due_str,
                    t.get("priority","Media"),
                    t.get("status","Pendiente"),
                    t.get("reminder_minutes", self.cfg.get("default_reminder_minutes")),
                    t.get("description","").replace("\n"," ")
                ])
        messagebox.showinfo("Exportar CSV", f"Exportado en:\n{path}")

    def export_excel(self):
        try:
            from openpyxl import Workbook
        except Exception:
            messagebox.showerror("Exportar Excel", "Instala 'openpyxl' para exportar a Excel.")
            return
        outdir = self.cfg.get("export_dir")
        os.makedirs(outdir, exist_ok=True)
        path = os.path.join(outdir, "reporte_tareas.xlsx")
        wb = Workbook()
        ws = wb.active
        ws.title = "Tareas"
        ws.append(["Título", "Materia", "Fecha límite", "Prioridad", "Estado", "Recordatorio(min)", "Descripción"])

        total = len(self.tasks)
        comp = sum(1 for t in self.tasks if t.get("status") == "Completa")
        pend = sum(1 for t in self.tasks if t.get("status") != "Completa")
        venc = sum(1 for t in self.tasks if t.get("status") != "Completa" and t.get("due") and fromiso(t["due"]) and fromiso(t["due"]) < datetime.now())

        for t in self.tasks:
            due_dt = fromiso(t.get("due")) if t.get("due") else None
            due_str = due_dt.strftime(DATE_FORMAT) if due_dt else ""
            ws.append([
                t.get("title",""),
                t.get("subject",""),
                due_str,
                t.get("priority","Media"),
                t.get("status","Pendiente"),
                t.get("reminder_minutes", self.cfg.get("default_reminder_minutes")),
                t.get("description","")
            ])

        ws2 = wb.create_sheet(title="Estadísticas")
        ws2.append(["Total", total])
        ws2.append(["Completadas", comp])
        ws2.append(["Pendientes", pend])
        ws2.append(["Vencidas", venc])
        ws2.append(["% Completadas", f"{(comp/total*100) if total else 0:.1f}%"])
        wb.save(path)
        messagebox.showinfo("Exportar Excel", f"Exportado en:\n{path}")

    # ---- Menús acciones ----
    def open_subjects(self):
        SubjectsDialog(self.root, self.subject_mgr)
        self.refresh_filters()

    def open_config(self):
        ConfigDialog(self.root, self.cfg)
        self.ia = IAHelper(backend=self.cfg.get("ia_backend"))
        self.apply_theme()

    def open_calendar(self):
        if not self.cfg.get("calendar_enabled"):
            messagebox.showinfo("Calendario", "La vista de calendario está deshabilitada en Configuraciones.")
            return
        CalendarWindow(self.root, self.tasks, self.cfg)

    # ---- IA acciones ----
    def generar_resumen_ia(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("IA", "Selecciona primero una tarea.")
            return
        task = self.find_task(sel[0])
        texto = task.get("description", "").strip()
        if not texto:
            messagebox.showwarning("IA", "La tarea no tiene descripción para resumir.")
            return
        resumen = self.ia.generar_resumen(texto)
        self.show_text_window("Resumen IA", resumen)

    def generar_cuestionario_ia(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("IA", "Selecciona primero una tarea.")
            return
        task = self.find_task(sel[0])
        tema = task.get("subject", "").strip() or task.get("title", "")
        quiz_text = self.ia.generar_cuestionario(tema, n=5)
        self.show_text_window("Cuestionario IA", quiz_text)

    def show_text_window(self, title, content):
        win = tk.Toplevel(self.root)
        win.title(title)
        win.geometry("600x400")
        txt = tk.Text(win, wrap="word")
        txt.pack(fill="both", expand=True)
        txt.insert("1.0", content)
        txt.configure(state="disabled")
        ttk.Button(win, text="Cerrar", command=win.destroy).pack(pady=6)

# ===== main =====
def main():
    root = tk.Tk()
    app = TaskManagerApp(root)
    root.geometry("960x640")
    root.mainloop()

if __name__ == "__main__":
    main()