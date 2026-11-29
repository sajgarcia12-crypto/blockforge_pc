"""Panel de inicio de BlockForge Studio PC."""
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path
from datetime import datetime

FONDO = "#111326"
PANEL = "#191b35"
PANEL_CLARO = "#222344"
BORDE = "#34345f"
TEXTO = "#f4f1ff"
SUAVE = "#a8a5c9"
MORADO = "#8128e8"
AZUL = "#1676e8"
VERDE = "#20ad67"
AMARILLO = "#ffc21c"


class PanelInicio(tk.Toplevel):
    """Inicio visual; los proyectos mostrados proceden de carpetas reales."""

    def __init__(self, parent, proyectos, al_crear, al_abrir, al_abrir_ruta, al_cerrar):
        super().__init__(parent)
        self.parent = parent
        self.proyectos = proyectos
        self.al_crear = al_crear
        self.al_abrir = al_abrir
        self.al_abrir_ruta = al_abrir_ruta
        self.al_cerrar = al_cerrar
        self.title("BlockForge Studio · Inicio")
        self.geometry("1510x900")
        self.minsize(1120, 720)
        self.configure(bg=FONDO)
        self.protocol("WM_DELETE_WINDOW", self._cerrar)
        self._construir()

    def _cerrar(self):
        self.destroy()
        self.al_cerrar()

    def _boton(self, padre, texto, accion, color=PANEL_CLARO, ancho=None):
        return tk.Button(
            padre, text=texto, command=accion, bg=color, fg=TEXTO,
            activebackground="#393765", activeforeground="white",
            relief="flat", bd=0, cursor="hand2", font=("Segoe UI", 10, "bold"),
            padx=12, pady=9, width=ancho
        )

    def _construir(self):
        base = tk.Frame(self, bg=FONDO)
        base.pack(fill="both", expand=True)
        base.grid_rowconfigure(0, weight=1)
        base.grid_columnconfigure(1, weight=1)

        lateral = tk.Frame(base, bg="#17182f", width=220)
        lateral.grid(row=0, column=0, sticky="ns")
        lateral.grid_propagate(False)
        marca = tk.Frame(lateral, bg="#17182f")
        marca.pack(fill="x", padx=17, pady=(22, 24))
        tk.Label(marca, text="◆", fg="#9b4dff", bg="#17182f",
                 font=("Segoe UI Symbol", 34, "bold")).pack(side="left")
        tk.Label(marca, text="BlockForge\nStudio", fg=TEXTO, bg="#17182f",
                 justify="left", font=("Segoe UI", 18, "bold")).pack(side="left", padx=7)
        tk.Label(lateral, text="Crea · Programa · Juega", bg="#17182f",
                 fg=SUAVE, font=("Segoe UI", 9)).pack(anchor="w", padx=19, pady=(0, 24))

        for nombre, icono, accion, activo in [
            ("Inicio", "⌂", self._inicio, True),
            ("Mis Proyectos", "▰", self._mis_proyectos, False),
            ("Nuevo Proyecto", "+", self.al_crear, False),
            ("Plantillas", "▧", lambda: self._aviso("Plantillas", "La galería de plantillas se añadirá aquí."), False),
            ("Tienda de Recursos", "🛒", lambda: self._aviso("Tienda de recursos", "La tienda de recursos estará disponible en una próxima etapa."), False),
            ("Configuración", "⚙", lambda: self._aviso("Configuración", "Las preferencias del programa se configurarán aquí."), False),
            ("Acerca de", "ⓘ", lambda: self._aviso("BlockForge Studio", "Editor de juegos 2D con Grafisript."), False),
        ]:
            color = MORADO if activo else "#17182f"
            b = tk.Button(lateral, text=f"  {icono}    {nombre}", command=accion,
                          anchor="w", bg=color, fg=TEXTO, activebackground="#393765",
                          activeforeground="white", relief="flat", bd=0,
                          font=("Segoe UI", 10, "bold" if activo else "normal"),
                          padx=12, pady=13, cursor="hand2")
            b.pack(fill="x", padx=5, pady=2)

        pro = tk.Frame(lateral, bg="#24213a", highlightbackground=AMARILLO,
                       highlightthickness=1)
        pro.pack(side="bottom", fill="x", padx=14, pady=16)
        tk.Label(pro, text="✦  TU ESPACIO CREATIVO", bg="#24213a", fg=AMARILLO,
                 font=("Segoe UI", 10, "bold")).pack(pady=(13, 5))
        tk.Label(pro, text="Crea mundos, personajes\ny juegos a tu manera.",
                 bg="#24213a", fg=TEXTO, justify="center",
                 font=("Segoe UI", 9)).pack(pady=4)
        self._boton(pro, "Ver herramientas", lambda: self._aviso(
            "Herramientas", "Todas las herramientas principales están en el editor."),
            color="#e6a900").pack(fill="x", padx=12, pady=12)

        principal = tk.Frame(base, bg=FONDO)
        principal.grid(row=0, column=1, sticky="nsew")
        principal.grid_columnconfigure(0, weight=1)
        principal.grid_rowconfigure(1, weight=1)

        cabecera = tk.Canvas(principal, height=190, bg="#2779d9",
                             highlightthickness=0)
        cabecera.grid(row=0, column=0, sticky="ew")
        cabecera.bind("<Configure>", self._dibujar_paisaje)
        self.cabecera = cabecera
        self._dibujar_paisaje()

        contenido = tk.Frame(principal, bg=FONDO)
        contenido.grid(row=1, column=0, sticky="nsew", padx=15, pady=12)
        contenido.grid_columnconfigure(0, weight=1)
        contenido.grid_columnconfigure(1, minsize=290)
        contenido.grid_rowconfigure(1, weight=1)

        acciones = tk.Frame(contenido, bg=FONDO)
        acciones.grid(row=0, column=0, sticky="ew", pady=(0, 13))
        for columna in range(3):
            acciones.grid_columnconfigure(columna, weight=1)
        self._tarjeta_accion(acciones, 0, "▤", "Nuevo\nProyecto",
                             "Empieza desde cero", self.al_crear, MORADO)
        self._tarjeta_accion(acciones, 1, "📂", "Abrir\nProyecto",
                             "Continúa tu juego", self.al_abrir, AZUL)
        self._tarjeta_accion(acciones, 2, "✚", "Explorar\nPlantillas",
                             "Usa un modelo listo",
                             lambda: self._aviso("Plantillas", "La galería de plantillas se añadirá aquí."),
                             VERDE)

        proyectos = tk.Frame(contenido, bg=PANEL, highlightbackground=BORDE,
                             highlightthickness=1)
        proyectos.grid(row=1, column=0, sticky="nsew", padx=(0, 12))
        proyectos.grid_columnconfigure((0, 1, 2, 3), weight=1)
        titulo = tk.Frame(proyectos, bg=PANEL)
        titulo.grid(row=0, column=0, columnspan=4, sticky="ew", padx=14, pady=12)
        tk.Label(titulo, text="📁  Tus Proyectos", bg=PANEL, fg=TEXTO,
                 font=("Segoe UI", 15, "bold")).pack(side="left")
        tk.Button(titulo, text="Ver todos  →", command=self._mis_proyectos,
                  bg=PANEL, fg="#b56aff", activebackground=PANEL,
                  relief="flat", font=("Segoe UI", 10, "bold")).pack(side="right")
        self.lista_proyectos = tk.Frame(proyectos, bg=PANEL)
        self.lista_proyectos.grid(row=1, column=0, columnspan=4, sticky="nsew",
                                  padx=10, pady=(0, 12))
        self._dibujar_proyectos()

        inferior = tk.Frame(contenido, bg=FONDO)
        inferior.grid(row=2, column=0, sticky="ew", pady=(12, 0))
        for columna in range(3):
            inferior.grid_columnconfigure(columna, weight=1)
        self._panel_inferior(inferior, 0, "▥  Estadísticas", self._estadisticas())
        self._panel_inferior(inferior, 1, "💡  Consejo del día",
                             "Organiza tus objetos por escenas y usa nombres claros en Grafisript.")
        self._panel_inferior(inferior, 2, "●  Estado del motor",
                             "BlockForge Studio está listo para abrir un proyecto.")

        derecha = tk.Frame(contenido, bg=FONDO)
        derecha.grid(row=0, column=1, rowspan=3, sticky="nsew")
        self._panel_derecho(derecha, "📣  Novedades", [
            ("Editor 2D", "Diseña y organiza tus escenas"),
            ("Grafisript", "Programa en español"),
            ("Física 2D", "Gravedad y colisiones"),
            ("Sprites", "Dibuja fotograma a fotograma"),
            ("Cámara", "Configura el mundo y el seguimiento"),
        ])
        self._panel_derecho(derecha, "⚡  Enlaces rápidos", [
            ("Guía de inicio", "Cómo crear tu primer proyecto"),
            ("Grafisript", "Conoce el lenguaje de programación"),
            ("Editor de sprites", "Crea tus personajes"),
            ("Informar de un error", "Ayuda a mejorar BlockForge"),
        ], enlaces=True)

        pie = tk.Frame(principal, bg="#101225", height=30)
        pie.grid(row=2, column=0, sticky="ew")
        tk.Label(pie, text="●  Listo     |     BlockForge Studio PC",
                 bg="#101225", fg="#aaa8ce", font=("Segoe UI", 9)).pack(side="left", padx=14, pady=6)
        tk.Label(pie, text="¡Construye mundos increíbles!  ♥",
                 bg="#101225", fg="#a64dff", font=("Segoe UI", 9, "bold")).pack(side="right", padx=14)

    def _dibujar_paisaje(self, evento=None):
        c = self.cabecera
        c.delete("all")
        w = max(c.winfo_width(), 900)
        h = max(c.winfo_height(), 190)
        c.create_rectangle(0, 0, w, h, fill="#2779d9", outline="")
        # Nubes pixeladas y sol.
        for x, y in [(80, 25), (330, 8), (w-470, 30), (w-210, 15)]:
            for dx, dy, ww, hh in [(0, 12, 62, 18), (18, 0, 72, 25), (55, 10, 55, 18)]:
                c.create_rectangle(x+dx, y+dy, x+dx+ww, y+dy+hh, fill="#b8dcff", outline="")
        c.create_rectangle(w*.62, 24, w*.62+48, 72, fill="#ffe66d", outline="")
        c.create_rectangle(w*.62+8, 16, w*.62+40, 80, fill="#fff4a3", outline="")
        # Montañas lejanas.
        c.create_polygon(0, 155, 110, 75, 220, 155, 340, 60, 475, 155,
                         fill="#477fc7", outline="")
        c.create_polygon(w-430, 155, w-330, 60, w-210, 155,
                         fill="#477fc7", outline="")
        # Islas flotantes y castillo.
        cx = w*.72
        c.create_rectangle(cx-72, 94, cx+72, 113, fill="#58b94c", outline="")
        c.create_polygon(cx-72, 113, cx+72, 113, cx+38, 157, cx-38, 157,
                         fill="#79502e", outline="")
        c.create_rectangle(cx-35, 48, cx+34, 98, fill="#8b8bc4", outline="#4c477b")
        for tx in [cx-28, cx+12]:
            c.create_rectangle(tx, 31, tx+19, 98, fill="#a7a3db", outline="")
            c.create_polygon(tx-4, 31, tx+9, 10, tx+23, 31, fill="#5d4d9b", outline="")
        c.create_rectangle(cx-9, 68, cx+8, 98, fill="#42335f", outline="")
        # Árboles en los bordes.
        for tx in [w*.16, w*.88]:
            c.create_rectangle(tx, 95, tx+15, 180, fill="#80502c", outline="")
            for ox, oy, color in [(-28, 76, "#39a83d"), (0, 55, "#55c747"), (22, 78, "#318e38")]:
                c.create_rectangle(tx+ox, oy, tx+ox+44, oy+43, fill=color, outline="")
                c.create_rectangle(tx+ox+8, oy+8, tx+ox+20, oy+19, fill="#76dc54", outline="")
        c.create_rectangle(0, h-10, w, h, fill="#328f4b", outline="")
        c.create_text(28, 18, text="BLOCKFORGE STUDIO", anchor="nw",
                      fill="#ffffff", font=("Segoe UI", 17, "bold"))
        c.create_text(w*.50, 103, text="¡Da vida a tus ideas!",
                      fill="white", font=("Segoe UI", 22, "bold"))
        c.create_text(w*.50, 137, text="Tu motor de juegos 2D favorito",
                      fill="#f1f2ff", font=("Segoe UI", 13, "bold"))

    def _tarjeta_accion(self, padre, columna, icono, titulo, subtitulo, accion, color):
        tarjeta = tk.Frame(padre, bg=color, height=104, cursor="hand2")
        tarjeta.grid(row=0, column=columna, sticky="ew", padx=5)
        tarjeta.grid_propagate(False)
        tk.Label(tarjeta, text=icono, bg=color, fg="white",
                 font=("Segoe UI Symbol", 27, "bold")).pack(side="left", padx=17)
        textos = tk.Frame(tarjeta, bg=color)
        textos.pack(side="left", fill="both", expand=True, pady=13)
        tk.Label(textos, text=titulo, bg=color, fg="white",
                 justify="left", font=("Segoe UI", 14, "bold")).pack(anchor="w")
        tk.Label(textos, text=subtitulo, bg=color, fg="#f0eaff",
                 font=("Segoe UI", 9)).pack(anchor="w", pady=(3, 0))
        tarjeta.bind("<Button-1>", lambda _e: accion())
        for hijo in tarjeta.winfo_children():
            hijo.bind("<Button-1>", lambda _e: accion())

    def _dibujar_proyectos(self):
        for hijo in self.lista_proyectos.winfo_children():
            hijo.destroy()
        if not self.proyectos:
            vacio = tk.Frame(self.lista_proyectos, bg=PANEL, height=210)
            vacio.grid(row=0, column=0, columnspan=4, sticky="ew", padx=5)
            vacio.grid_propagate(False)
            tk.Label(vacio, text="Todavía no tienes proyectos recientes",
                     bg=PANEL, fg=TEXTO, font=("Segoe UI", 13, "bold")).pack(pady=(48, 7))
            tk.Label(vacio, text="Crea tu primer juego o abre una carpeta de proyecto existente.",
                     bg=PANEL, fg=SUAVE, font=("Segoe UI", 10)).pack()
            self._boton(vacio, "+ Crear mi primer proyecto", self.al_crear,
                        color=MORADO).pack(pady=12)
            return
        for columna, ruta in enumerate(self.proyectos[:4]):
            tarjeta = tk.Frame(self.lista_proyectos, bg="#20213e",
                               highlightbackground="#484879", highlightthickness=1)
            tarjeta.grid(row=0, column=columna, sticky="nsew", padx=5)
            tarjeta.grid_columnconfigure(0, weight=1)
            mini = tk.Canvas(tarjeta, height=112, bg="#3187d9", highlightthickness=0)
            mini.grid(row=0, column=0, sticky="ew")
            self._miniatura(mini, columna)
            nombre = Path(ruta).name or str(ruta)
            tk.Label(tarjeta, text=nombre, bg="#20213e", fg="white",
                     anchor="w", font=("Segoe UI", 10, "bold")).grid(
                         row=1, column=0, sticky="ew", padx=8, pady=(8, 2))
            try:
                fecha = datetime.fromtimestamp(Path(ruta).stat().st_mtime).strftime("%d/%m/%Y · %H:%M")
            except OSError:
                fecha = "Carpeta no disponible"
            tk.Label(tarjeta, text=f"Última modificación: {fecha}",
                     bg="#20213e", fg=SUAVE, anchor="w",
                     font=("Segoe UI", 8)).grid(row=2, column=0, sticky="ew", padx=8)
            pie = tk.Frame(tarjeta, bg="#20213e")
            pie.grid(row=3, column=0, sticky="ew", padx=8, pady=7)
            self._boton(pie, "▶ Abrir", lambda p=ruta: self.al_abrir_ruta(p),
                        color=MORADO).pack(side="left")
            self._boton(pie, "⋮", lambda p=ruta: self._opciones_proyecto(p),
                        color="#20213e").pack(side="right")

    def _miniatura(self, c, indice):
        c.bind("<Configure>", lambda e: self._dibujar_miniatura(c, indice))
        self._dibujar_miniatura(c, indice)

    def _dibujar_miniatura(self, c, indice):
        c.delete("all")
        w = max(c.winfo_width(), 180)
        c.create_rectangle(0, 75, w, 112, fill="#75482c", outline="")
        c.create_rectangle(0, 70, w, 80, fill="#55b84b", outline="")
        if indice % 4 == 0:
            c.create_rectangle(35, 35, 53, 75, fill="#80502c", outline="")
            c.create_rectangle(18, 15, 70, 57, fill="#43b83d", outline="")
            c.create_rectangle(w*.62, 40, w*.62+14, 70, fill="#f4ba25", outline="")
        elif indice % 4 == 1:
            c.create_polygon(w*.45, 28, w*.35, 80, w*.55, 80, fill="#e7e8f5", outline="")
            c.create_rectangle(w*.47, 65, w*.53, 92, fill="#ff6538", outline="")
            for x in [25, w-38]:
                c.create_oval(x, 17, x+23, 40, fill="#7972bc", outline="")
        elif indice % 4 == 2:
            c.create_oval(w*.38, 22, w*.63, 77, fill="#f5a64d", outline="#4b3440", width=3)
            c.create_oval(w*.44, 38, w*.48, 43, fill="#222222", outline="")
            c.create_oval(w*.54, 38, w*.58, 43, fill="#222222", outline="")
        else:
            for x in [w*.22, w*.65]:
                c.create_rectangle(x, 33, x+15, 74, fill="#80502c", outline="")
                c.create_rectangle(x-16, 15, x+31, 55, fill="#43b83d", outline="")

    def _opciones_proyecto(self, ruta):
        menu = tk.Menu(self, tearoff=0)
        menu.add_command(label="Abrir proyecto", command=lambda: self.al_abrir_ruta(ruta))
        menu.add_command(label="Mostrar carpeta", command=lambda: self._aviso(
            "Carpeta del proyecto", str(ruta)))
        menu.tk_popup(self.winfo_pointerx(), self.winfo_pointery())

    def _panel_inferior(self, padre, columna, titulo, texto):
        caja = tk.Frame(padre, bg=PANEL, highlightbackground=BORDE, highlightthickness=1)
        caja.grid(row=0, column=columna, sticky="nsew", padx=5)
        tk.Label(caja, text=titulo, bg=PANEL, fg=TEXTO,
                 font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=12, pady=(11, 7))
        tk.Label(caja, text=texto, bg=PANEL, fg=SUAVE, justify="left",
                 wraplength=220, font=("Segoe UI", 9)).pack(anchor="w", padx=12, pady=(0, 12))

    def _panel_derecho(self, padre, titulo, filas, enlaces=False):
        caja = tk.Frame(padre, bg=PANEL, highlightbackground=BORDE, highlightthickness=1)
        caja.pack(fill="x", pady=(0, 12))
        tk.Label(caja, text=titulo, bg=PANEL, fg=TEXTO,
                 font=("Segoe UI", 13, "bold")).pack(anchor="w", padx=13, pady=12)
        for nombre, detalle in filas:
            boton = tk.Button(caja, text=f"  {'◆' if enlaces else '★'}  {nombre}\n       {detalle}",
                              command=lambda n=nombre, d=detalle: self._aviso(n, d),
                              anchor="w", bg=PANEL, fg=TEXTO, activebackground=PANEL_CLARO,
                              activeforeground="white", relief="flat",
                              font=("Segoe UI", 9), padx=8, pady=5)
            boton.pack(fill="x", padx=5)

    def _estadisticas(self):
        return f"Proyectos recientes: {len(self.proyectos)}\nEscenas y recursos: disponibles al abrir un proyecto."

    def _inicio(self):
        self.proyectos = [p for p in self.proyectos if Path(p).is_dir()]
        self._dibujar_proyectos()

    def _mis_proyectos(self):
        self.proyectos = [p for p in self.proyectos if Path(p).is_dir()]
        self._dibujar_proyectos()
        self._aviso("Mis proyectos", f"Se muestran {len(self.proyectos)} proyectos recientes.")

    def _aviso(self, titulo, texto):
        messagebox.showinfo(titulo, texto, parent=self)

