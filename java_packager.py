"""
Java Packager - Empaquetador visual para proyectos Java
Requiere: pip install Pillow
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import subprocess
import threading
import os
import sys
import shutil

# ─── Intento importar Pillow para conversión de íconos ───────────────────────
try:
    from PIL import Image
    PILLOW_OK = True
except ImportError:
    PILLOW_OK = False

# ══════════════════════════════════════════════════════════════════════════════
#  COLORES Y ESTILOS
# ══════════════════════════════════════════════════════════════════════════════
BG        = "#0f0f1a"
PANEL     = "#1a1a2e"
ACCENT    = "#4f8ef7"
ACCENT2   = "#a78bfa"
SUCCESS   = "#34d399"
WARNING   = "#fbbf24"
DANGER    = "#f87171"
TEXT      = "#e2e8f0"
TEXT_DIM  = "#64748b"
BORDER    = "#2d2d4e"
FONT_MAIN = ("SF Pro Display", 13) if sys.platform == "darwin" else ("Segoe UI", 11)
FONT_BIG  = ("SF Pro Display", 22, "bold") if sys.platform == "darwin" else ("Segoe UI", 18, "bold")
FONT_MONO = ("SF Mono", 11) if sys.platform == "darwin" else ("Consolas", 10)

# ══════════════════════════════════════════════════════════════════════════════
#  HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def detect_platform():
    if sys.platform == "darwin":  return "macOS"
    if sys.platform == "win32":   return "Windows"
    return "Linux"

def find_jpackage():
    """Busca jpackage en el sistema."""
    jp = shutil.which("jpackage")
    if jp:
        return jp
    # rutas comunes
    candidates = [
        "/usr/local/opt/openjdk/bin/jpackage",
        "/Library/Java/JavaVirtualMachines/",
        "C:\\Program Files\\Java",
    ]
    for c in candidates:
        if os.path.isfile(c):
            return c
    return None

def get_safe_output_dir(preferred_dir):
    """Retorna carpeta con permisos de escritura garantizados."""
    import tempfile
    if preferred_dir and preferred_dir.strip():
        try:
            os.makedirs(preferred_dir, exist_ok=True)
            test = os.path.join(preferred_dir, ".write_test")
            with open(test, "w") as f2:
                f2.write("ok")
            os.remove(test)
            return preferred_dir
        except (PermissionError, OSError):
            pass
    return tempfile.mkdtemp(prefix="java_packager_")

def detect_main_class(jar_path):
    """Lee el MANIFEST.MF del JAR y extrae la clase principal."""
    import zipfile
    try:
        with zipfile.ZipFile(jar_path, "r") as z:
            # Leer MANIFEST.MF
            manifest = z.read("META-INF/MANIFEST.MF").decode("utf-8", errors="ignore")
            for line in manifest.splitlines():
                if line.startswith("Main-Class:"):
                    return line.split(":", 1)[1].strip()
    except Exception:
        pass
    return None

# ══════════════════════════════════════════════════════════════════════════════
#  WIDGET HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def flat_button(parent, text, command, color=ACCENT, width=18):
    b = tk.Button(parent, text=text, command=command,
                  bg=color, fg="#ffffff", font=FONT_MAIN,
                  relief="flat", bd=0, padx=14, pady=8,
                  cursor="hand2", width=width, activebackground=color,
                  activeforeground="#ffffff")
    b.bind("<Enter>", lambda e: b.config(bg=_lighten(color)))
    b.bind("<Leave>", lambda e: b.config(bg=color))
    return b

def _lighten(hex_color):
    r,g,b = int(hex_color[1:3],16), int(hex_color[3:5],16), int(hex_color[5:7],16)
    return f"#{min(r+30,255):02x}{min(g+30,255):02x}{min(b+30,255):02x}"

def labeled_entry(parent, label, var, row, browse_fn=None, hint=""):
    tk.Label(parent, text=label, bg=PANEL, fg=TEXT, font=FONT_MAIN,
             anchor="w").grid(row=row, column=0, sticky="w", padx=(0,10), pady=6)
    frame = tk.Frame(parent, bg=PANEL)
    frame.grid(row=row, column=1, sticky="ew", pady=6)
    e = tk.Entry(frame, textvariable=var, bg=BG, fg=TEXT, font=FONT_MAIN,
                 insertbackground=TEXT, relief="flat", bd=0,
                 highlightthickness=1, highlightcolor=ACCENT,
                 highlightbackground=BORDER)
    e.pack(side="left", fill="x", expand=True, ipady=6, ipadx=8)
    if browse_fn:
        flat_button(frame, "📂 Elegir", browse_fn, color="#2d2d4e", width=10).pack(side="left", padx=(6,0))
    if hint:
        tk.Label(parent, text=hint, bg=PANEL, fg=TEXT_DIM,
                 font=(FONT_MAIN[0], 9)).grid(row=row+1, column=1, sticky="w")

# ══════════════════════════════════════════════════════════════════════════════
#  VENTANA PRINCIPAL
# ══════════════════════════════════════════════════════════════════════════════

class JavaPackager(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Java Packager ✦")
        self.geometry("860x740")
        self.minsize(820, 680)
        self.configure(bg=BG)
        self.resizable(True, True)

        self.platform = detect_platform()
        self.jpackage_path = find_jpackage()

        # Variables del formulario
        self.v_jar       = tk.StringVar()
        self.v_main      = tk.StringVar()
        self.v_app_name  = tk.StringVar(value="MiApp")
        self.v_version   = tk.StringVar(value="1.0")
        self.v_out       = tk.StringVar()
        self.v_icon_png  = tk.StringVar()
        self.v_pkg_type  = tk.StringVar(value=self._default_type())
        self.v_jpackage  = tk.StringVar(value=self.jpackage_path or "")
        self.v_extra     = tk.StringVar()
        self.v_libs      = tk.StringVar()  # carpeta con librerías extra

        self._build_ui()

    def _default_type(self):
        return {"macOS":"dmg","Windows":"exe","Linux":"deb"}.get(self.platform,"exe")

    # ── UI ───────────────────────────────────────────────────────────────────

    def _build_ui(self):
        # ── Header ──────────────────────────────────────────────────────────
        hdr = tk.Frame(self, bg=PANEL, pady=18)
        hdr.pack(fill="x")
        tk.Label(hdr, text="☕  Java Packager", bg=PANEL, fg=TEXT,
                 font=FONT_BIG).pack(side="left", padx=24)
        plat_color = {"macOS":ACCENT2,"Windows":ACCENT,"Linux":SUCCESS}.get(self.platform, TEXT_DIM)
        tk.Label(hdr, text=f"  {self.platform}", bg=PANEL, fg=plat_color,
                 font=FONT_MAIN).pack(side="left")
        if not self.jpackage_path:
            tk.Label(hdr, text="⚠ jpackage no encontrado", bg=PANEL,
                     fg=WARNING, font=FONT_MAIN).pack(side="right", padx=24)

        # ── Notebook (tabs) ──────────────────────────────────────────────────
        style = ttk.Style(self)
        style.theme_use("default")
        style.configure("TNotebook",        background=BG, borderwidth=0)
        style.configure("TNotebook.Tab",    background=PANEL, foreground=TEXT_DIM,
                        padding=[16,8], font=FONT_MAIN, borderwidth=0)
        style.map("TNotebook.Tab",
                  background=[("selected", BG)],
                  foreground=[("selected", ACCENT)])

        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=0, pady=0)

        self.tab_config   = self._make_tab(nb, "  ⚙  Configuración  ")
        self.tab_icon     = self._make_tab(nb, "  🎨  Ícono  ")
        self.tab_advanced = self._make_tab(nb, "  🔧  Avanzado  ")
        self.tab_log      = self._make_tab(nb, "  📋  Consola  ")

        nb.add(self.tab_config,   text="  ⚙  Configuración  ")
        nb.add(self.tab_icon,     text="  🎨  Ícono  ")
        nb.add(self.tab_advanced, text="  🔧  Avanzado  ")
        nb.add(self.tab_log,      text="  📋  Consola  ")

        self._build_config_tab()
        self._build_icon_tab()
        self._build_advanced_tab()
        self._build_log_tab()

        # ── Footer / botón principal ─────────────────────────────────────────
        foot = tk.Frame(self, bg=PANEL, pady=14)
        foot.pack(fill="x", side="bottom")

        self.btn_pack = flat_button(foot, "🚀  Empaquetar Ahora",
                                    self._run_package, color=ACCENT, width=22)
        self.btn_pack.pack(side="right", padx=20)

        flat_button(foot, "🔍  Verificar todo",
                    self._verify, color="#2d2d4e", width=18).pack(side="right", padx=(0,8))

        self.lbl_status = tk.Label(foot, text="Listo.", bg=PANEL, fg=TEXT_DIM, font=FONT_MAIN)
        self.lbl_status.pack(side="left", padx=20)

    def _make_tab(self, nb, _):
        f = tk.Frame(nb, bg=BG, padx=30, pady=20)
        return f

    # ── Tab: Configuración ───────────────────────────────────────────────────

    def _build_config_tab(self):
        p = self.tab_config
        p.columnconfigure(1, weight=1)

        tk.Label(p, text="Información del proyecto", bg=BG,
                 fg=ACCENT, font=(FONT_MAIN[0], 11, "bold")).grid(
                 row=0, column=0, columnspan=2, sticky="w", pady=(0,12))

        labeled_entry(p, "Archivo JAR *", self.v_jar, 1,
                      lambda: self._browse_jar())
        labeled_entry(p, "Clase principal *", self.v_main, 3,
                      lambda: self._detect_main_class(),
                      hint="Ej: com.miempresa.Main  —  o pulsa 📂 para detectar automáticamente")
        labeled_entry(p, "Nombre de la app *", self.v_app_name, 5)
        labeled_entry(p, "Versión",            self.v_version,  7)
        labeled_entry(p, "Carpeta de salida",  self.v_out,      9,
                      lambda: self._browse_dir(self.v_out))

        labeled_entry(p, "Librerías (lib/)", self.v_libs, 11,
                      lambda: self._browse_dir(self.v_libs),
                      hint="Carpeta con los .jar de dependencias (lib, Libreriasxd, etc.)")

        tk.Label(p, text="Tipo de paquete", bg=BG, fg=TEXT,
                 font=FONT_MAIN, anchor="w").grid(
                 row=13, column=0, sticky="w", pady=6)

        types_frame = tk.Frame(p, bg=BG)
        types_frame.grid(row=13, column=1, sticky="w", pady=6)

        options = {
            "macOS":   [("DMG","dmg"),("PKG","pkg"),("App image","app-image")],
            "Windows": [("EXE","exe"),("MSI","msi"),("App image","app-image")],
            "Linux":   [("DEB","deb"),("RPM","rpm"),("App image","app-image")],
        }.get(self.platform, [("EXE","exe")])

        for label, val in options:
            tk.Radiobutton(types_frame, text=label, variable=self.v_pkg_type,
                           value=val, bg=BG, fg=TEXT, selectcolor=PANEL,
                           activebackground=BG, activeforeground=ACCENT,
                           font=FONT_MAIN).pack(side="left", padx=(0,16))

    # ── Tab: Ícono ───────────────────────────────────────────────────────────

    def _build_icon_tab(self):
        p = self.tab_icon
        p.columnconfigure(1, weight=1)

        FMT = {
            "macOS":   (".icns", "macOS",   "Archivo .icns requerido",  "#a78bfa"),
            "Windows": (".ico",  "Windows", "Archivo .ico requerido",   "#4f8ef7"),
            "Linux":   (".png",  "Linux",   "Archivo .png requerido",   "#34d399"),
        }.get(self.platform, (".png", "", "Archivo de ícono", "#64748b"))

        self._icon_ext  = FMT[0]
        self._icon_filt = [(f"Icono {FMT[0]}", f"*{FMT[0]}")]

        tk.Label(p, text="Ícono de la aplicación", bg=BG,
                 fg="#4f8ef7", font=(FONT_MAIN[0], 11, "bold")).grid(
                 row=0, column=0, columnspan=2, sticky="w", pady=(0,8))

        card = tk.Frame(p, bg="#1a1a2e", padx=16, pady=14)
        card.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0,20))
        tk.Label(card, text=f"🖥  {FMT[1]}", bg="#1a1a2e", fg=FMT[3],
                 font=(FONT_MAIN[0], 13, "bold")).pack(anchor="w")
        tk.Label(card, text=f"Formato requerido: {FMT[0]}",
                 bg="#1a1a2e", fg="#e2e8f0", font=FONT_MAIN).pack(anchor="w", pady=(4,2))
        tk.Label(card, text=FMT[2],
                 bg="#1a1a2e", fg="#64748b", font=FONT_MAIN).pack(anchor="w")

        labeled_entry(p, f"Archivo {FMT[0]}", self.v_icon_png, 2,
                      lambda: self._browse_icon())

        tip = tk.Frame(p, bg="#0d1f0d", padx=14, pady=12)
        tip.grid(row=4, column=0, columnspan=2, sticky="ew", pady=16)
        tk.Label(tip, text="💡  ¿Cómo obtener el ícono?",
                 bg="#0d1f0d", fg="#34d399",
                 font=(FONT_MAIN[0], 11, "bold")).pack(anchor="w")
        tip_txt = {
            "macOS":   "Usa Image2icon (App Store) o iconvert.app para generar un .icns desde tu logo.",
            "Windows": "Usa icoconvert.com o convertico.com para crear un .ico desde tu imagen.",
            "Linux":   "Cualquier PNG de 256×256 o mayor funciona directamente.",
        }.get(self.platform, "")
        tk.Label(tip, text=tip_txt, bg="#0d1f0d", fg="#64748b",
                 font=FONT_MAIN, wraplength=500, justify="left").pack(anchor="w", pady=(4,0))

        self.lbl_icon_result = tk.Label(p, text="", bg=BG, fg="#34d399", font=FONT_MAIN)
        self.lbl_icon_result.grid(row=5, column=0, columnspan=2, sticky="w")

    # ── Tab: Avanzado ────────────────────────────────────────────────────────

    def _build_advanced_tab(self):
        p = self.tab_advanced
        p.columnconfigure(1, weight=1)

        tk.Label(p, text="Configuración avanzada", bg=BG,
                 fg=ACCENT, font=(FONT_MAIN[0], 11, "bold")).grid(
                 row=0, column=0, columnspan=2, sticky="w", pady=(0,12))

        labeled_entry(p, "Ruta de jpackage", self.v_jpackage, 1,
                      lambda: self._browse_file(self.v_jpackage, [("Ejecutable","*")]),
                      hint="Déjalo vacío para usar el del PATH")

        labeled_entry(p, "Args extra", self.v_extra, 3,
                      hint="Ej: --win-shortcut --win-menu")

        # preview del comando
        tk.Label(p, text="Vista previa del comando", bg=BG,
                 fg=TEXT_DIM, font=FONT_MAIN).grid(
                 row=5, column=0, columnspan=2, sticky="w", pady=(20,4))

        self.txt_preview = tk.Text(p, bg=PANEL, fg=TEXT, font=FONT_MONO,
                                   height=7, relief="flat", bd=0,
                                   highlightthickness=1,
                                   highlightbackground=BORDER, wrap="word",
                                   state="disabled")
        self.txt_preview.grid(row=6, column=0, columnspan=2, sticky="ew")

        flat_button(p, "🔄  Actualizar vista previa",
                    self._update_preview, color="#2d2d4e", width=22).grid(
                    row=7, column=0, sticky="w", pady=10)

    # ── Tab: Consola ─────────────────────────────────────────────────────────

    def _build_log_tab(self):
        p = self.tab_log

        hdr = tk.Frame(p, bg=BG)
        hdr.pack(fill="x", pady=(0,8))
        tk.Label(hdr, text="Salida del proceso", bg=BG, fg=ACCENT,
                 font=(FONT_MAIN[0], 11, "bold")).pack(side="left")
        flat_button(hdr, "🗑  Limpiar", self._clear_log,
                    color="#2d2d4e", width=10).pack(side="right")

        self.txt_log = tk.Text(p, bg="#050510", fg=SUCCESS, font=FONT_MONO,
                               relief="flat", bd=0,
                               highlightthickness=1, highlightbackground=BORDER,
                               wrap="word", state="disabled")
        scroll = tk.Scrollbar(p, command=self.txt_log.yview, bg=BG)
        self.txt_log.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.txt_log.pack(fill="both", expand=True)

        self.progress = ttk.Progressbar(p, mode="indeterminate")
        self.progress.pack(fill="x", pady=(8,0))

    # ── Lógica de archivos ───────────────────────────────────────────────────

    def _browse_jar(self):
        """Abre el JAR y detecta automáticamente la clase principal."""
        path = filedialog.askopenfilename(
            title="Selecciona el archivo JAR",
            filetypes=[("JAR", "*.jar"), ("Todos", "*.*")]
        )
        if not path:
            return
        self.v_jar.set(path)

        # 1. Detectar clase principal automáticamente
        main = detect_main_class(path)
        if main:
            self.v_main.set(main)

        # 2. Detectar carpeta de librerías automáticamente
        jar_dir = os.path.dirname(path)
        libs_found = []
        for candidate in ["lib", "libs", "Libreriasxd", "libraries", "dependencies"]:
            candidate_path = os.path.join(jar_dir, candidate)
            if os.path.isdir(candidate_path):
                # Verificar que tenga JARs dentro
                jars = [f for f in os.listdir(candidate_path) if f.endswith(".jar")]
                if jars:
                    libs_found.append((candidate_path, len(jars)))

        if libs_found:
            # Usar la que tenga más JARs
            best = max(libs_found, key=lambda x: x[1])
            self.v_libs.set(best[0])
            libs_msg = f"📚  Libs: {os.path.basename(best[0])} ({best[1]} JARs)"
        else:
            libs_msg = "⚠  No se detectó carpeta de librerías"

        # Mostrar resumen de lo detectado
        if main and libs_found:
            self._set_status(f"✅  Clase y librerías detectadas automáticamente", SUCCESS)
        elif main:
            self._set_status(f"✅  Clase detectada  |  {libs_msg}", WARNING)
        elif libs_found:
            self._set_status(f"⚠  Clase no detectada  |  {libs_msg}", WARNING)
        else:
            self._set_status("⚠  No se detectó clase ni librerías, ingrésalas manualmente", WARNING)

    def _detect_main_class(self):
        """Botón: detectar clase principal del JAR seleccionado."""
        jar = self.v_jar.get().strip()
        if not jar:
            messagebox.showwarning("Falta el JAR", "Selecciona primero el archivo JAR.")
            return
        if not os.path.isfile(jar):
            messagebox.showwarning("JAR no encontrado", f"No existe el archivo:\n{jar}")
            return
        main = detect_main_class(jar)
        if main:
            self.v_main.set(main)
            self._set_status(f"✅  Clase detectada: {main}", SUCCESS)
            messagebox.showinfo("✅  Clase detectada", f"Clase principal encontrada:\n\n{main}")
        else:
            messagebox.showwarning(
                "No detectada",
                "No se encontró Main-Class en el MANIFEST.MF\n\n"
                "Ingresa la clase manualmente.\n"
                "Tip: en NetBeans ve a\n"
                "Click derecho en proyecto → Properties → Run → Main Class"
            )

    def _browse_file(self, var, types):
        path = filedialog.askopenfilename(filetypes=types)
        if path:
            var.set(path)

    def _browse_dir(self, var):
        # askdirectory activa el panel nativo de macOS que solicita permisos
        path = filedialog.askdirectory(title="Elige la carpeta de salida")
        if not path:
            return
        try:
            os.makedirs(path, exist_ok=True)
            # Test de escritura para detectar bloqueos de permisos
            test_file = os.path.join(path, ".permiso_test")
            with open(test_file, "w") as f:
                f.write("ok")
            os.remove(test_file)
            var.set(path)
        except PermissionError:
            import tkinter.messagebox as mb
            mb.showerror(
                "Sin permisos de escritura",
                f"macOS bloqueó el acceso a:\n{path}\n\n"
                "Como solucionarlo:\n"
                "Ajustes del Sistema → Privacidad y Seguridad\n"
                "→ Archivos y Carpetas → activa Terminal o VS Code\n\n"
                "O elige otra carpeta como Escritorio o Documentos."
            )
        except OSError as e:
            import tkinter.messagebox as mb
            mb.showerror("Error de carpeta", str(e))

    # ── Conversión de ícono ──────────────────────────────────────────────────

    def _browse_icon(self):
        """Abre diálogo filtrando solo el formato correcto para la plataforma."""
        ext  = getattr(self, "_icon_ext",  ".icns")
        filt = getattr(self, "_icon_filt", [(f"Icono", f"*{ext}")])
        path = filedialog.askopenfilename(
            title=f"Selecciona el icono de la app ({ext})",
            filetypes=filt + [("Todos los archivos", "*.*")]
        )
        if not path:
            return
        if not path.lower().endswith(ext):
            messagebox.showwarning(
                "Formato incorrecto",
                f"En {self.platform} el icono debe ser {ext}\n\n"
                f"Seleccionaste: {os.path.basename(path)}"
            )
            return
        self.v_icon_png.set(path)
        self.lbl_icon_result.config(text=f"✅  {os.path.basename(path)}", fg="#34d399")

    def _get_icon_path(self):
        """Retorna la ruta del ícono validada, o None."""
        path = self.v_icon_png.get().strip()
        if not path:
            return None
        ext = getattr(self, "_icon_ext", "")
        if not os.path.isfile(path):
            self._log(f"⚠  Ícono no encontrado: {path}\n", "#fbbf24")
            return None
        if ext and not path.lower().endswith(ext):
            self._log(f"⚠  Ícono ignorado (se esperaba {ext})\n", "#fbbf24")
            return None
        return path

    # ── Preview del comando ───────────────────────────────────────────────────

    def _build_command(self, icon_path=None):
        jp = self.v_jpackage.get().strip() or "jpackage"
        jar  = self.v_jar.get().strip()
        name = self.v_app_name.get().strip() or "MiApp"
        main = self.v_main.get().strip()
        ver  = self.v_version.get().strip() or "1.0"
        out  = self.v_out.get().strip() or "."
        typ  = self.v_pkg_type.get()
        extra = self.v_extra.get().strip()

        cmd = [jp,
               "--input",    os.path.dirname(jar) or ".",
               "--main-jar", os.path.basename(jar),
               "--name",     name,
               "--app-version", ver,
               "--dest",     out,
               "--type",     typ]
        if main:
            cmd += ["--main-class", main]
        if icon_path:
            cmd += ["--icon", icon_path]
        if extra:
            cmd += extra.split()
        return cmd

    def _update_preview(self):
        cmd = self._build_command(icon_path="<ícono convertido>")
        text = " \\\n  ".join(cmd)
        self.txt_preview.config(state="normal")
        self.txt_preview.delete("1.0", "end")
        self.txt_preview.insert("end", text)
        self.txt_preview.config(state="disabled")

    # ── Verificar ────────────────────────────────────────────────────────────

    def _verify(self):
        errors = []
        if not self.v_jar.get().strip():
            errors.append("• Falta el archivo JAR")
        elif not os.path.isfile(self.v_jar.get().strip()):
            errors.append("• El archivo JAR no existe")
        if not self.v_main.get().strip():
            errors.append("• Falta la clase principal")
        if not shutil.which("jpackage") and not self.v_jpackage.get().strip():
            errors.append("• jpackage no encontrado en el PATH")

        if errors:
            messagebox.showerror("Verificación fallida",
                                 "Corrige los siguientes campos:\n\n" + "\n".join(errors))
        else:
            messagebox.showinfo("✅ Todo listo",
                                "La configuración parece correcta.\n¡Puedes empaquetar!")

    # ── Log ──────────────────────────────────────────────────────────────────

    def _log(self, msg, color=None):
        self.txt_log.config(state="normal")
        tag = f"c_{color}" if color else "default"
        self.txt_log.tag_config(tag, foreground=color or TEXT)
        self.txt_log.insert("end", msg, tag)
        self.txt_log.see("end")
        self.txt_log.config(state="disabled")

    def _clear_log(self):
        self.txt_log.config(state="normal")
        self.txt_log.delete("1.0", "end")
        self.txt_log.config(state="disabled")

    def _set_status(self, msg, color=TEXT_DIM):
        self.lbl_status.config(text=msg, fg=color)

    # ── Empaquetar ───────────────────────────────────────────────────────────

    def _run_package(self):
        # validación rápida
        if not self.v_jar.get().strip():
            messagebox.showwarning("Falta JAR", "Selecciona el archivo JAR primero.")
            return
        if not self.v_main.get().strip():
            messagebox.showwarning("Falta clase principal", "Ingresa la clase principal.")
            return

        self.btn_pack.config(state="disabled")
        self._set_status("Empaquetando...", ACCENT)
        self._clear_log()
        self.progress.start(12)

        # Cambiar a la tab de consola
        for i, tab in enumerate([self.tab_config, self.tab_icon,
                                  self.tab_advanced, self.tab_log]):
            if tab == self.tab_log:
                self.children['!notebook'].select(i)
                break

        threading.Thread(target=self._package_thread, daemon=True).start()

    def _package_thread(self):
        try:
            icon_path = self._get_icon_path()
            if icon_path:
                self._log(f"🎨  Ícono: {os.path.basename(icon_path)}\n", TEXT_DIM)

            # Copiar librerías al directorio input si se especificaron
            jar_dir = os.path.dirname(self.v_jar.get().strip())
            libs_dir = self.v_libs.get().strip()
            copied_libs = []
            if libs_dir and os.path.isdir(libs_dir):
                self._log(f"📚  Copiando librerías desde: {libs_dir}\n", TEXT_DIM)
                for f in os.listdir(libs_dir):
                    if f.endswith(".jar"):
                        src = os.path.join(libs_dir, f)
                        dst = os.path.join(jar_dir, f)
                        if not os.path.exists(dst):
                            shutil.copy2(src, dst)
                            copied_libs.append(dst)
                            self._log(f"   + {f}\n", TEXT_DIM)
                self._log(f"✅  {len(copied_libs)} librerías copiadas\n", SUCCESS)

            cmd = self._build_command(icon_path)
            self._log("📦  Ejecutando jpackage...\n\n", TEXT_DIM)
            self._log("  " + " \\\n  ".join(cmd) + "\n\n", TEXT_DIM)

            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, text=True)
            for line in proc.stdout:
                self._log(line)
            proc.wait()

            # Limpiar librerías temporales copiadas
            for tmp_lib in copied_libs:
                try:
                    os.remove(tmp_lib)
                except:
                    pass

            if proc.returncode == 0:
                self._log("\n✅  ¡Empaquetado exitoso!\n", SUCCESS)
                self._set_status("✅  ¡Listo!", SUCCESS)
                out = self.v_out.get().strip() or "."
                messagebox.showinfo("¡Éxito!",
                                    f"App empaquetada en:\n{out}")
            else:
                self._log(f"\n❌  Error (código {proc.returncode})\n", DANGER)
                self._set_status("❌  Error al empaquetar", DANGER)

        except FileNotFoundError:
            self._log("❌  jpackage no encontrado. Verifica tu JDK (17+).\n", DANGER)
            self._set_status("❌  jpackage no encontrado", DANGER)
        except Exception as ex:
            self._log(f"❌  {ex}\n", DANGER)
            self._set_status("❌  Error inesperado", DANGER)
        finally:
            self.progress.stop()
            self.btn_pack.config(state="normal")


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    app = JavaPackager()
    app.mainloop()