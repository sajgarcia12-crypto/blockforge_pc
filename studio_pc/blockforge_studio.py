#!/usr/bin/env python3
"""BlockForge Studio PC — editor de prototipo en español. Requiere Python 3.11 y Pillow."""
import json, ast, os, sys, subprocess, threading, time, math, re, tkinter as tk, zipfile
from tkinter import ttk, filedialog, messagebox, colorchooser, simpledialog
from pathlib import Path
try:
    from studio_pc.core.grafisript_runtime import Runtime, GrafisriptError
    from studio_pc.core.audio_assets import validar_audio, AudioPlayer
    from studio_pc.core.physics2d import step_physics, hitbox_rect
    from studio_pc.core.script_scene_host import ScriptSceneHost, ensure_object_script
    from studio_pc.home_dashboard import PanelInicio
except ModuleNotFoundError:
    from core.grafisript_runtime import Runtime, GrafisriptError
    from core.audio_assets import validar_audio, AudioPlayer
    from core.physics2d import step_physics, hitbox_rect
    from core.script_scene_host import ScriptSceneHost, ensure_object_script
    from home_dashboard import PanelInicio
try:
    from PIL import Image, ImageDraw, ImageTk
except ImportError:
    Image = ImageDraw = ImageTk = None

APP_TITLE = "BlockForge Studio PC · Grafisript"
# Paleta inspirada en el diseño de referencia: carbón, azul y acentos neón.
BG="#151923"; PANEL="#202633"; PANEL2="#262e3d"; TEXT="#e7edf7"; MUTED="#9ba8bd"; ACCENT="#35c8ff"; GREEN="#62e6a5"
NODE_COLORS={"Evento":"#087b55","Mostrar":"#1674c7","Variable":"#9b55d6","Condición":"#8b42c6","Movimiento":"#1674c7","Colisión":"#a34c16","Audio":"#c24b82","Animación":"#1c9a9a"}
START_CODE='''# Mi juego en Grafisript
Crear variable Nombre = "Mi juego"
Mostrar "¡Hola desde BlockForge!"
Crear variable Vida = 100
Si Vida > 0 entonces
    Mostrar "Jugador listo"
Fin_si
'''

class Studio(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE); self.geometry("1420x900"); self.minsize(1050,700); self.configure(bg=BG)
        self.audio_player=AudioPlayer(); self.audio_volume=tk.DoubleVar(self,value=0.8); self.project=None; self.controls_settings={"left":["a","left"],"right":["d","right"],"jump":["space","w","up"]}; self.assets=[]; self.scenes=[{"name":"Escena 1","objects":[]}]; self.current_scene=0; self.scene_objects=self.scenes[0]["objects"]; self.selected_object=None; self.sprite_size=32; self.frames=[self.blank_frame()]; self.frame_index=0
        self.sprite_animations={name:[self.blank_frame()] for name in ("Reposo","Caminar","Saltar","Caer","Morir","Golpear")}; self.sprite_animations["Reposo"]=self.frames; self.current_animation="Reposo"
        self.animation_var=tk.StringVar(self,value="Reposo"); self.animation_fps={"Reposo":8,"Caminar":8,"Saltar":8,"Caer":8,"Morir":8,"Golpear":8}; self.animation_loop=True; self.brush_size_var=tk.IntVar(self,value=1)
        self.pixel_color="#ffffff"; self.paint_mode="pintar"; self.cells={}; self.image_cache=[]; self.node_items=[]; self.drag_node=None; self.node_pick=None; self.node_links=[]; self.playing=False; self.liquid_type=tk.StringVar(value="Agua"); self.liquid_color="#39a9ff"
        self.build_ui(); self.set_status("Listo · Proyecto nuevo · Guardado local")
        self.autosave_interval_ms=60000
        self._autosave_job=None
        self.after(100, self.mostrar_inicio)
        self.protocol("WM_DELETE_WINDOW",self.close_studio)
        self._schedule_autosave()

    def ruta_recientes(self):
        return Path.home() / ".blockforge_studio_pc" / "proyectos_recientes.json"

    def proyectos_recientes(self):
        archivo = self.ruta_recientes()
        try:
            datos = json.loads(archivo.read_text(encoding="utf-8"))
            return [str(Path(p)) for p in datos if Path(p).is_dir()][:12]
        except (OSError, ValueError, TypeError):
            return []

    def registrar_proyecto_reciente(self, ruta):
        ruta = str(Path(ruta).resolve())
        recientes = [p for p in self.proyectos_recientes() if p != ruta]
        recientes.insert(0, ruta)
        archivo = self.ruta_recientes()
        archivo.parent.mkdir(parents=True, exist_ok=True)
        archivo.write_text(json.dumps(recientes[:12], ensure_ascii=False, indent=2), encoding="utf-8")

    def mostrar_inicio(self):
        self.withdraw()
        self.home_window = PanelInicio(
            self, self.proyectos_recientes(),
            self.nuevo_desde_inicio, self.abrir_desde_inicio,
            self.abrir_ruta_desde_inicio, self.cerrar_desde_inicio
        )

    def cerrar_desde_inicio(self):
        self.destroy()

    def volver_inicio(self):
        if self.project is not None:
            decision = messagebox.askyesnocancel(
                "Volver al inicio",
                "¿Quieres guardar el proyecto actual antes de volver al menú principal?"
            )
            if decision is None:
                return
            if decision:
                self.save_project()
        self.mostrar_inicio()

    def _entrar_al_editor(self):
        if getattr(self, "home_window", None) and self.home_window.winfo_exists():
            self.home_window.destroy()
        self.deiconify()
        self.lift()

    def nuevo_desde_inicio(self):
        carpeta = filedialog.askdirectory(parent=self.home_window, title="Elige dónde crear tu proyecto")
        if not carpeta:
            return
        self.project = Path(carpeta)
        self.preparar_estructura_proyecto(self.project)
        self.registrar_proyecto_reciente(self.project)
        self._saved_snapshot=self._snapshot_signature()
        self.set_status("Proyecto creado · " + str(self.project))
        self._entrar_al_editor()

    def abrir_desde_inicio(self):
        carpeta = filedialog.askdirectory(parent=self.home_window, title="Selecciona la carpeta del proyecto")
        if carpeta:
            self.abrir_ruta_desde_inicio(carpeta)

    def abrir_ruta_desde_inicio(self, carpeta):
        self.abrir_proyecto_desde_ruta(carpeta)
        self._entrar_al_editor()
    def blank_frame(self):
        return [["#00000000" for _ in range(32)] for __ in range(32)]

    def preparar_estructura_proyecto(self, raiz=None):
        raiz=Path(raiz or self.project)
        carpetas=("Recursos/Sprites","Recursos/Fondos","Recursos/Texturas","Recursos/Audio","Recursos/Fuentes","Recursos/Otros","Scripts","Escenas")
        for relativa in carpetas:
            (raiz/relativa).mkdir(parents=True,exist_ok=True)
        return raiz

    def copiar_recurso_al_proyecto(self, origen, tipo="recurso"):
        if not self.project:return str(origen)
        import shutil
        origen=Path(origen)
        mapa={"sprite":"Sprites","imagen/recurso":"Otros","fondo":"Fondos","audio":"Audio","textura":"Texturas","fuente":"Fuentes"}
        carpeta=mapa.get(str(tipo).lower(),"Otros")
        destino_dir=self.project/"Recursos"/carpeta
        destino_dir.mkdir(parents=True,exist_ok=True)
        destino=destino_dir/origen.name
        if origen.resolve()==destino.resolve():return str(destino)
        if destino.exists():
            try:
                if destino.read_bytes()==origen.read_bytes():return str(destino)
            except OSError:pass
            base=origen.stem;ext=origen.suffix;contador=2
            while (destino_dir/f"{base}_{contador}{ext}").exists():contador+=1
            destino=destino_dir/f"{base}_{contador}{ext}"
        shutil.copy2(origen,destino)
        return str(destino)
    def build_ui(self):
        # Layout de estudio acoplado inspirado en la referencia.
        menu=tk.Frame(self,bg="#10141c",height=30);menu.pack(fill="x")
        for title in ["Archivo","Editar","Proyecto","Escena","Objetos","Herramientas","Ventana","Ayuda"]:
            tk.Button(menu,text=title,bg="#10141c",fg=TEXT,relief="flat",activebackground=PANEL2,
                     font=("Segoe UI",9),command=lambda t=title:self.set_status(f"Menú {t} · opciones en desarrollo")).pack(side="left",padx=6)
        top=tk.Frame(self,bg="#10141c",height=44);top.pack(fill="x")
        tk.Label(top,text="◆ BLOCKFORGE",font=("Segoe UI",15,"bold"),bg="#10141c",fg=ACCENT).pack(side="left",padx=12)
        tk.Label(top,text="STUDIO PC",font=("Segoe UI",9,"bold"),bg="#10141c",fg=TEXT).pack(side="left",padx=2)
        for label,cmd in [("⌂ Inicio",self.volver_inicio),("Nuevo",self.new_project),("Abrir",self.open_project),("Guardar",self.save_project),("Autoguardar ahora",self.autosave_now),("▶ Consola",self.run_code),("▶ Probar escena",self.start_scene_preview),("Controles",self.configure_controls),("Importar",self.import_asset),("Fondo",self.import_background),("🔊 Audio",self.open_audio_controls),("Código: mostrar/ocultar",self.toggle_code_dock),("Pantalla completa",self.toggle_fullscreen)]:
            tk.Button(top,text=label,command=cmd,bg=PANEL2,fg=TEXT,activebackground=ACCENT,relief="flat",
                     font=("Segoe UI",9),padx=10,pady=5).pack(side="left",padx=4,pady=4)
        self.modebar=tk.Frame(top,bg="#10141c");self.modebar.pack(side="right",padx=10)
        self.tabs=ttk.Notebook(self);self.tabs.pack(fill="both",expand=True,padx=7,pady=5)
        self.scene_tab=tk.Frame(self.tabs,bg=BG);self.assets_tab=tk.Frame(self.tabs,bg=BG);self.scripts_tab=tk.Frame(self.tabs,bg=BG)
        self.tabs.add(self.scene_tab,text="Diseño");self.tabs.add(self.assets_tab,text="Recursos");self.tabs.add(self.scripts_tab,text="Scripts")
        self.scene_split=tk.PanedWindow(self.scene_tab,orient="vertical",bg=BG,sashwidth=6,relief="flat")
        self.scene_split.pack(fill="both",expand=True,padx=4,pady=3)
        self.bottom_dock=ttk.Notebook(self.scene_split,height=155)
        self.code_dock_visible=True
        self.code_tab=tk.Frame(self.bottom_dock,bg=BG);self.nodes_tab=tk.Frame(self.bottom_dock,bg=BG);self.sprite_tab=tk.Frame(self.bottom_dock,bg=BG)
        self.bottom_dock.add(self.code_tab,text="Grafisript");self.bottom_dock.add(self.nodes_tab,text="Nodos");self.bottom_dock.add(self.sprite_tab,text="Sprites")
        self.build_scene();self.build_sprite();self.build_code();self.build_scripts_panel();self.build_nodes();self.build_assets()
        self.scene_split.add(self.bottom_dock,minsize=125)
        self.after(180,lambda:self.scene_split.sash_place(0,0,max(360,self.winfo_height()-230)))
        bottom=tk.Frame(self,bg="#10141c",height=26);bottom.pack(fill="x",side="bottom")
        self.status=tk.Label(bottom,text=getattr(self,"_pending_status",""),bg="#10141c",fg=MUTED,anchor="w",font=("Segoe UI",9));self.status.pack(fill="x",padx=10,pady=3)
    def set_status(self,msg):
        status=getattr(self,"status",None)
        if status is not None and status.winfo_exists():
            status.config(text=msg)
        else:
            self._pending_status=msg
    def build_scene(self):
        pane=tk.PanedWindow(self.scene_split,orient="horizontal",bg=BG,sashwidth=5,relief="flat");self.scene_split.add(pane,minsize=360)
        left=tk.Frame(pane,bg=PANEL,width=265);center=tk.Frame(pane,bg="#111722");right_container=tk.Frame(pane,bg=PANEL,width=290)
        pane.add(left,minsize=220);pane.add(center,minsize=250);pane.add(right_container,minsize=230)
        right_canvas=tk.Canvas(right_container,bg=PANEL,highlightthickness=0)
        right_scroll=ttk.Scrollbar(right_container,orient="vertical",command=right_canvas.yview)
        right_canvas.configure(yscrollcommand=right_scroll.set)
        right_scroll.pack(side="right",fill="y");right_canvas.pack(side="left",fill="both",expand=True)
        right=tk.Frame(right_canvas,bg=PANEL);right_canvas_window=right_canvas.create_window((0,0),window=right,anchor="nw")
        right.bind("<Configure>",lambda _e:right_canvas.configure(scrollregion=right_canvas.bbox("all")))
        right_canvas.bind("<Configure>",lambda e:right_canvas.itemconfigure(right_canvas_window,width=e.width))
        right_canvas.bind("<MouseWheel>",lambda e:right_canvas.yview_scroll(int(-e.delta/120),"units"))
        self.left_tabs=ttk.Notebook(left);self.left_tabs.pack(fill="both",expand=True,padx=5,pady=5)
        resource_tab=tk.Frame(self.left_tabs,bg=PANEL);hierarchy_tab=tk.Frame(self.left_tabs,bg=PANEL)
        self.left_tabs.add(resource_tab,text="Recursos");self.left_tabs.add(hierarchy_tab,text="Jerarquía")
        tk.Label(resource_tab,text="RECURSOS",bg=PANEL,fg=ACCENT,font=("Segoe UI",10,"bold")).pack(anchor="w",padx=10,pady=7)
        self.resource_search=tk.StringVar()
        search=tk.Entry(resource_tab,textvariable=self.resource_search,bg=PANEL2,fg=TEXT,insertbackground=TEXT,relief="flat")
        search.pack(fill="x",padx=8,pady=4)
        self.resource_tree=ttk.Treeview(resource_tab,show="tree");self.resource_tree.pack(fill="both",expand=True,padx=6,pady=5);self.resource_search.trace_add("write",lambda *_:self.filter_resource_tree());self.resource_tree.bind("<<TreeviewSelect>>",self.select_resource);self.resource_tree.bind("<Double-1>",self.open_resource_preview)
        self.filter_resource_tree()
        tk.Button(resource_tab,text="+ Importar recurso",command=self.import_asset,bg=PANEL2,fg=TEXT,relief="flat").pack(fill="x",padx=7,pady=7)
        tk.Label(hierarchy_tab,text="OBJETOS DE LA ESCENA",bg=PANEL,fg=ACCENT,font=("Segoe UI",10,"bold")).pack(anchor="w",padx=8,pady=7)
        self.object_tree=ttk.Treeview(hierarchy_tab,show="tree",selectmode="browse")
        self.object_tree.pack(fill="both",expand=True,padx=6,pady=5)
        self.object_tree.bind("<<TreeviewSelect>>",self.hierarchy_select)
        hierarchy_actions=tk.Frame(hierarchy_tab,bg=PANEL);hierarchy_actions.pack(fill="x",padx=5,pady=4)
        for label,cmd in [("Duplicar",self.duplicate_selected_object),("Eliminar",self.delete_selected_object),("Mostrar/Ocultar",self.toggle_selected_visibility),("Bloquear/Desbloquear",self.toggle_selected_lock)]:
            tk.Button(hierarchy_actions,text=label,command=cmd,bg=PANEL2,fg=TEXT,relief="flat").pack(fill="x",pady=2)
        self.refresh_object_hierarchy()
        self.scene_canvas=tk.Canvas(center,bg="#18202c",width=345,height=345,highlightthickness=0);self.scene_canvas.pack(fill="both",expand=True)
        self.scene_canvas.bind("<Configure>",lambda e:self.draw_scene());self.scene_canvas.bind("<Button-1>",self.scene_select);self.scene_canvas.bind("<B1-Motion>",self.scene_move);self.scene_canvas.bind("<ButtonRelease-1>",self.scene_release)
        scene_bar=tk.Frame(center,bg=PANEL);scene_bar.pack(fill="x",side="bottom")
        tk.Label(scene_bar,text="ESCENAS",bg=PANEL,fg=ACCENT,font=("Segoe UI",9,"bold")).pack(side="left",padx=7)
        tk.Button(scene_bar,text="Color de fondo",command=self.choose_scene_background,bg=PANEL2,fg=TEXT,relief="flat").pack(side="right",padx=4)
        tk.Button(scene_bar,text="Imagen de fondo",command=self.import_background,bg=PANEL2,fg=TEXT,relief="flat").pack(side="right",padx=4)
        tk.Button(scene_bar,text="Quitar fondo",command=self.clear_scene_background,bg=PANEL2,fg=TEXT,relief="flat").pack(side="right",padx=4)
        self.scene_choice=tk.StringVar(value="Escena 1")
        self.scene_combo=ttk.Combobox(scene_bar,textvariable=self.scene_choice,state="readonly",width=22)
        self.scene_combo.pack(side="left",padx=4,pady=4);self.scene_combo.bind("<<ComboboxSelected>>",self.change_scene)
        for label,cmd in [("+ Nueva",self.create_scene),("Duplicar",self.duplicate_scene),("Renombrar",self.rename_scene),("Eliminar",self.delete_scene),("Exportar",self.export_scene_file),("Importar",self.import_scene_file)]:
            tk.Button(scene_bar,text=label,command=cmd,bg=PANEL2,fg=TEXT,relief="flat").pack(side="left",padx=3,pady=3)
        self.refresh_scene_selector()
        tk.Label(center,text="Escena · clic en objeto para seleccionarlo · arrastra para mover",bg=PANEL,fg=MUTED).pack(anchor="w",padx=4)
        scene_actions=tk.Frame(center,bg=PANEL);scene_actions.pack(fill="x",side="top")
        tk.Button(scene_actions,text="+ Crear objeto",command=self.add_scene_object,bg=PANEL2,fg=TEXT,relief="flat").pack(side="left",padx=4,pady=3)
        tk.Button(scene_actions,text="+ Añadir sprite importado",command=self.add_sprite_to_scene,bg=PANEL2,fg=TEXT,relief="flat").pack(side="left",padx=4,pady=3)
        tk.Button(scene_actions,text="+ Añadir sprite dibujado",command=self.add_current_sprite_to_scene,bg="#245a40",fg=TEXT,relief="flat").pack(side="left",padx=4,pady=3)
        tk.Button(scene_actions,text="+ Partículas",command=self.add_particle_emitter,bg=PANEL2,fg=TEXT,relief="flat").pack(side="left",padx=4,pady=3)
        tk.Button(scene_actions,text="▶ Probar partículas",command=self.preview_particles,bg="#245a40",fg=TEXT,relief="flat").pack(side="left",padx=4,pady=3)
        tk.Button(scene_actions,text="★ Seleccionar como jugador",command=self.set_selected_player,bg="#245a40",fg=TEXT,relief="flat").pack(side="left",padx=4,pady=3)
        tk.Button(scene_actions,text="Scripts del objeto",command=self.open_object_scripts,bg=PANEL2,fg=TEXT,relief="flat").pack(side="left",padx=4,pady=3)
        tk.Label(right,text="INSPECTOR",bg=PANEL,fg=ACCENT,font=("Segoe UI",10,"bold")).pack(anchor="w",padx=10,pady=7)
        self.inspector_name=tk.StringVar(value="Jugador")
        tk.Entry(right,textvariable=self.inspector_name,bg=PANEL2,fg=TEXT,relief="flat").pack(fill="x",padx=7)
        def group(title):
            box=tk.LabelFrame(right,text=title,bg=PANEL,fg=TEXT,font=("Segoe UI",9,"bold"));box.pack(fill="x",padx=5);return box
        tr=group("Transformación")
        self.inspector_x=tk.StringVar(value="100");self.inspector_y=tk.StringVar(value="120")
        row=tk.Frame(tr,bg=PANEL);row.pack(fill="x",padx=4)
        for label,var in [("X",self.inspector_x),("Y",self.inspector_y)]:
            tk.Label(row,text=label,bg=PANEL,fg=MUTED).pack(side="left");tk.Entry(row,textvariable=var,width=6,bg=PANEL2,fg=TEXT,relief="flat").pack(side="left",padx=(2,8))
        tk.Button(tr,text="Aplicar cambios",command=self.apply_object_properties,bg=PANEL2,fg=TEXT,relief="flat").pack(fill="x",padx=4);tk.Button(tr,text="Aplicar posición al código",command=self.apply_inspector_position,bg=PANEL2,fg=TEXT,relief="flat").pack(fill="x",padx=4)
        phys=group("Física 2D")
        self.physics_enabled=tk.BooleanVar(value=True)
        tk.Checkbutton(phys,text="Habilitar física",variable=self.physics_enabled,bg=PANEL,fg=TEXT,selectcolor=PANEL2,activebackground=PANEL).pack(anchor="w",padx=3)
        self.gravity_var=tk.StringVar(value="980");self.friction_var=tk.StringVar(value="5")
        for label,var in [("Gravedad",self.gravity_var),("Fricción",self.friction_var)]:
            row=tk.Frame(phys,bg=PANEL);row.pack(fill="x",padx=3);tk.Label(row,text=label,bg=PANEL,fg=MUTED).pack(side="left");tk.Entry(row,textvariable=var,width=7,bg=PANEL2,fg=TEXT,relief="flat").pack(side="right")
        spr=group("Sprite");tk.Label(spr,text="Archivo · Animación",bg=PANEL,fg=MUTED).pack(anchor="w",padx=4);tk.Button(spr,text="Seleccionar sprite",command=self.import_sprite,bg=PANEL2,fg=TEXT,relief="flat").pack(fill="x",padx=4)
        self.object_animation_var=tk.StringVar(value="Reposo")
        self.object_animation_combo=ttk.Combobox(spr,textvariable=self.object_animation_var,state="readonly")
        self.object_animation_combo.pack(fill="x",padx=4,pady=3);self.object_animation_combo["values"]=list(self.sprite_animations)
        col=group("Colisiones");self.collisions_enabled=tk.BooleanVar(value=True);tk.Checkbutton(col,text="Colisiones habilitadas",variable=self.collisions_enabled,bg=PANEL,fg=TEXT,selectcolor=PANEL2).pack(anchor="w",padx=3)
        self.hitbox_enabled=tk.BooleanVar(value=False)
        tk.Checkbutton(col,text="Hitbox personalizada",variable=self.hitbox_enabled,bg=PANEL,fg=TEXT,selectcolor=PANEL2).pack(anchor="w",padx=3)
        self.hitbox_ox=tk.StringVar(value="0");self.hitbox_oy=tk.StringVar(value="0")
        self.hitbox_width=tk.StringVar(value="48");self.hitbox_height=tk.StringVar(value="48")
        for label,var in [("Offset X",self.hitbox_ox),("Offset Y",self.hitbox_oy),("Ancho",self.hitbox_width),("Alto",self.hitbox_height)]:
            row=tk.Frame(col,bg=PANEL);row.pack(fill="x",padx=3)
            tk.Label(row,text=label,bg=PANEL,fg=MUTED).pack(side="left")
            tk.Entry(row,textvariable=var,width=7,bg=PANEL2,fg=TEXT,relief="flat").pack(side="right")
        self.hitbox_mouse_edit=tk.BooleanVar(value=False)
        tk.Checkbutton(col,text="Dibujar hitbox con ratón",variable=self.hitbox_mouse_edit,command=self.toggle_hitbox_mouse_edit,bg=PANEL,fg=TEXT,selectcolor=PANEL2).pack(anchor="w",padx=3)
        tk.Label(col,text="Actívalo y arrastra en la escena para dibujarla.",bg=PANEL,fg=MUTED,font=("Segoe UI",8)).pack(anchor="w",padx=4)
        tk.Label(col,text="Offsets y dimensiones en píxeles.",bg=PANEL,fg=MUTED,font=("Segoe UI",8)).pack(anchor="w",padx=4)
        cam=group("Cámara 2D")
        self.camera_follow=tk.BooleanVar(value=True);self.camera_smooth=tk.StringVar(value="8");self.camera_zoom=tk.StringVar(value="1.0");self.camera_bounds=tk.BooleanVar(value=True)
        self.camera_world_width=tk.StringVar(value="2000");self.camera_world_height=tk.StringVar(value="600")
        tk.Checkbutton(cam,text="Seguir jugador",variable=self.camera_follow,bg=PANEL,fg=TEXT,selectcolor=PANEL2).pack(anchor="w",padx=2)
        tk.Checkbutton(cam,text="Limitar a los bordes del mundo",variable=self.camera_bounds,bg=PANEL,fg=TEXT,selectcolor=PANEL2).pack(anchor="w",padx=2)
        for label,var in [("Suavizado (1-20)",self.camera_smooth),("Zoom (0.5-2.5)",self.camera_zoom),("Ancho del mundo",self.camera_world_width),("Alto del mundo",self.camera_world_height)]:
            row=tk.Frame(cam,bg=PANEL);row.pack(fill="x",padx=3);tk.Label(row,text=label,bg=PANEL,fg=MUTED).pack(side="left");tk.Entry(row,textvariable=var,width=7,bg=PANEL2,fg=TEXT,relief="flat").pack(side="right")
        tk.Button(cam,text="Aplicar cámara a escena",command=self.apply_camera_settings,bg=PANEL2,fg=TEXT,relief="flat").pack(fill="x",padx=4)
        # Empaquetar el lienzo después de las barras para reservarles espacio real.
        self.scene_canvas.pack_forget()
        self.scene_canvas.pack(fill="both",expand=True)
        self.draw_scene()
    def _camera_settings(self):
        if not self.scenes:return {}
        return self.scenes[self.current_scene].setdefault("camera",{"follow":True,"smooth":8.0,"zoom":1.0,"bounds":True,"world_width":2000.0,"world_height":600.0})

    def load_camera_settings(self):
        cfg=self._camera_settings()
        self.camera_follow.set(bool(cfg.get("follow",True)))
        self.camera_smooth.set(str(cfg.get("smooth",8.0)))
        self.camera_zoom.set(str(cfg.get("zoom",1.0)))
        self.camera_bounds.set(bool(cfg.get("bounds",True)))
        self.camera_world_width.set(str(cfg.get("world_width",2000.0)))
        self.camera_world_height.set(str(cfg.get("world_height",600.0)))

    def apply_camera_settings(self):
        try:
            smooth=max(1.0,min(20.0,float(self.camera_smooth.get())))
            zoom=max(0.5,min(2.5,float(self.camera_zoom.get())))
            world_width=float(self.camera_world_width.get());world_height=float(self.camera_world_height.get())
            if not math.isfinite(world_width) or not math.isfinite(world_height) or world_width<=0 or world_height<=0:raise ValueError
            world_width=min(100000.0,world_width);world_height=min(100000.0,world_height)
        except ValueError:
            messagebox.showerror("Cámara 2D","Usa números válidos; el tamaño del mundo debe ser mayor que cero.");return
        self.scenes[self.current_scene]["camera"]={"follow":bool(self.camera_follow.get()),"smooth":smooth,"zoom":zoom,"bounds":bool(self.camera_bounds.get()),"world_width":world_width,"world_height":world_height}
        self.set_status("Cámara 2D guardada para esta escena")

    def apply_inspector_position(self):
        try:x=float(self.inspector_x.get());y=float(self.inspector_y.get())
        except ValueError:messagebox.showerror("Inspector","X e Y deben ser números.");return
        obj=self.get_selected_object()
        if obj:obj["x"]=x;obj["y"]=y;obj["name"]=self.inspector_name.get();self.draw_scene()
        self.insert_code(f"Posicion {self.inspector_name.get()} = {x:g}, {y:g}")
        self.set_status("Posición aplicada y escrita en Grafisript")
    def add_particle_emitter(self):
        choice=simpledialog.askstring("Sistema de partículas","Elige: Humo, Fuego, Chispas, Lluvia o Explosión")
        if not choice:return
        from studio_pc.core.particle_system import PRESETS
        preset=next((name for name in PRESETS if name.casefold()==choice.strip().casefold()),None)
        if not preset:
            messagebox.showwarning("Partículas","Efecto no válido. Elige Humo, Fuego, Chispas, Lluvia o Explosión.");return
        emitters=self.scenes[self.current_scene].setdefault("particle_emitters",[])
        emitters.append({"name":preset+" "+str(len(emitters)+1),"preset":preset,"x":160,"y":160,"enabled":True})
        self.draw_scene();self.set_status("Emisor de "+preset.lower()+" añadido · se guarda con la escena")

    def preview_particles(self):
        """Ventana de prueba autónoma para verificar los emisores y presets."""
        from studio_pc.core.particle_system import PRESETS, advance_particles
        win=tk.Toplevel(self);win.title("Prueba de partículas · BlockForge");win.geometry("700x480");win.configure(bg=BG)
        bar=tk.Frame(win,bg=PANEL);bar.pack(fill="x",pad=8)
        preset_var=tk.StringVar(value=next(iter(PRESETS)))
        ttk.Combobox(bar,textvariable=preset_var,state="readonly",values=list(PRESETS),width=18).pack(side="left",pad=4)
        tk.Button(bar,text="↻ Reiniciar efecto",command=lambda:reset(),bg=PANEL2,fg=TEXT,relief="flat").pack(side="left",pad=4)
        tk.Button(bar,text="Cerrar",command=win.destroy,bg=PANEL2,fg=TEXT,relief="flat").pack(side="right",pad=4)
        canvas=tk.Canvas(win,bg="#111722",highlightthickness=0);canvas.pack(fill="both",expand=True,padx=8,pady=8)
        particles=[];clock=0.0;emitter=[{"preset":preset_var.get(),"x":350,"y":220,"enabled":True}]
        def reset():
            nonlocal particles,clock
            particles=[];clock=0.0;emitter[0].pop("_particle_accumulator",None);emitter[0].pop("_burst_emitted",None)
        def frame():
            nonlocal particles,clock
            if not win.winfo_exists():return
            emitter[0]["preset"]=preset_var.get()
            clock,particles=advance_particles(emitter,particles,clock,1/30)
            canvas.delete("all");w=max(1,canvas.winfo_width());h=max(1,canvas.winfo_height())
            emitter[0]["x"]=w/2;emitter[0]["y"]=h*.62
            canvas.create_text(w/2,16,text=f"Vista previa en vivo · {preset_var.get()} · partículas: {len(particles)}",fill=TEXT)
            for p in particles:
                r=max(1,float(p.get("size",2)));canvas.create_oval(p["x"]-r,p["y"]-r,p["x"]+r,p["y"]+r,fill=p.get("color","#ffffff"),outline="")
            win.after(33,frame)
        frame()
    def open_audio_controls(self):
        """Controles de audio accesibles desde la barra principal."""
        win=tk.Toplevel(self);win.title("Audio · BlockForge Studio");win.geometry("560x320");win.configure(bg=BG)
        tk.Label(win,text="AUDIO DEL PROYECTO",bg=BG,fg=ACCENT,font=("Segoe UI",11,"bold")).pack(anchor="w",padx=10,pady=8)
        listing=ttk.Treeview(win,columns=("tipo","archivo"),show="headings",height=9)
        listing.heading("tipo",text="Tipo");listing.heading("archivo",text="Archivo");listing.column("tipo",width=90);listing.column("archivo",width=420);listing.pack(fill="both",expand=True,padx=10,pady=4)
        def reload_list():
            listing.delete(*listing.get_children())
            for asset in self.assets:
                if str(asset.get("type","")).lower()=="audio":listing.insert("","end",values=("Audio",asset.get("path","")))
        def play():
            sel=listing.selection()
            if not sel:self.set_status("Elige un audio de la lista");return
            path=listing.item(sel[0],"values")[1]
            try:self.audio_player.play(path,self.audio_volume.get()/100.0);self.set_status("Reproduciendo "+Path(path).name)
            except (OSError,RuntimeError,ValueError) as exc:messagebox.showerror("Audio",str(exc),parent=win)
        controls=tk.Frame(win,bg=PANEL);controls.pack(fill="x",pad=8)
        tk.Button(controls,text="＋ Importar audio",command=lambda:(self.import_audio(),reload_list()),bg=PANEL2,fg=TEXT,relief="flat").pack(side="left",pad=4)
        tk.Button(controls,text="▶ Reproducir",command=play,bg=PANEL2,fg=TEXT,relief="flat").pack(side="left",pad=4)
        tk.Button(controls,text="■ Detener",command=self.stop_audio,bg=PANEL2,fg=TEXT,relief="flat").pack(side="left",pad=4)
        tk.Label(controls,text="Volumen",bg=PANEL,fg=TEXT).pack(side="left",padx=4)
        tk.Scale(controls,from_=0,to=100,orient="horizontal",variable=self.audio_volume,bg=PANEL,fg=TEXT,highlightthickness=0,length=100).pack(side="left")
    def draw_scene(self):
        c=self.scene_canvas;c.delete("all");w=max(c.winfo_width(),450);h=max(c.winfo_height(),300)
        scene=self.scenes[self.current_scene] if self.scenes else {}
        background=scene.get("background_color","#18202c")
        c.create_rectangle(0,0,w,h,fill=background,outline="")
        image_path=scene.get("background_image")
        if image_path and Image is not None and ImageTk is not None:
            try:
                file_stat=Path(image_path).stat()
                cache=getattr(self,"_scene_bg_cache",{})
                key=(str(image_path),file_stat.st_mtime_ns,file_stat.st_size,w,h)
                photo=cache.get(key)
                if photo is None:
                    image=Image.open(image_path).convert("RGBA")
                    image.thumbnail((w,h),Image.Resampling.LANCZOS)
                    photo=ImageTk.PhotoImage(image)
                    cache.clear();cache[key]=photo;self._scene_bg_cache=cache
                self._scene_bg_photo=photo
                c.create_image(w/2,h/2,image=photo,tags="background_image")
            except (OSError,ValueError):
                self._scene_bg_photo=None
        for x in range(0,w,32):c.create_line(x,0,x,h,fill="#273244")
        for y in range(0,h,32):c.create_line(0,y,w,y,fill="#273244")
        if not self.scene_objects:c.create_text(w/2,h/2,text="Escena vacía · usa + Crear objeto",fill=MUTED,font=("Segoe UI",12))
        for obj in self.scene_objects:
            if not obj.get("visible",True):continue
            x=float(obj.get("x",100));y=float(obj.get("y",120));raw_size=obj.get("size",48)
            if isinstance(raw_size,(list,tuple)) and len(raw_size)==2:
                size_x=max(1,int(raw_size[0]));size_y=max(1,int(raw_size[1]))
            else:size_x=size_y=max(1,int(raw_size))
            selected=obj is self.get_selected_object()
            sprite_path=obj.get("sprite");rendered=False
            if sprite_path and Image is not None and ImageTk is not None:
                try:
                    cache=getattr(self,"_scene_sprite_cache",{})
                    angle=int(round(math.degrees(float(obj.get("rotation",0.0)))))%360
                    file_stat=Path(sprite_path).stat()
                    key=(str(sprite_path),file_stat.st_mtime_ns,file_stat.st_size,size_x,size_y,angle);photo=cache.get(key)
                    if photo is None:
                        image=Image.open(sprite_path).convert("RGBA").resize((size_x,size_y),Image.Resampling.NEAREST)
                        if angle:image=image.rotate(-angle,resample=Image.Resampling.NEAREST,expand=False)
                        photo=ImageTk.PhotoImage(image);cache[key]=photo;self._scene_sprite_cache=cache
                    c.create_image(x+size_x/2,y+size_y/2,image=photo);rendered=True
                except (OSError,ValueError,tk.TclError):
                    rendered=False
            angle=float(obj.get("rotation",0.0));cx=x+size_x/2;cy=y+size_y/2
            corners=[(-size_x/2,-size_y/2),(size_x/2,-size_y/2),(size_x/2,size_y/2),(-size_x/2,size_y/2)]
            rotated=[(cx+px*math.cos(angle)-py*math.sin(angle),cy+px*math.sin(angle)+py*math.cos(angle)) for px,py in corners]
            points=[coordinate for pair in rotated for coordinate in pair]
            if not rendered:c.create_polygon(*points,fill=obj.get("color","#4777b6"),outline=ACCENT if selected else "#8aa0bb",width=3 if selected else 1)
            else:c.create_polygon(*points,fill="",outline=ACCENT if selected else "#8aa0bb",width=3 if selected else 1)
            if selected and obj.get("hitbox_enabled",False):
                hx,hy,hr,hb=hitbox_rect(obj)
                c.create_rectangle(hx,hy,hr,hb,outline="#ff9f43",width=2,dash=(5,3))
            if selected and getattr(self,"hitbox_draw_start",None) is not None and isinstance(self.drag_node,tuple) and self.drag_node[0]=="hitbox_draw":
                sx,sy=self.hitbox_draw_start;cx,cy=getattr(self,"hitbox_draw_current",(sx,sy))
                c.create_rectangle(sx,sy,cx,cy,outline="#ffe66d",width=2,dash=(3,2))
            c.create_text(cx,y-10,text=obj.get("name","Objeto"),fill=TEXT if selected else MUTED,font=("Segoe UI",9))
        for emitter in scene.get("particle_emitters",[]):
            ex=float(emitter.get("x",160));ey=float(emitter.get("y",160))
            c.create_oval(ex-7,ey-7,ex+7,ey+7,fill="#ff9f43",outline="#ffffff")
            c.create_text(ex,ey+15,text="✦ "+str(emitter.get("name","Partículas")),fill=TEXT,font=("Segoe UI",8))
        c.create_text(16,12,text="VISTA DE ESCENA · clic/arrastrar",anchor="nw",fill=MUTED,font=("Segoe UI",9))
        c.create_text(16,h-18,text="Cuadrícula 32 px · objetos editables",anchor="w",fill=MUTED,font=("Segoe UI",9))
    @staticmethod
    def _default_controls():
        return {"left":["a","left"],"right":["d","right"],"jump":["space","w","up"]}

    def _sanitize_controls(self, value):
        defaults=self._default_controls()
        if not isinstance(value,dict):return defaults
        result={}
        used=set()
        for action in ("left","right","jump"):
            raw=value.get(action,defaults[action])
            if isinstance(raw,str):raw=raw.split(",")
            if not isinstance(raw,(list,tuple)):raw=defaults[action]
            keys=[]
            for item in raw:
                key=str(item).strip().lower()
                if key==" ":key="space"
                if key and key not in keys and key not in used and len(key)<=20:
                    keys.append(key);used.add(key)
            result[action]=keys or list(defaults[action])
            used.update(result[action])
        # Si un archivo antiguo o editado contiene asignaciones cruzadas, prioriza los valores predeterminados.
        flat=[k for action in result for k in result[action]]
        if len(flat)!=len(set(flat)):return defaults
        return result

    def configure_controls(self):
        current=self._sanitize_controls(getattr(self,"controls_settings",None))
        dialog=tk.Toplevel(self);dialog.title("Controles del juego");dialog.configure(bg=PANEL);dialog.resizable(False,False);dialog.transient(self);dialog.grab_set()
        tk.Label(dialog,text="CONTROLES DEL JUEGO",bg=PANEL,fg=ACCENT,font=("Segoe UI",11,"bold")).pack(anchor="w",padx=12,pady=(12,4))
        tk.Label(dialog,text="Escribe una o varias teclas separadas por comas. Ejemplo: a, left",bg=PANEL,fg=MUTED).pack(anchor="w",padx=12,pady=(0,8))
        variables={}
        labels=(("left","Mover a la izquierda"),("right","Mover a la derecha"),("jump","Saltar"))
        for action,label in labels:
            row=tk.Frame(dialog,bg=PANEL);row.pack(fill="x",padx=12,pady=4)
            tk.Label(row,text=label,width=22,anchor="w",bg=PANEL,fg=TEXT).pack(side="left")
            var=tk.StringVar(value=", ".join(current[action]));variables[action]=var
            tk.Entry(row,textvariable=var,width=25,bg=PANEL2,fg=TEXT,insertbackground=TEXT,relief="flat").pack(side="left")
        def reset_defaults():
            for action,keys in self._default_controls().items():variables[action].set(", ".join(keys))
        def apply():
            candidate={action:[k.strip().lower() for k in var.get().split(",") if k.strip()] for action,var in variables.items()}
            flat=[key for keys in candidate.values() for key in keys]
            if any(not keys for keys in candidate.values()):
                messagebox.showwarning("Controles","Cada acción necesita al menos una tecla.",parent=dialog);return
            if len(flat)!=len(set(flat)):
                messagebox.showwarning("Controles","No repitas una misma tecla en acciones diferentes.",parent=dialog);return
            if any(len(key)>20 or any(ch.isspace() for ch in key) for key in flat):
                messagebox.showwarning("Controles","Usa nombres de tecla válidos, sin espacios internos.",parent=dialog);return
            self.controls_settings=self._sanitize_controls(candidate)
            dialog.destroy();self.set_status("Controles actualizados · guarda el proyecto para conservarlos")
        buttons=tk.Frame(dialog,bg=PANEL);buttons.pack(fill="x",padx=12,pady=12)
        tk.Button(buttons,text="Restablecer",command=reset_defaults,bg=PANEL2,fg=TEXT,relief="flat").pack(side="left")
        tk.Button(buttons,text="Cancelar",command=dialog.destroy,bg=PANEL2,fg=TEXT,relief="flat").pack(side="right",padx=4)
        tk.Button(buttons,text="Aplicar",command=apply,bg=ACCENT,fg="#10141c",relief="flat").pack(side="right")
        dialog.wait_window()

    def start_scene_preview(self):
        self._sync_active_script_editor()
        if not self.scene_objects:
            messagebox.showinfo("Prueba de escena","Crea al menos un objeto para probar la escena.");return
        win=tk.Toplevel(self);win.title("BlockForge · Prueba y diagnóstico");win.geometry("1100x720");win.minsize(640,420);win.configure(bg=BG)
        bar=tk.Frame(win,bg="#10141c");bar.pack(fill="x")
        tk.Label(bar,text="MODO PRUEBA · WASD/flechas · ESPACIO saltar · ESC cerrar",bg="#10141c",fg=TEXT).pack(side="left",padx=8)
        tk.Button(bar,text="Pantalla completa",command=lambda:toggle_preview_fullscreen(),bg=PANEL2,fg=TEXT,relief="flat").pack(side="right",padx=5)
        tk.Button(bar,text="↻ Reiniciar",command=lambda:reset(),bg=PANEL2,fg=TEXT,relief="flat").pack(side="right",padx=5)
        tk.Button(bar,text="■ Detener",command=win.destroy,bg=PANEL2,fg=TEXT,relief="flat").pack(side="right",padx=5)
        body=tk.Frame(win,bg=BG);body.pack(fill="both",expand=True)
        canvas=tk.Canvas(body,bg="#18202c",highlightthickness=0);canvas.pack(side="left",fill="both",expand=True)
        diag=tk.Frame(body,bg=PANEL,width=250);diag.pack(side="right",fill="y");diag.pack_propagate(False)
        tk.Label(diag,text="DIAGNÓSTICO EN TIEMPO REAL",bg=PANEL,fg=ACCENT,font=("Segoe UI",10,"bold")).pack(anchor="w",padx=8)
        report=tk.Text(diag,bg="#111722",fg=TEXT,wrap="word",height=20,relief="flat");report.pack(fill="both",expand=True,padx=6,pady=5)
        originals=[dict(o) for o in self.scene_objects];objects=[dict(o) for o in originals];particles=[];particle_emitters=[dict(e) for e in self.scenes[self.current_scene].get("particle_emitters",[])];player_index=next((i for i,o in enumerate(objects) if o.get("is_player")), next((i for i,o in enumerate(objects) if o.get("sprite_role")=="Jugador"), self.selected_object if self.selected_object is not None else 0))
        player_index=max(0,min(player_index,len(objects)-1));speed=260;velocities={i:[0.0,0.0] for i in range(len(objects))};grounded=set();world_ground=600.0;last=time.time();fps_epoch=last;keys=set();jump_pressed=[False];controls=self._sanitize_controls(getattr(self,"controls_settings",None));left_keys=set(controls["left"]);right_keys=set(controls["right"]);jump_keys=set(controls["jump"]);collision_pairs=set();issues=[];frame_count=0;fps_value=0
        camera_cfg=dict(self._camera_settings());camera_x,camera_y=object_center(objects[player_index]);camera_zoom=max(.5,min(2.5,float(camera_cfg.get("zoom",1.0))))
        world_width=max(1.0,min(100000.0,float(camera_cfg.get("world_width",2000.0))));world_height=max(1.0,min(100000.0,float(camera_cfg.get("world_height",600.0))));world_ground=world_height
        transition_overlay=False;runtime_scene_index=[self.current_scene]
        def rect(o):return hitbox_rect(o)
        def object_center(obj):
            raw=obj.get("size",48)
            if isinstance(raw,(list,tuple)) and len(raw)==2:
                width,height=max(1.0,float(raw[0])),max(1.0,float(raw[1]))
            else:width=height=max(1.0,float(raw))
            return float(obj.get("x",0))+width/2,float(obj.get("y",0))+height/2
        def overlaps(a,b):return a[0]<b[2] and a[2]>b[0] and a[1]<b[3] and a[3]>b[1]
        def reset():
            nonlocal objects,velocities,collision_pairs,issues,script_host,player_index,particles,particle_emitters,camera_x,camera_y
            objects=[dict(o) for o in originals]
            player_index=next((i for i,o in enumerate(objects) if o.get("is_player")),0)
            velocities={i:[float(o.get("vx",0)),float(o.get("vy",0))] for i,o in enumerate(objects)}
            grounded.clear();collision_pairs=set();issues=[];keys.clear();particles=[]
            particle_emitters=[dict(e) for e in self.scenes[runtime_scene_index[0]].get("particle_emitters",[])]
            script_host=ScriptSceneHost(
                objects,self.scripts,audio_player=self._play_audio_from_script,
                project_root=self.project or Path.cwd(),
                scene_name=self.scenes[runtime_scene_index[0]].get("name","Principal")
            )
            issues.extend(script_host.start())
            for index,obj in enumerate(objects):
                velocities[index]=[float(obj.get("vx",0)),float(obj.get("vy",0))]
            camera_x,camera_y=object_center(objects[player_index])
            draw()
        def draw():
            if not win.winfo_exists():return
            canvas.delete("all");w=max(canvas.winfo_width(),400);h=max(canvas.winfo_height(),300);ground_y=world_ground
            runtime_scene=self.scenes[runtime_scene_index[0]] if self.scenes and runtime_scene_index[0]<len(self.scenes) else {}
            canvas.create_rectangle(0,0,w,h,fill=runtime_scene.get("background_color","#18202c"),outline="")
            background_path=runtime_scene.get("background_image")
            if background_path and Image is not None and ImageTk is not None:
                try:
                    file_stat=Path(background_path).stat()
                    cache=getattr(self,"_preview_bg_cache",{})
                    key=(str(background_path),file_stat.st_mtime_ns,file_stat.st_size,w,h)
                    photo=cache.get(key)
                    if photo is None:
                        bg_image=Image.open(background_path).convert("RGBA")
                        bg_image.thumbnail((w,h),Image.Resampling.LANCZOS)
                        photo=ImageTk.PhotoImage(bg_image)
                        cache.clear();cache[key]=photo;self._preview_bg_cache=cache
                    self._preview_bg_photo=photo
                    canvas.create_image(w/2,h/2,image=photo)
                except (OSError,ValueError,tk.TclError):self._preview_bg_photo=None
            origin_x=w/2-camera_x*camera_zoom;origin_y=h*.45-camera_y*camera_zoom
            step=max(8,int(32*camera_zoom))
            for gx in range(int(origin_x)%step,w,step):canvas.create_line(gx,0,gx,h,fill="#273244")
            for gy in range(int(origin_y)%step,h,step):canvas.create_line(0,gy,w,gy,fill="#273244")
            ground_screen=origin_y+ground_y*camera_zoom
            canvas.create_rectangle(0,ground_screen,w,h,fill="#754426",outline="");canvas.create_rectangle(0,ground_screen-4*camera_zoom,w,ground_screen+4*camera_zoom,fill="#58b849",outline="")
            for i,obj in enumerate(objects):
                bx=float(obj.get("x",0));by=float(obj.get("y",0))
                raw_size=obj.get("size",48)
                if isinstance(raw_size,(list,tuple)) and len(raw_size)==2:
                    size_x=max(1.0,float(raw_size[0]));size_y=max(1.0,float(raw_size[1]))
                else:
                    size_x=size_y=max(1.0,float(raw_size))
                render_width=max(1,int(size_x*camera_zoom));render_height=max(1,int(size_y*camera_zoom))
                sx=origin_x+bx*camera_zoom;sy=origin_y+by*camera_zoom;is_touch=any(i in pair for pair in collision_pairs)
                outline="#ff6b6b" if is_touch else ("#ffe66d" if i==player_index else "#8aa0bb")
                image_drawn=False
                animation_name=str(obj.get("animation","Reposo"))
                if i==player_index:
                    vy=velocities.get(i,[0.0,0.0])[1];vx=velocities.get(i,[0.0,0.0])[0]
                    automatic="Saltar" if vy < -5 else ("Caer" if vy > 5 else ("Caminar" if abs(vx)>8 else "Reposo"))
                    if automatic in self.sprite_animations:animation_name=automatic
                animation_frames=self.sprite_animations.get(animation_name,[])
                if animation_frames and Image is not None and ImageTk is not None:
                    try:frame_rate=max(1,min(60,int(float(self.animation_fps.get(animation_name,8)))))
                    except (ValueError,TypeError):frame_rate=8
                    frame_index=int(time.time()*frame_rate)%len(animation_frames)
                    matrix=animation_frames[frame_index]
                    try:
                        pixels=Image.new("RGBA",(32,32),(0,0,0,0))
                        for py,row in enumerate(matrix):
                            for px,col in enumerate(row):
                                if col!="#00000000":
                                    rgba=tuple(bytes.fromhex(col[1:]))+(255,) if isinstance(col,str) and col.startswith("#") and len(col)==7 else (0,0,0,0)
                                    pixels.putpixel((px,py),rgba)
                        if pixels.getbbox():
                            angle=int(round(math.degrees(float(obj.get("rotation",0.0)))))%360
                            pixels=pixels.resize((render_width,render_height),Image.Resampling.NEAREST)
                            if angle:pixels=pixels.rotate(-angle,resample=Image.Resampling.NEAREST,expand=False)
                            cache=getattr(self,"_preview_frame_cache",{})
                            cache_key=(animation_name,frame_index,render_width,render_height,angle)
                            photo=cache.get(cache_key)
                            if photo is None:
                                photo=ImageTk.PhotoImage(pixels);cache[cache_key]=photo;self._preview_frame_cache=cache
                            canvas.create_image(sx,sy,image=photo,anchor="nw");image_drawn=True
                    except (ValueError,TypeError,tk.TclError):image_drawn=False
                if not image_drawn and obj.get("sprite") and Image is not None and ImageTk is not None:
                    try:
                        angle=int(round(math.degrees(float(obj.get("rotation",0.0)))))%360
                        cache=getattr(self,"_preview_sprite_cache",{});file_stat=Path(obj["sprite"]).stat()
                        key=(str(obj["sprite"]),file_stat.st_mtime_ns,file_stat.st_size,render_width,render_height,angle)
                        photo=cache.get(key)
                        if photo is None:
                            image=Image.open(obj["sprite"]).convert("RGBA").resize((render_width,render_height),Image.Resampling.NEAREST)
                            if angle:image=image.rotate(-angle,resample=Image.Resampling.NEAREST,expand=False)
                            photo=ImageTk.PhotoImage(image);cache[key]=photo;self._preview_sprite_cache=cache
                        canvas.create_image(sx+render_width/2,sy+render_height/2,image=photo);image_drawn=True
                    except (OSError,ValueError,tk.TclError):image_drawn=False
                angle=float(obj.get("rotation",0.0));cx=sx+size_x*camera_zoom/2;cy=sy+size_y*camera_zoom/2
                half_width=size_x*camera_zoom/2;half_height=size_y*camera_zoom/2
                corners=[(-half_width,-half_height),(half_width,-half_height),(half_width,half_height),(-half_width,half_height)]
                rotated=[(cx+px*math.cos(angle)-py*math.sin(angle),cy+px*math.sin(angle)+py*math.cos(angle)) for px,py in corners]
                outline_points=[coordinate for pair in rotated for coordinate in pair]
                if not image_drawn:canvas.create_polygon(*outline_points,fill=obj.get("color","#4777b6"),outline=outline,width=3 if i==player_index or is_touch else 1)
                else:canvas.create_polygon(*outline_points,fill="",outline=outline,width=3 if i==player_index or is_touch else 1)
                if obj.get("hitbox_enabled",False):
                    hx,hy,hr,hb=hitbox_rect(obj)
                    canvas.create_rectangle(origin_x+hx*camera_zoom,origin_y+hy*camera_zoom,origin_x+hr*camera_zoom,origin_y+hb*camera_zoom,outline="#ff9f43",width=2,dash=(5,3))
                canvas.create_text(cx,sy-10,text=obj.get("name","Objeto"),fill=TEXT,font=("Segoe UI",9))
            for particle in particles:
                px=origin_x+particle["x"]*camera_zoom;py=origin_y+particle["y"]*camera_zoom;radius=max(1,particle["size"]*camera_zoom)
                canvas.create_oval(px-radius,py-radius,px+radius,py+radius,fill=particle["color"],outline="")
            canvas.create_text(10,10,text=f"FPS: {fps_value}  |  Colisiones detectadas: {len(collision_pairs)}",anchor="nw",fill="#b7f36b",font=("Segoe UI",10,"bold"))
            if transition_overlay:
                canvas.create_rectangle(0,0,w,h,fill="black",outline="")
        def report_status():
            lines=["Estado: EJECUTANDO",f"Objetos: {len(objects)}",f"Colisiones activas: {len(collision_pairs)}",f"FPS aprox.: {fps_value}","", "Avisos:"]
            lines+=issues if issues else ["Sin avisos estructurales detectados."]
            lines+=["","Contactos:"]+[f"• {objects[a].get(chr(110)+chr(97)+chr(109)+chr(101),chr(79)+chr(98)+chr(106)+chr(101)+chr(116)+chr(111))} ↔ {objects[b].get(chr(110)+chr(97)+chr(109)+chr(101),chr(79)+chr(98)+chr(106)+chr(101)+chr(116)+chr(111))}" for a,b in sorted(collision_pairs)]
            report.delete("1.0","end");report.insert("1.0","\n".join(lines))
        def toggle_preview_fullscreen():
            is_full=str(win.attributes("-fullscreen")).lower() in ("1","true")
            win.attributes("-fullscreen",not is_full)
        def key_down(e):
            nonlocal transition_overlay,objects,originals,player_index,velocities,camera_cfg,camera_zoom,camera_x,camera_y
            key=e.keysym.lower()
            if key=="n" and len(self.scenes)>1 and not transition_overlay:
                target=(runtime_scene_index[0]+1)%len(self.scenes)
                next_objects=[dict(o) for o in self.scenes[target].get("objects",[])]
                if next_objects:
                    transition_overlay=True;draw()
                    def switch_scene():
                        nonlocal objects,originals,player_index,velocities,camera_cfg,camera_zoom,camera_x,camera_y,world_width,world_height,world_ground,transition_overlay,script_host,issues
                        if not win.winfo_exists():return
                        objects=next_objects;originals=[dict(o) for o in next_objects]
                        player_index=next((i for i,o in enumerate(objects) if o.get("is_player")),0)
                        velocities={i:[float(o.get("vx",0)),float(o.get("vy",0))] for i,o in enumerate(objects)};grounded.clear()
                        camera_cfg=dict(self.scenes[target].get("camera",{"follow":True,"smooth":8.0,"zoom":1.0,"bounds":True,"world_width":2000.0,"world_height":600.0}))
                        camera_zoom=max(.5,min(2.5,float(camera_cfg.get("zoom",1.0))))
                        world_width=max(1.0,min(100000.0,float(camera_cfg.get("world_width",2000.0))));world_height=max(1.0,min(100000.0,float(camera_cfg.get("world_height",600.0))));world_ground=world_height
                        camera_x,camera_y=object_center(objects[0])
                        runtime_scene_index[0]=target
                        script_host=ScriptSceneHost(
                            objects,self.scripts,audio_player=self._play_audio_from_script,
                            project_root=self.project or Path.cwd(),
                            scene_name=self.scenes[target].get("name","Principal")
                        )
                        issues=script_host.start()
                        draw()
                        def reveal():
                            nonlocal transition_overlay
                            transition_overlay=False;draw();self.set_status("Transición completada: "+self.scenes[target].get("name","Escena"))
                        canvas.after(160,reveal)
                    canvas.after(160,switch_scene)
                return
            if key in jump_keys and key not in keys:jump_pressed[0]=True
            keys.add(key)
        def key_up(e):
            key=e.keysym.lower();keys.discard(key)
            if key in jump_keys:jump_pressed[0]=False
        def zoom_camera(e):
            nonlocal camera_zoom
            camera_zoom=max(.5,min(2.5,camera_zoom*(1.1 if e.delta>0 else 1/1.1)));draw()
        canvas.bind("<MouseWheel>",zoom_camera)
        win.bind("<KeyPress>",key_down);win.bind("<KeyRelease>",key_up);win.bind("<Escape>",lambda e:win.attributes("-fullscreen",False) if str(win.attributes("-fullscreen")).lower() in ("1","true") else win.destroy());win.focus_force()

        script_host=ScriptSceneHost(
            objects,self.scripts,audio_player=self._play_audio_from_script,
            project_root=self.project or Path.cwd(),
            scene_name=self.scenes[self.current_scene].get("name","Principal")
        )
        issues.extend(script_host.start())

        def tick():
            nonlocal objects,originals,player_index,velocities,last,collision_pairs,issues,frame_count,fps_value,fps_epoch,camera_x,camera_y,particles,particle_emitters,script_host,camera_cfg,camera_zoom,world_width,world_height,world_ground
            if not win.winfo_exists():return
            now=time.time();dt=min(now-last,.04);last=now
            collision_pairs=set();issues=[]
            for index,obj in enumerate(objects):
                obj["on_ground"]=index in grounded
            script_errors=script_host.update(dt,{
                "Tecla_Izquierda":bool(keys.intersection(left_keys)),
                "Tecla_Derecha":bool(keys.intersection(right_keys)),
                "Tecla_Saltar":bool(keys.intersection(jump_keys)),
            },now)
            issues.extend(error for error in script_errors if error not in issues)
            requested_scene=script_host.requested_scene
            if requested_scene:
                target_scene=next((i for i,item in enumerate(self.scenes) if item.get("name")==requested_scene),None)
                next_objects=[dict(o) for o in self.scenes[target_scene].get("objects",[])] if target_scene is not None else []
                if target_scene is not None and next_objects and target_scene!=runtime_scene_index[0]:
                    objects=next_objects;originals=[dict(o) for o in next_objects]
                    player_index=next((i for i,o in enumerate(objects) if o.get("is_player")),0)
                    velocities={i:[float(o.get("vx",0)),float(o.get("vy",0))] for i,o in enumerate(objects)}
                    grounded.clear();particles=[]
                    particle_emitters=[dict(e) for e in self.scenes[target_scene].get("particle_emitters",[])]
                    camera_cfg=dict(self.scenes[target_scene].get("camera",{"follow":True,"smooth":8.0,"zoom":1.0,"bounds":True,"world_width":2000.0,"world_height":600.0}))
                    camera_zoom=max(.5,min(2.5,float(camera_cfg.get("zoom",1.0))))
                    world_width=max(1.0,min(100000.0,float(camera_cfg.get("world_width",2000.0))))
                    world_height=max(1.0,min(100000.0,float(camera_cfg.get("world_height",600.0))));world_ground=world_height
                    camera_x,camera_y=object_center(objects[player_index])
                    runtime_scene_index[0]=target_scene
                    script_host=ScriptSceneHost(
                        objects,self.scripts,audio_player=self._play_audio_from_script,
                        project_root=self.project or Path.cwd(),
                        scene_name=self.scenes[target_scene].get("name","Principal")
                    )
                    issues.extend(script_host.start())
                elif target_scene is None or not next_objects:
                    issues.append(f"No se pudo cambiar a la escena: {requested_scene}")
                    for runtime in script_host.runtimes.values():runtime.scene=script_host.scene_name
            for index,obj in enumerate(objects):
                vel=velocities.setdefault(index,[0.0,0.0])
                vel[0]=float(obj.get("vx",vel[0]))
                vel[1]=float(obj.get("vy",vel[1]))
            p=objects[player_index]
            player_velocity=velocities.setdefault(player_index,[0.0,0.0])
            direction=(1 if keys.intersection(right_keys) else 0)-(1 if keys.intersection(left_keys) else 0)
            script_controls_player=(
                p.get("script_enabled",True)
                and p.get("attached_script") in script_host.runtimes
            )
            if p.get("physics",True) and not script_controls_player:
                max_speed=max(40.0,min(1200.0,float(p.get("move_speed",speed))))
                accel=max(50.0,min(5000.0,float(p.get("move_acceleration",1800.0))))
                if direction:
                    player_velocity[0]+=direction*accel*dt
                    player_velocity[0]=max(-max_speed,min(max_speed,player_velocity[0]))
                else:
                    braking=max(50.0,min(5000.0,float(p.get("move_braking",2200.0))))
                    if player_index in grounded:
                        player_velocity[0]=max(0.0,abs(player_velocity[0])-braking*dt)*(1 if player_velocity[0]>=0 else -1)
                    else:
                        player_velocity[0]*=max(0.0,1.0-float(p.get("air_control_drag",0.15))*dt)
                    if abs(player_velocity[0])<3.0:player_velocity[0]=0.0
                if jump_pressed[0]:
                    if player_index in grounded:
                        player_velocity[1]=-max(100.0,min(1200.0,float(p.get("jump_force",430.0))));grounded.discard(player_index)
                    jump_pressed[0]=False
            elif not script_controls_player:
                player_velocity[:]=[0.0,0.0]
                jump_pressed[0]=False
            else:
                # El script controla este jugador; no mezclar el controlador nativo.
                jump_pressed[0]=False
            collision_pairs=step_physics(objects,velocities,grounded,dt,world_ground)
            for index,obj in enumerate(objects):
                vel=velocities.setdefault(index,[0.0,0.0])
                obj["vx"],obj["vy"]=vel[0],vel[1]
                obj["on_ground"]=index in grounded
            from studio_pc.core.particle_system import advance_particles
            _,particles=advance_particles(particle_emitters,particles,0,dt)
            if len(objects)>0:
                for idx,o in enumerate(objects):
                    if not isinstance(o.get("x"),(int,float)) or not isinstance(o.get("y"),(int,float)):issues.append(f"Objeto {idx+1}: posición inválida")
                    raw_size=o.get("size",48)
                    dimensions=raw_size if isinstance(raw_size,(list,tuple)) else (raw_size,raw_size)
                    if len(dimensions)!=2 or any(isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or value<=0 for value in dimensions):
                        issues.append(f"Objeto {idx+1}: tamaño no válido")
            if camera_cfg.get("follow",True):
                camera_target_name=next((runtime.camera_target for runtime in script_host.runtimes.values() if runtime.camera_target),None)
                camera_target=next((obj for obj in objects if str(obj.get("name",""))==camera_target_name),p)
                target_size=camera_target.get("size",48)
                if isinstance(target_size,(list,tuple)) and len(target_size)==2:
                    target_width=max(1.0,float(target_size[0]));target_height=max(1.0,float(target_size[1]))
                else:
                    target_width=target_height=max(1.0,float(target_size))
                target_x=camera_target.get("x",0)+target_width/2
                target_y=camera_target.get("y",0)+target_height/2
                smoothing=max(1.0,min(20.0,float(camera_cfg.get("smooth",8.0))))
                blend=min(1.0,smoothing*dt)
                camera_x+=(target_x-camera_x)*blend;camera_y+=(target_y-camera_y)*blend
            if camera_cfg.get("bounds",True):
                half_w=max(1.0,canvas.winfo_width())/(2.0*camera_zoom);half_h=max(1.0,canvas.winfo_height())/(2.0*camera_zoom)
                camera_x=world_width/2.0 if world_width<=2*half_w else max(half_w,min(camera_x,world_width-half_w))
                camera_y=world_height/2.0 if world_height<=2*half_h else max(half_h,min(camera_y,world_height-half_h))
            frame_count+=1
            if now-int(now)==0:fps_value=frame_count;frame_count=0
            draw();report_status();win.after(16,tick)
        tick()
        self.refresh_scripts_panel();self.set_status("Modo prueba activo · jugador asignado, gravedad y colisiones")
    def refresh_scene_selector(self):
        if not hasattr(self,"scene_combo"):return
        names=[s.get("name",f"Escena {i+1}") for i,s in enumerate(self.scenes)]
        self.scene_combo["values"]=names
        self.scene_choice.set(names[self.current_scene] if names and self.current_scene<len(names) else "")

    def _store_current_scene(self):
        if self.scenes and 0<=self.current_scene<len(self.scenes):
            self.scenes[self.current_scene]["objects"]=self.scene_objects

    def change_scene(self,event=None):
        target=self.scene_combo.current()
        if target<0 or target>=len(self.scenes) or target==self.current_scene:return
        self._store_current_scene()
        self.current_scene=target
        self.scene_objects=self.scenes[target].setdefault("objects",[])
        self.selected_object=None
        self.load_camera_settings()
        self.refresh_object_hierarchy()
        self.draw_scene()
        self.set_status("Escena abierta: "+self.scenes[target].get("name","Escena"))

    def create_scene(self):
        name=simpledialog.askstring("Nueva escena","Nombre de la escena:")
        if not name:return
        name=name.strip()
        if not name:messagebox.showwarning("Escenas","El nombre no puede estar vacío.");return
        if any(s.get("name","").casefold()==name.casefold() for s in self.scenes):
            messagebox.showwarning("Escenas","Ya existe una escena con ese nombre.");return
        self._store_current_scene()
        self.scenes.append({"name":name,"objects":[]})
        self.current_scene=len(self.scenes)-1;self.scene_objects=self.scenes[self.current_scene]["objects"];self.selected_object=None
        self.refresh_scene_selector();self.load_camera_settings();self.draw_scene();self.set_status("Nueva escena creada: "+name)

    def export_scene_file(self):
        """Exporta la escena activa como archivo JSON independiente."""
        if not self.scenes or not (0 <= self.current_scene < len(self.scenes)):
            messagebox.showwarning("Exportar escena","No hay una escena activa para exportar.")
            return
        self._store_current_scene()
        scene=self.scenes[self.current_scene]
        default_name="".join(c if c.isalnum() or c in "-_ " else "_" for c in scene.get("name","Escena")).strip() or "Escena"
        path=filedialog.asksaveasfilename(
            title="Exportar escena",
            defaultextension=".bscene.json",
            initialfile=default_name+".bscene.json",
            filetypes=[("Escena BlockForge","*.bscene.json"),("Archivo JSON","*.json")]
        )
        if not path:return
        try:
            payload={"format":"blockforge-scene","version":1,"scene":scene}
            self._atomic_write(Path(path),json.dumps(payload,ensure_ascii=False,indent=2))
            self.set_status("Escena exportada: "+Path(path).name)
        except (OSError,TypeError,ValueError) as exc:
            messagebox.showerror("Exportar escena",f"No se pudo exportar la escena: {exc}")

    def import_scene_file(self):
        """Importa una escena como una escena nueva sin sobrescribir las existentes."""
        path=filedialog.askopenfilename(
            title="Importar escena",
            filetypes=[("Escenas BlockForge","*.bscene.json"),("Archivos JSON","*.json"),("Todos los archivos","*.*")]
        )
        if not path:return
        try:
            data=json.loads(Path(path).read_text(encoding="utf-8"))
            scene=data.get("scene") if isinstance(data,dict) and data.get("format")=="blockforge-scene" else data
            if not isinstance(scene,dict):
                raise ValueError("El archivo no contiene una escena válida.")
            name=str(scene.get("name","Escena importada")).strip() or "Escena importada"
            objects=scene.get("objects",[])
            if not isinstance(objects,list) or any(not isinstance(obj,dict) for obj in objects):
                raise ValueError("La lista de objetos de la escena no es válida.")
            import copy
            imported=copy.deepcopy(scene)
            imported["name"]=name
            imported["objects"]=objects
            existing={str(item.get("name","")).casefold() for item in self.scenes}
            base=name
            suffix=2
            while imported["name"].casefold() in existing:
                imported["name"]=f"{base} ({suffix})"
                suffix+=1
            self._store_current_scene()
            self.scenes.append(imported)
            self.current_scene=len(self.scenes)-1
            self.scene_objects=imported["objects"]
            self.selected_object=None
            self.refresh_scene_selector()
            self.load_camera_settings()
            self.draw_scene()
            self.set_status("Escena importada: "+imported["name"])
        except (OSError,UnicodeError,json.JSONDecodeError,ValueError,TypeError) as exc:
            messagebox.showerror("Importar escena",f"No se pudo importar la escena: {exc}")

    def duplicate_scene(self):
        self._store_current_scene()
        source=self.scenes[self.current_scene]
        base=source.get("name","Escena")+" copia";name=base;n=2
        existing={s.get("name","").casefold() for s in self.scenes}
        while name.casefold() in existing:name=f"{base} {n}";n+=1
        import copy
        duplicate=copy.deepcopy(source)
        duplicate["name"]=name
        duplicate.setdefault("objects",[])
        self.scenes.append(duplicate);self.current_scene=len(self.scenes)-1;self.scene_objects=duplicate["objects"];self.selected_object=None
        self.refresh_scene_selector();self.load_camera_settings();self.draw_scene();self.set_status("Escena duplicada: "+name)

    def rename_scene(self):
        current=self.scenes[self.current_scene]
        name=simpledialog.askstring("Renombrar escena","Nuevo nombre:",initialvalue=current.get("name","Escena"))
        if not name:return
        name=name.strip()
        if not name:messagebox.showwarning("Escenas","El nombre no puede estar vacío.");return
        if any(i!=self.current_scene and s.get("name","").casefold()==name.casefold() for i,s in enumerate(self.scenes)):
            messagebox.showwarning("Escenas","Ya existe una escena con ese nombre.");return
        current["name"]=name;self.refresh_scene_selector();self.set_status("Escena renombrada: "+name)

    def delete_scene(self):
        if len(self.scenes)<=1:
            messagebox.showinfo("Escenas","El proyecto debe conservar al menos una escena.");return
        name=self.scenes[self.current_scene].get("name","Escena")
        if not messagebox.askyesno("Eliminar escena",f"¿Eliminar «{name}» y sus objetos?"):return
        del self.scenes[self.current_scene]
        self.current_scene=max(0,min(self.current_scene,len(self.scenes)-1))
        self.scene_objects=self.scenes[self.current_scene].setdefault("objects",[]);self.selected_object=None
        self.refresh_scene_selector();self.load_camera_settings();self.draw_scene();self.set_status("Escena eliminada: "+name)

    def add_liquid(self):
        self.set_status("Capa líquida creada como marcador · simulación no implementada");self.draw_scene()
    def refresh_object_hierarchy(self):
        tree=getattr(self,"object_tree",None)
        if tree is None:return
        try:
            tree.delete(*tree.get_children())
            for index,obj in enumerate(self.scene_objects):
                name=str(obj.get("name",f"Objeto {index+1}"))
                visibility="VISIBLE" if obj.get("visible",True) else "OCULTO"
                lock="BLOQUEADO" if obj.get("locked",False) else "LIBRE"
                sprite=" · Sprite" if obj.get("sprite") else ""
                tree.insert("","end",iid=str(index),text=f"{visibility} · {lock} · {name}{sprite}")
            if self.selected_object is not None and 0<=self.selected_object<len(self.scene_objects):
                tree.selection_set(str(self.selected_object));tree.see(str(self.selected_object))
        except (tk.TclError,ValueError):
            pass

    def hierarchy_select(self,event=None):
        tree=getattr(self,"object_tree",None)
        if tree is None:return
        selection=tree.selection()
        if not selection:return
        try:index=int(selection[0])
        except (ValueError,TypeError):return
        if not 0<=index<len(self.scene_objects):return
        self.selected_object=index
        obj=self.scene_objects[index]
        self.load_object_inspector(obj)
        self.load_object_script_context(obj)
        self.refresh_scripts_panel()
        self.draw_scene()
        self.set_status("Objeto seleccionado: "+str(obj.get("name","Objeto")))

    def duplicate_selected_object(self):
        obj=self.get_selected_object()
        if obj is None:
            messagebox.showinfo("Jerarquía","Selecciona un objeto para duplicarlo.");return
        import copy
        duplicate=copy.deepcopy(obj)
        base=str(obj.get("name","Objeto"))+"_copia"
        name=base;number=2
        used={str(item.get("name","")).casefold() for item in self.scene_objects}
        while name.casefold() in used:
            name=f"{base}_{number}";number+=1
        duplicate["name"]=name
        duplicate["x"]=float(obj.get("x",0))+24
        duplicate["y"]=float(obj.get("y",0))+24
        self.scene_objects.append(duplicate)
        self.selected_object=len(self.scene_objects)-1
        self.load_object_inspector(duplicate);self.refresh_object_hierarchy();self.draw_scene()
        self.set_status("Objeto duplicado: "+name)

    def delete_selected_object(self):
        obj=self.get_selected_object()
        if obj is None:
            messagebox.showinfo("Jerarquía","Selecciona un objeto para eliminarlo.");return
        name=str(obj.get("name","Objeto"))
        if not messagebox.askyesno("Eliminar objeto",f"¿Eliminar «{name}» de esta escena?"):return
        del self.scene_objects[self.selected_object]
        self.selected_object=None;self.drag_node=None
        self.refresh_object_hierarchy();self.draw_scene()
        self.set_status("Objeto eliminado: "+name)

    def toggle_selected_visibility(self):
        obj=self.get_selected_object()
        if obj is None:
            messagebox.showinfo("Jerarquía","Selecciona un objeto.");return
        obj["visible"]=not bool(obj.get("visible",True))
        self.refresh_object_hierarchy();self.draw_scene()
        self.set_status(("Objeto visible: " if obj["visible"] else "Objeto oculto: ")+str(obj.get("name","Objeto")))

    def toggle_selected_lock(self):
        obj=self.get_selected_object()
        if obj is None:
            messagebox.showinfo("Jerarquía","Selecciona un objeto.");return
        obj["locked"]=not bool(obj.get("locked",False))
        if obj["locked"] and isinstance(self.drag_node,tuple) and len(self.drag_node)>1 and self.drag_node[1]==self.selected_object:
            self.drag_node=None
        self.refresh_object_hierarchy()
        self.set_status(("Objeto bloqueado: " if obj["locked"] else "Objeto desbloqueado: ")+str(obj.get("name","Objeto")))

    def get_selected_object(self):
        if self.selected_object is None or self.selected_object>=len(self.scene_objects):return None
        return self.scene_objects[self.selected_object]
    def add_sprite_to_scene(self):
        path=filedialog.askopenfilename(title="Añadir sprite a la escena",filetypes=[("Imágenes","*.png *.gif *.bmp *.jpg *.jpeg")])
        if not path:return
        try:
            if self.project:
                import shutil
                path=self.copiar_recurso_al_proyecto(path,"sprite")
            base=Path(path).stem;name=base
            used={str(o.get("name","")).casefold() for o in self.scene_objects};n=2
            while name.casefold() in used:name=f"{base}_{n}";n+=1
            obj={"name":name,"x":80+len(self.scene_objects)*36,"y":100+len(self.scene_objects)*24,
                 "size":64,"color":"#4777b6","physics":True,"gravity":980,"friction":5,
                 "collisions":True,"sprite":path,"animation":"Reposo"}
            self.scene_objects.append(obj);self.selected_object=len(self.scene_objects)-1
            self.add_asset(path,"sprite");self.load_object_inspector(obj);self.refresh_object_hierarchy();self.draw_scene()
            self.set_status("Sprite añadido a la escena: "+name)
        except (OSError,ValueError) as exc:
            messagebox.showerror("Añadir sprite",str(exc))

    def add_scene_object(self):
        name=simpledialog.askstring("Nuevo objeto","Nombre del objeto:")
        if not name:return
        name=name.strip()
        if any(str(item.get("name","")).casefold()==name.casefold() for item in self.scene_objects):
            messagebox.showerror("Nuevo objeto","Ya existe un objeto con ese nombre en esta escena.");return
        obj={"name":name or "Objeto","x":80+len(self.scene_objects)*36,"y":100+len(self.scene_objects)*24,"size":48,"color":"#4777b6","physics":True,"gravity":980,"friction":5,"collisions":True,"sprite":None}
        self.scene_objects.append(obj);self.selected_object=len(self.scene_objects)-1;self.load_object_inspector(obj);self.refresh_object_hierarchy();self.draw_scene();self.set_status("Objeto creado")
    def load_object_inspector(self,obj):
        self.inspector_name.set(obj["name"]);self.inspector_x.set(str(obj["x"]));self.inspector_y.set(str(obj["y"]))
        self.physics_enabled.set(obj.get("physics",True));self.gravity_var.set(str(obj.get("gravity",980)));self.friction_var.set(str(obj.get("friction",5)));self.collisions_enabled.set(obj.get("collisions",True));self.object_animation_var.set(obj.get("animation","Reposo"));self.object_animation_combo["values"]=list(self.sprite_animations)
        raw_size=obj.get("size",48)
        if isinstance(raw_size,(list,tuple)) and len(raw_size)==2:
            default_width=max(1.0,float(raw_size[0]));default_height=max(1.0,float(raw_size[1]))
        else:default_width=default_height=max(1.0,float(raw_size))
        self.hitbox_enabled.set(bool(obj.get("hitbox_enabled",False)))
        self.hitbox_ox.set(str(obj.get("hitbox_offset_x",0)));self.hitbox_oy.set(str(obj.get("hitbox_offset_y",0)))
        self.hitbox_width.set(str(obj.get("hitbox_width",default_width)));self.hitbox_height.set(str(obj.get("hitbox_height",default_height)))
    def toggle_hitbox_mouse_edit(self):
        if self.hitbox_mouse_edit.get():
            obj=self.get_selected_object()
            if not obj:
                self.hitbox_mouse_edit.set(False)
                messagebox.showinfo("Editar hitbox","Selecciona primero un objeto en la escena.")
                return
            self.hitbox_enabled.set(True)
            self.set_status("Edición de hitbox con ratón · arrastra sobre la escena para dibujar")
        else:
            self.hitbox_draw_start=None
            self.hitbox_draw_current=None
            self.drag_node=None
            self.set_status("Edición de hitbox con ratón desactivada")
        self.draw_scene()

    def scene_select(self,e):
        if self.hitbox_mouse_edit.get():
            obj=self.get_selected_object()
            if not obj:
                self.hitbox_mouse_edit.set(False)
                messagebox.showinfo("Editar hitbox","Selecciona primero un objeto en la escena.")
                return
            self.hitbox_enabled.set(True)
            self.hitbox_draw_start=(float(e.x),float(e.y))
            self.hitbox_draw_current=(float(e.x),float(e.y))
            self.drag_node=("hitbox_draw",self.selected_object)
            self.draw_scene()
            return
        # Seleccionar desde el objeto superior para permitir elementos superpuestos.
        for i in range(len(self.scene_objects)-1,-1,-1):
            obj=self.scene_objects[i]
            x=float(obj.get("x",0));y=float(obj.get("y",0));raw_size=obj.get("size",48)
            if isinstance(raw_size,(list,tuple)) and len(raw_size)==2:
                size_x=max(1.0,float(raw_size[0]));size_y=max(1.0,float(raw_size[1]))
            else:size_x=size_y=max(1.0,float(raw_size))
            if not obj.get("visible",True):continue
            if obj.get("hitbox_enabled",False):
                hx,hy,hr,hb=hitbox_rect(obj)
                inside=hx<=e.x<=hr and hy<=e.y<=hb
            else:
                angle=float(obj.get("rotation",0.0));dx=e.x-(x+size_x/2);dy=e.y-(y+size_y/2)
                local_x=dx*math.cos(angle)+dy*math.sin(angle)
                local_y=-dx*math.sin(angle)+dy*math.cos(angle)
                inside=abs(local_x)<=size_x/2 and abs(local_y)<=size_y/2
            if inside:
                self.selected_object=i
                self.drag_node=None if obj.get("locked",False) else ("scene",i,e.x-x,e.y-y)
                self.load_object_inspector(obj);self.load_object_script_context(obj);self.refresh_object_hierarchy();self.draw_scene();return
        self.selected_object=None;self.drag_node=None;self.refresh_object_hierarchy();self.draw_scene()

    def scene_move(self,e):
        if isinstance(self.drag_node,tuple) and self.drag_node[0]=="hitbox_draw":
            self.hitbox_draw_current=(float(e.x),float(e.y))
            self.draw_scene()
            return
        if not isinstance(self.drag_node,tuple) or self.drag_node[0]!="scene":return
        _,i,ox,oy=self.drag_node
        if i<len(self.scene_objects):
            obj=self.scene_objects[i]
            if obj.get("locked",False):return
            obj["x"]=max(0.0,float(e.x-ox));obj["y"]=max(0.0,float(e.y-oy))
            self.inspector_x.set(str(round(obj["x"],2)));self.inspector_y.set(str(round(obj["y"],2)))
            self.draw_scene()

    def scene_release(self,e):
        if not isinstance(self.drag_node,tuple) or self.drag_node[0]!="hitbox_draw":return
        i=self.drag_node[1]
        start=getattr(self,"hitbox_draw_start",None)
        if start is None or i>=len(self.scene_objects):
            self.drag_node=None;return
        obj=self.scene_objects[i]
        x0,y0=start;x1,y1=float(e.x),float(e.y)
        left,right=sorted((x0,x1));top,bottom=sorted((y0,y1))
        ox=float(obj.get("x",0));oy=float(obj.get("y",0))
        width=max(1.0,right-left);height=max(1.0,bottom-top)
        obj["hitbox_enabled"]=True
        obj["hitbox_offset_x"]=left-ox;obj["hitbox_offset_y"]=top-oy
        obj["hitbox_width"]=width;obj["hitbox_height"]=height
        self.hitbox_enabled.set(True)
        self.hitbox_ox.set(str(round(left-ox,2)));self.hitbox_oy.set(str(round(top-oy,2)))
        self.hitbox_width.set(str(round(width,2)));self.hitbox_height.set(str(round(height,2)))
        self.hitbox_draw_start=None;self.hitbox_draw_current=None;self.drag_node=None
        self.draw_scene();self.set_status("Hitbox dibujada con ratón · ajustes aplicados al objeto")

    def apply_object_properties(self):
        obj=self.get_selected_object()
        if not obj:return
        try:
            gravity=float(self.gravity_var.get());friction=float(self.friction_var.get());x=float(self.inspector_x.get());y=float(self.inspector_y.get())
            hox=float(self.hitbox_ox.get());hoy=float(self.hitbox_oy.get());hbw=float(self.hitbox_width.get());hbh=float(self.hitbox_height.get())
            if not all(math.isfinite(v) for v in (gravity,friction,x,y,hox,hoy,hbw,hbh)) or hbw<=0 or hbh<=0:raise ValueError
        except (ValueError,TypeError):
            messagebox.showerror("Inspector","Valores inválidos. El ancho y el alto de la hitbox deben ser mayores que cero.");return
        obj["gravity"]=gravity;obj["friction"]=friction;obj["x"]=x;obj["y"]=y
        obj["hitbox_enabled"]=bool(self.hitbox_enabled.get());obj["hitbox_offset_x"]=hox;obj["hitbox_offset_y"]=hoy;obj["hitbox_width"]=hbw;obj["hitbox_height"]=hbh
        new_name=self.inspector_name.get().strip()
        if not new_name:
            messagebox.showerror("Inspector","El objeto necesita un nombre.");return
        if any(item is not obj and str(item.get("name","")).casefold()==new_name.casefold() for item in self.scene_objects):
            messagebox.showerror("Inspector","Ya existe otro objeto con ese nombre.");return
        obj["name"]=new_name;obj["physics"]=self.physics_enabled.get();obj["collisions"]=self.collisions_enabled.get();obj["animation"]=self.object_animation_var.get();self.draw_scene();self.set_status("Propiedades aplicadas")
    def build_sprite(self):
        outer=tk.Frame(self.sprite_tab,bg=BG);outer.pack(fill="both",expand=True)
        tools=tk.Frame(outer,bg=PANEL,width=260);tools.pack(side="left",fill="y")
        tk.Label(tools,text="TALLER DE SPRITES",bg=PANEL,fg=ACCENT,font=("Segoe UI",10,"bold")).pack(padx=8,pady=6)
        toolbox=ttk.Notebook(tools);toolbox.pack(fill="both",expand=True,padx=4,pady=4)
        tab_draw=tk.Frame(toolbox,bg=PANEL);tab_frames=tk.Frame(toolbox,bg=PANEL);tab_anim=tk.Frame(toolbox,bg=PANEL);tab_files=tk.Frame(toolbox,bg=PANEL)
        toolbox.add(tab_draw,text="Dibujo");toolbox.add(tab_frames,text="Fotogramas");toolbox.add(tab_anim,text="Animación");toolbox.add(tab_files,text="Archivos")
        self.sprite_canvas=tk.Canvas(outer,bg="#18202c",width=640,height=640,highlightthickness=1,highlightbackground="#394456");self.sprite_canvas.pack(side="left",fill="both",expand=True,padx=8,pady=8)
        self.shape_start=None;self.shape_current=None
        self.sprite_canvas.bind("<Configure>",lambda e:self.draw_sprite());self.sprite_canvas.bind("<Button-1>",self.paint);self.sprite_canvas.bind("<B1-Motion>",self.paint);self.sprite_canvas.bind("<ButtonRelease-1>",self.paint_release)
        tk.Label(tab_draw,text="Paleta",bg=PANEL,fg=TEXT).pack(pady=(6,2))
        colors=["#ffffff","#000000","#ff4d4d","#ff9f43","#ffe66d","#70e000","#00d4aa","#4dabf7","#4361ee","#b5179e","#9b5de5","#8d6e63","#888888"]
        pal=tk.Frame(tab_draw,bg=PANEL);pal.pack(padx=6,pady=4)
        for i,col in enumerate(colors):tk.Button(pal,bg=col,width=2,command=lambda c=col:self.choose_color(c)).grid(row=i//4,column=i%4,padx=2,pady=2)
        tk.Button(tab_draw,text="Elegir color",command=self.pick_color,bg=PANEL2,fg=TEXT,relief="flat").pack(fill="x",padx=5,pady=2)
        for label,mode in [("🖌 Pintar","pintar"),("╱ Línea","linea"),("□ Rectángulo","rectangulo"),("⌫ Borrador","borrar"),("Rellenar","rellenar"),("Cuentagotas","cuentagotas")]:
            tk.Button(tab_draw,text=label,command=lambda m=mode:self.set_mode(m),bg=PANEL2,fg=TEXT,relief="flat").pack(fill="x",padx=5,pady=2)
        tk.Label(tab_draw,text="Tamaño de pincel",bg=PANEL,fg=TEXT).pack(pady=(6,0))
        tk.Spinbox(tab_draw,from_=1,to=8,textvariable=self.brush_size_var,width=5).pack(pady=2)
        tk.Label(tab_draw,text="Lienzo 32×32 · Pixel art",bg=PANEL,fg=MUTED).pack(padx=5,pady=5)
        tk.Label(tab_frames,text="Control de fotogramas",bg=PANEL,fg=TEXT).pack(pady=6)
        self.frame_list=tk.Listbox(tab_frames,height=8,bg=PANEL2,fg=TEXT,width=24);self.frame_list.pack(fill="both",expand=True,padx=5,pady=4)
        self.frame_list.bind("<<ListboxSelect>>",self.select_frame)
        for label,cmd in [("+ Fotograma",self.add_frame),("Duplicar",self.duplicate_frame),("Eliminar",self.delete_frame),("↑ Subir",self.move_frame_up),("↓ Bajar",self.move_frame_down),("Limpiar",self.clear_frame)]:
            tk.Button(tab_frames,text=label,command=cmd,bg=PANEL2,fg=TEXT,relief="flat").pack(fill="x",padx=5,pady=2)
        tk.Label(tab_anim,text="Animaciones del sprite",bg=PANEL,fg=TEXT).pack(pady=6)
        self.animation_combo=ttk.Combobox(tab_anim,textvariable=self.animation_var,state="readonly",width=16)
        self.animation_combo.pack(fill="x",padx=5,pady=3);self.animation_combo.bind("<<ComboboxSelected>>",self.change_animation)
        for label,cmd in [("+ Animación",self.create_animation),("Renombrar",self.rename_animation),("▶ Reproducir / detener",self.toggle_animation)]:
            tk.Button(tab_anim,text=label,command=cmd,bg=PANEL2,fg=TEXT,relief="flat").pack(fill="x",padx=5,pady=3)
        row=tk.Frame(tab_anim,bg=PANEL);row.pack(fill="x",padx=5,pady=3)
        tk.Label(row,text="Velocidad (FPS)",bg=PANEL,fg=TEXT).pack(side="left");self.fps=tk.StringVar(value="8");tk.Spinbox(row,from_=1,to=60,textvariable=self.fps,width=5,command=self.store_animation_fps).pack(side="right")
        self.fps.trace_add("write",lambda *_:self.store_animation_fps())
        self.loop_var=tk.BooleanVar(value=True)
        tk.Checkbutton(tab_anim,text="Repetir en bucle",variable=self.loop_var,command=self.store_animation_loop,bg=PANEL,fg=TEXT,selectcolor=PANEL2).pack(anchor="w",padx=5,pady=3)
        tk.Label(tab_anim,text="Cada animación conserva su propia velocidad.",bg=PANEL,fg=MUTED,wraplength=230).pack(anchor="w",padx=5,pady=3)
        self.onion_var=tk.BooleanVar(value=False)
        tk.Checkbutton(tab_anim,text="Piel de cebolla",variable=self.onion_var,command=self.draw_sprite,bg=PANEL,fg=TEXT,selectcolor=PANEL2,activebackground=PANEL).pack(anchor="w",padx=5,pady=4)
        tk.Label(tab_files,text="Importar y exportar",bg=PANEL,fg=TEXT).pack(pady=6)
        tk.Label(tab_files,text="Resolución de salida",bg=PANEL,fg=TEXT).pack(pady=(4,0))
        self.sprite_output_size=tk.StringVar(value="32×32")
        ttk.Combobox(tab_files,textvariable=self.sprite_output_size,state="readonly",values=("16×16","32×32","64×64","128×128"),width=12).pack(fill="x",padx=5,pady=2)
        tk.Label(tab_files,text="Tipo de sprite",bg=PANEL,fg=TEXT).pack(pady=(4,0))
        self.sprite_role_var=tk.StringVar(value="Jugador")
        ttk.Combobox(tab_files,textvariable=self.sprite_role_var,state="readonly",values=("Jugador","Suelo","Pared","Decoración","Interacción"),width=15).pack(fill="x",padx=5,pady=2)
        tk.Label(tab_files,text="El PNG se exporta con este tamaño (dibujo base 32×32).",bg=PANEL,fg=MUTED,wraplength=230).pack(padx=5,pady=3)
        for label,cmd in [("Importar imagen",self.import_sprite),("Crear sprite predeterminado",self.sprite_presets),("Biblioteca predeterminada",self.abrir_biblioteca_predeterminada),("Añadir sprite dibujado a escena",self.add_current_sprite_to_scene),("Exportar PNG",self.export_sprite),("Exportar atlas",self.export_atlas)]:
            tk.Button(tab_files,text=label,command=cmd,bg=PANEL2,fg=TEXT,relief="flat").pack(fill="x",padx=5,pady=3)
        self.animation_combo["values"]=list(self.sprite_animations)
        self.refresh_frames();self.draw_sprite()

    def store_animation_fps(self):
        if not hasattr(self,"fps") or not hasattr(self,"animation_fps"):return
        try:value=max(1,min(60,int(float(self.fps.get()))))
        except (ValueError,TypeError):return
        self.animation_fps[self.current_animation]=value

    def store_animation_loop(self):
        if hasattr(self,"loop_var"):self.animation_loop=bool(self.loop_var.get())

    def change_animation(self,e=None):
        if self.playing:self.playing=False
        self.store_animation_fps()
        name=self.animation_var.get();self.sprite_animations.setdefault(name,[self.blank_frame()]);self.animation_fps.setdefault(name,8);self.current_animation=name;self.frames=self.sprite_animations[name];self.frame_index=0
        self.fps.set(str(self.animation_fps[name]));self.refresh_frames();self.draw_sprite()
        if hasattr(self,"animation_combo"):self.animation_combo["values"]=list(self.sprite_animations)
        if hasattr(self,"object_animation_combo"):self.object_animation_combo["values"]=list(self.sprite_animations)

    def rename_animation(self):
        old=self.current_animation
        name=simpledialog.askstring("Renombrar animación","Nuevo nombre:",initialvalue=old,parent=self)
        if not name:return
        name=name.strip()
        if not name or (name in self.sprite_animations and name!=old):
            messagebox.showwarning("Animación","Nombre vacío o repetido.");return
        self.sprite_animations[name]=self.sprite_animations.pop(old)
        self.animation_fps[name]=self.animation_fps.pop(old,self.animation_fps.get(old,8))
        self.current_animation=name;self.animation_var.set(name)
        if hasattr(self,"animation_combo"):self.animation_combo["values"]=list(self.sprite_animations)
        self.set_status("Animación renombrada: "+name)
    def create_animation(self):
        name=simpledialog.askstring("Nueva animación","Nombre de animación:")
        if not name:return
        name=name.strip()
        if name in self.sprite_animations:messagebox.showinfo("Animación","Ya existe.");return
        self.sprite_animations[name]=[self.blank_frame()];self.animation_fps[name]=8;self.animation_var.set(name);self.change_animation()
    def sprite_presets(self):
        name=simpledialog.askstring("Sprites prediseñados","Personaje, Slime, Moneda, Corazón, Cubo o Poción")
        if not name:return
        name=name.strip().lower();f=self.blank_frame();col=self.pixel_color
        if name in ("personaje","jugador","player"):
            for y in range(10,25):
                for x in range(10,22):f[y][x]=col
            for y in range(4,11):
                for x in range(11,21):f[y][x]="#ffe0bd"
            f[7][13]=f[7][18]="#222222";f[23][10]=f[23][21]="#222222"
        elif name=="slime":
            for y in range(10,27):
                for x in range(5,27):
                    if (x-16)**2+(y-19)**2<125:f[y][x]=col
            f[18][12]=f[18][20]="#ffffff";f[19][12]=f[19][20]="#222222"
        elif name in ("moneda","coin"):
            for y in range(5,27):
                for x in range(8,24):
                    if (x-16)**2+(y-16)**2<100:f[y][x]=col
        elif name in ("corazón","corazon"):
            for y in range(7,24):
                for x in range(5,27):
                    if ((x-10)**2+(y-11)**2<45 and x<16) or ((x-22)**2+(y-11)**2<45 and x>=16) or (y>=12 and y<23 and 8<=x<=23):f[y][x]=col
        elif name=="cubo":
            for y in range(7,25):
                for x in range(7,25):f[y][x]=col
        elif name in ("poción","pocion"):
            for y in range(12,26):
                for x in range(10,22):f[y][x]=col
            for y in range(6,13):
                for x in range(13,19):f[y][x]="#bbbbbb"
        else:messagebox.showinfo("Preset","No reconocí ese nombre.");return
        self.frames=[f];self.frame_index=0;self.refresh_frames();self.draw_sprite();self.set_status("Preset listo para editar")
    def toggle_animation(self):
        if self.playing:self.playing=False;self.set_status("Animación detenida");return
        if len(self.frames)>1 and self.frame_index>=len(self.frames)-1:self.frame_index=0
        self.playing=True;self.animate()
    def animate(self):
        if not self.playing:return
        if self.frame_index>=len(self.frames)-1:
            if self.loop_var.get():self.frame_index=0
            else:
                self.playing=False;self.refresh_frames();self.draw_sprite();self.set_status("Animación finalizada");return
        else:self.frame_index+=1
        self.refresh_frames();self.draw_sprite()
        try:delay=max(16,int(1000/max(1,min(60,float(self.fps.get())))))
        except (ValueError,TypeError):delay=125
        self.after(delay,self.animate)
    def set_mode(self,m):self.paint_mode=m
    def choose_color(self,c):self.pixel_color=c
    def pick_color(self):
        c=colorchooser.askcolor(color=self.pixel_color,title="Color del pincel")[1]
        if c:self.pixel_color=c
    def draw_sprite(self):
        c=self.sprite_canvas;c.delete("all");w=max(c.winfo_width(),300);h=max(c.winfo_height(),300);size=min(w,h)-36;cell=size/32;x0=(w-size)/2;y0=(h-size)/2
        self.cells={"cell":cell,"x":x0,"y":y0}
        if self.onion_var.get() and self.frame_index>0:
            for oy,row in enumerate(self.frames[self.frame_index-1]):
                for ox,col in enumerate(row):
                    if col!="#00000000":c.create_rectangle(x0+ox*cell,y0+oy*cell,x0+(ox+1)*cell,y0+(oy+1)*cell,fill=col,outline="",stipple="gray50")
        for y,row in enumerate(self.frames[self.frame_index]):
            for x,col in enumerate(row):
                x1=x0+x*cell;y1=y0+y*cell
                c.create_rectangle(x1,y1,x1+cell,y1+cell,fill="#303847" if (x+y)%2 else "#252d3a",outline="#394456",width=.3)
                if col!="#00000000":c.create_rectangle(x1+1,y1+1,x1+cell-1,y1+cell-1,fill=col,outline="")
        if self.shape_start is not None and self.shape_current is not None and self.paint_mode in ("linea","rectangulo"):
            for px,py in self._shape_points(self.shape_start,self.shape_current,self.paint_mode):
                c.create_rectangle(x0+px*cell,y0+py*cell,x0+(px+1)*cell,y0+(py+1)*cell,outline=self.pixel_color,width=2)
        c.create_text(w/2,14,text=f"Fotograma {self.frame_index+1} · 32×32",fill=MUTED)
    def paint(self,e):
        if not self.cells:return
        cell=self.cells["cell"];x=int((e.x-self.cells["x"])/cell);y=int((e.y-self.cells["y"])/cell)
        if not (0<=x<32 and 0<=y<32):return
        frame=self.frames[self.frame_index]
        if self.paint_mode=="cuentagotas":self.pixel_color=frame[y][x];self.paint_mode="pintar";return
        if self.paint_mode=="rellenar":self.bucket_fill(x,y,frame[y][x],self.pixel_color);self.draw_sprite();return
        if self.paint_mode in ("linea","rectangulo"):
            if self.shape_start is None:self.shape_start=(x,y)
            self.shape_current=(x,y);self.draw_sprite();return
        self.put_brush(x,y);self.draw_sprite()
    def _shape_points(self,start,end,mode):
        x0,y0=start;x1,y1=end
        if mode=="rectangulo":
            return [(x,y) for x in range(min(x0,x1),max(x0,x1)+1) for y in (min(y0,y1),max(y0,y1))]+[(x,y) for y in range(min(y0,y1)+1,max(y0,y1)) for x in (min(x0,x1),max(x0,x1))]
        points=[];dx=abs(x1-x0);dy=abs(y1-y0);sx=1 if x0<x1 else -1;sy=1 if y0<y1 else -1;err=dx-dy
        while True:
            points.append((x0,y0))
            if x0==x1 and y0==y1:break
            e2=2*err
            if e2>-dy:err-=dy;x0+=sx
            if e2<dx:err+=dx;y0+=sy
        return points
    def paint_release(self,e=None):
        if self.paint_mode in ("linea","rectangulo") and self.shape_start is not None:
            end=self.shape_current or self.shape_start
            for x,y in self._shape_points(self.shape_start,end,self.paint_mode):
                self.frames[self.frame_index][y][x]=self.pixel_color
        self.shape_start=None;self.shape_current=None;self.draw_sprite()
    def put_brush(self,x,y):
        col="#00000000" if self.paint_mode=="borrar" else self.pixel_color;radius=max(0,self.brush_size_var.get()-1)
        for yy in range(max(0,y-radius),min(32,y+radius+1)):
            for xx in range(max(0,x-radius),min(32,x+radius+1)):self.frames[self.frame_index][yy][xx]=col
    def bucket_fill(self,x,y,old,new):
        if old==new:return
        stack=[(x,y)];seen=set()
        while stack:
            px,py=stack.pop()
            if (px,py) in seen or not (0<=px<32 and 0<=py<32):continue
            seen.add((px,py))
            if self.frames[self.frame_index][py][px]!=old:continue
            self.frames[self.frame_index][py][px]=new
            stack.extend([(px+1,py),(px-1,py),(px,py+1),(px,py-1)])
    def clear_frame(self):self.frames[self.frame_index]=self.blank_frame();self.draw_sprite()
    def refresh_frames(self):
        self.frame_list.delete(0,"end")
        for i in range(len(self.frames)):self.frame_list.insert("end",f"Fotograma {i+1}")
        self.frame_list.selection_set(self.frame_index)
    def select_frame(self,e=None):
        sel=self.frame_list.curselection()
        if sel:self.frame_index=sel[0];self.draw_sprite()
    def add_frame(self):self.frames.append(self.blank_frame());self.frame_index=len(self.frames)-1;self.refresh_frames();self.draw_sprite()
    def move_frame_up(self):
        i=self.frame_index
        if i>0:self.frames[i-1],self.frames[i]=self.frames[i],self.frames[i-1];self.frame_index-=1;self.refresh_frames();self.draw_sprite()
    def move_frame_down(self):
        i=self.frame_index
        if i<len(self.frames)-1:self.frames[i+1],self.frames[i]=self.frames[i],self.frames[i+1];self.frame_index+=1;self.refresh_frames();self.draw_sprite()
    def duplicate_frame(self):self.frames.append([r[:] for r in self.frames[self.frame_index]]);self.frame_index=len(self.frames)-1;self.refresh_frames();self.draw_sprite()
    def delete_frame(self):
        if len(self.frames)<=1:return
        del self.frames[self.frame_index];self.frame_index=max(0,self.frame_index-1);self.refresh_frames();self.draw_sprite()
    def ruta_paquete_recursos(self):
        base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
        return base / "studio_pc" / "assets" / "recursos_predeterminados.zip"

    def abrir_biblioteca_predeterminada(self):
        paquete = self.ruta_paquete_recursos()
        if not paquete.exists():
            messagebox.showwarning("Biblioteca predeterminada", "No se encontró el paquete integrado de recursos.")
            return
        ventana = tk.Toplevel(self); ventana.title("Biblioteca predeterminada de BlockForge")
        ventana.geometry("520x560"); ventana.configure(bg=BG)
        tk.Label(ventana,text="ANIMACIONES DE PERSONAJE",bg=BG,fg=ACCENT,font=("Segoe UI",11,"bold")).pack(anchor="w",padx=14,pady=(14,6))
        for etiqueta, clave in [("Reposo","idle"),("Correr","run"),("Saltar","jump"),("Caer","fall"),("Herido","hurt"),("Hablar","talk"),("Morir","die")]:
            tk.Button(ventana,text=etiqueta,command=lambda k=clave,n=etiqueta:self.cargar_animacion_predeterminada(k,n,paquete,ventana),bg=PANEL2,fg=TEXT,relief="flat",anchor="w").pack(fill="x",padx=14,pady=3)
        tk.Label(ventana,text="SUELOS Y TERRENOS",bg=BG,fg=ACCENT,font=("Segoe UI",11,"bold")).pack(anchor="w",padx=14,pady=(18,6))
        for material in ["cesped","tierra","cemento","arena"]:
            tk.Button(ventana,text="Importar suelo: "+material.capitalize(),command=lambda m=material:self.importar_suelo_predeterminado(m,paquete),bg=PANEL2,fg=TEXT,relief="flat",anchor="w").pack(fill="x",padx=14,pady=3)
        tk.Label(ventana,text="Las animaciones se cargan como fotogramas editables. Los suelos se copian a Recursos/Suelos del proyecto.",bg=BG,fg=SUAVE,wraplength=470,justify="left").pack(anchor="w",padx=14,pady=16)

    def cargar_animacion_predeterminada(self, clave, etiqueta, paquete, ventana=None):
        if Image is None:
            messagebox.showerror("Biblioteca","No está disponible el lector de imágenes.");return
        try:
            with zipfile.ZipFile(paquete) as archivo:
                prefijo="sprites/"+clave+"/"
                meta=json.loads(archivo.read(prefijo+clave+".json").decode("utf-8"))
                hoja=Image.open(archivo.open(prefijo+clave+"_sheet.webp")).convert("RGBA")
                ancho=int(meta["frame_width"]);alto=int(meta["frame_height"]);cantidad=int(meta["frames"]);fotogramas=[]
                for indice in range(cantidad):
                    cuadro=hoja.crop((indice*ancho,0,(indice+1)*ancho,alto)).resize((32,32),Image.Resampling.NEAREST)
                    matriz=self.blank_frame()
                    for y in range(32):
                        for x in range(32):
                            r,g,b,a=cuadro.getpixel((x,y))
                            matriz[y][x]=f"#{r:02x}{g:02x}{b:02x}" if a else "#00000000"
                    fotogramas.append(matriz)
            self.current_animation=etiqueta;self.sprite_animations[etiqueta]=fotogramas
            imported_fps=max(1,min(60,int(meta.get("fps",12))))
            self.animation_fps[etiqueta]=imported_fps
            self.animation_var.set(etiqueta);self.frames=fotogramas;self.frame_index=0;self.fps.set(str(imported_fps))
            self.refresh_frames();self.draw_sprite();self.bottom_dock.select(self.sprite_tab)
            self.set_status("Animación cargada: "+etiqueta+" · "+str(len(fotogramas))+" fotogramas")
            if ventana and ventana.winfo_exists():ventana.destroy()
        except Exception as ex:
            messagebox.showerror("Biblioteca","No se pudo cargar la animación: "+str(ex))

    def importar_suelo_predeterminado(self, material, paquete):
        if not self.project:
            messagebox.showinfo("Importar suelo","Primero crea o abre un proyecto.");return
        destino=self.project/"Recursos"/"Suelos"/material
        try:
            destino.mkdir(parents=True,exist_ok=True)
            with zipfile.ZipFile(paquete) as archivo:
                prefijo="suelos/"+material+"/"
                nombres=[n for n in archivo.namelist() if n.startswith(prefijo) and not n.endswith("/")]
                for nombre in nombres:
                    salida=destino/Path(nombre).name;salida.write_bytes(archivo.read(nombre))
                    if salida.suffix.lower() in (".webp",".png"):self.add_asset(str(salida),"suelo")
            self.set_status("Suelo "+material+" importado en Recursos/Suelos")
            messagebox.showinfo("Suelo importado","El conjunto de "+material+" se copió al proyecto.")
        except Exception as ex:
            messagebox.showerror("Importar suelo","No se pudo importar: "+str(ex))

    def add_current_sprite_to_scene(self):
        if Image is None:
            messagebox.showerror("Sprites","No está disponible el editor de imágenes.");return
        if not self.project:
            messagebox.showinfo("Sprites","Primero crea o abre un proyecto para guardar el sprite.");return
        try:
            folder=self.project/"Recursos"/"Sprites";folder.mkdir(parents=True,exist_ok=True)
            base=self.current_animation.replace(" ","_")
            try:output_size=int(self.sprite_output_size.get().split("×")[0])
            except (ValueError,AttributeError):output_size=32
            output_size=max(8,min(512,output_size));role=self.sprite_role_var.get()
            if role not in ("Jugador","Suelo","Pared","Decoración","Interacción"):role="Decoración"
            path=folder/(base+".png")
            im=Image.new("RGBA",(32,32),(0,0,0,0))
            for y,row in enumerate(self.frames[self.frame_index]):
                for x,col in enumerate(row):
                    if col!="#00000000" and isinstance(col,str) and len(col)==7:im.putpixel((x,y),tuple(bytes.fromhex(col[1:]))+(255,))
            if output_size!=32:im=im.resize((output_size,output_size),Image.Resampling.NEAREST)
            im.save(path)
            name=base;used={str(o.get("name","")).casefold() for o in self.scene_objects};n=2
            while name.casefold() in used:name=f"{base}_{n}";n+=1
            player=role=="Jugador";solid=role in ("Suelo","Pared")
            obj={"name":name,"x":80+len(self.scene_objects)*36,"y":100+len(self.scene_objects)*24,
                 "size":output_size,"color":"#4777b6","physics":player,"gravity":980 if player else 0,"friction":5,
                 "collisions":player or solid,"sprite_role":role,"sprite":str(path),"animation":self.current_animation,
                 "visible":True,"hitbox_enabled":False}
            self.scene_objects.append(obj);self.selected_object=len(self.scene_objects)-1
            self.add_asset(str(path),"sprite");self.load_object_inspector(obj);self.refresh_object_hierarchy();self.draw_scene()
            self.tabs.select(self.scene_tab);self.set_status(f"Sprite añadido a escena · {role} · {output_size}×{output_size}")
        except (OSError,ValueError) as exc:messagebox.showerror("Sprites","No se pudo añadir el sprite: "+str(exc))

    def import_sprite(self):
        if Image is None:messagebox.showerror("Falta Pillow","Instala Pillow para importar imágenes.");return
        path=filedialog.askopenfilename(title="Importar sprite",filetypes=[("Imágenes","*.png *.gif *.bmp *.jpg *.jpeg"),("Todos","*.*")])
        if not path:return
        try:
            path=self.copiar_recurso_al_proyecto(path,"sprite")
            source=Image.open(path);loaded=[]
            for fi in range(getattr(source,"n_frames",1)):
                source.seek(fi);im=source.convert("RGBA").resize((32,32),Image.Resampling.NEAREST);frame=self.blank_frame()
                for y in range(32):
                    for x in range(32):
                        rr,gg,bb,aa=im.getpixel((x,y));frame[y][x]=f"#{rr:02x}{gg:02x}{bb:02x}" if aa else "#00000000"
                loaded.append(frame)
            self.frames=loaded or [self.blank_frame()];self.frame_index=0;self.sprite_animations[self.current_animation]=self.frames;self.refresh_frames();self.draw_sprite();self.add_asset(path,"sprite")
            self.tabs.select(self.scene_tab);self.add_current_sprite_to_scene()
        except Exception as ex:messagebox.showerror("Importación fallida",str(ex))

    def export_sprite(self):
        if Image is None:messagebox.showerror("Falta Pillow","Instala Pillow para exportar PNG.");return
        path=filedialog.asksaveasfilename(defaultextension=".png",filetypes=[("PNG","*.png")])
        if not path:return
        im=Image.new("RGBA",(32,32),(0,0,0,0))
        for y,row in enumerate(self.frames[self.frame_index]):
            for x,col in enumerate(row):
                if col!="#00000000":im.putpixel((x,y),tuple(bytes.fromhex(col[1:]))+(255,))
        im.save(path);self.set_status("Sprite exportado: "+path)
    def export_atlas(self):
        if Image is None:messagebox.showerror("Falta Pillow","Instala Pillow para exportar atlas.");return
        path=filedialog.asksaveasfilename(defaultextension=".png",filetypes=[("PNG","*.png")])
        if not path:return
        atlas=Image.new("RGBA",(32*len(self.frames),32),(0,0,0,0))
        for index,frame in enumerate(self.frames):
            im=Image.new("RGBA",(32,32),(0,0,0,0))
            for y,row in enumerate(frame):
                for x,col in enumerate(row):
                    if col!="#00000000":im.putpixel((x,y),tuple(bytes.fromhex(col[1:]))+(255,))
            atlas.paste(im,(index*32,0))
        atlas.save(path)
        metadata={"fps":int(self.fps.get()),"frame_width":32,"frame_height":32,"frame_count":len(self.frames),"layout":"horizontal"}
        Path(path).with_suffix(".json").write_text(json.dumps(metadata,ensure_ascii=False,indent=2),encoding="utf-8")
        self.set_status("Atlas y metadatos exportados")
    def build_code(self):
        head=tk.Frame(self.code_tab,bg=PANEL);head.pack(fill="x")
        tk.Label(head,text="GRAFISRIPT · BIBLIOTECA DE SCRIPTS",bg=PANEL,fg=ACCENT,font=("Segoe UI",10,"bold")).pack(side="left",padx=8)
        self.script_choice=tk.StringVar(value="Principal")
        self.script_combo=ttk.Combobox(head,textvariable=self.script_choice,state="readonly",width=18)
        self.script_combo.pack(side="left",padx=4);self.script_combo.bind("<<ComboboxSelected>>",self.change_script)
        for label,cmd in [("+ Nuevo",self.new_script),("Abrir archivo",self.open_script_file),("Renombrar",self.rename_script),("Eliminar",self.delete_script),("Guardar",self.save_script),("Pantalla grande",self.open_large_script_editor),("Terminal: mostrar/ocultar",self.toggle_terminal)]:
            tk.Button(head,text=label,command=cmd,bg=PANEL2,fg=TEXT,relief="flat").pack(side="left",padx=3,pady=3)
        # Terminal pack first so the expandable editor cannot push its output off-screen.
        self.terminal_frame=tk.Frame(self.code_tab,bg=PANEL)
        terminal_head=tk.Frame(self.terminal_frame,bg=PANEL);terminal_head.pack(fill="x")
        tk.Label(terminal_head,text="TERMINAL / RESULTADO / DIAGNÓSTICOS",bg=PANEL,fg=ACCENT).pack(side="left",padx=5)
        tk.Button(terminal_head,text="Limpiar",command=self.clear_script_output,bg=PANEL2,fg=TEXT,relief="flat").pack(side="right",padx=4)
        tk.Button(terminal_head,text="▶ Ejecutar script",command=self.run_code,bg=PANEL2,fg=TEXT,relief="flat").pack(side="right",padx=4)
        output_box=tk.Frame(self.terminal_frame,bg=PANEL);output_box.pack(fill="x",padx=5,pady=(0,4))
        self.output=tk.Text(output_box,height=7,bg="#0c1016",fg=GREEN,font=("Consolas",10),wrap="word",state="disabled")
        output_scroll=ttk.Scrollbar(output_box,orient="vertical",command=self.output.yview)
        self.output.configure(yscrollcommand=output_scroll.set)
        self.output.pack(side="left",fill="both",expand=True);output_scroll.pack(side="right",fill="y")
        self.terminal_frame.pack(fill="x",side="bottom")
        pane=tk.PanedWindow(self.code_tab,orient="horizontal",bg=BG,sashwidth=5);pane.pack(fill="both",expand=True)
        left=tk.Frame(pane,bg=PANEL,width=165);right=tk.Frame(pane,bg="#10141c")
        pane.add(left,minsize=145);pane.add(right)
        tk.Label(left,text="COMANDOS",bg=PANEL,fg=ACCENT,font=("Segoe UI",10,"bold")).pack(anchor="w",padx=10)
        nl=chr(10)
        snippets={"Mostrar":'Mostrar "Texto"',"Variable":"Crear variable Nombre = 10","Condición":"Si Nombre > 0 entonces"+nl+'    Mostrar "Correcto"'+nl+"Fin_si","Bucle":"Repetir 5 veces"+nl+'    Mostrar "Hola"'+nl+"Fin_repetir","Lista":'Crear lista Elementos = ["A", "B"]'}
        for title,code in snippets.items():tk.Button(left,text=title,command=lambda c=code:self.insert_code(c),bg=PANEL2,fg=TEXT,relief="flat").pack(fill="x",padx=5,pady=2)
        self.code=tk.Text(right,bg="#10141c",fg="#d8e4f2",insertbackground="white",font=("Consolas",12),wrap="none",undo=True)
        self.code.pack(fill="both",expand=True);self.code.insert("1.0",START_CODE)
        self._setup_grafisript_highlighting(self.code)
        self.scripts={"Principal":START_CODE};self.current_script="Principal"
        self.refresh_script_selector()
        if hasattr(self,"object_script_combo"):self.refresh_scripts_panel()

    def open_large_script_editor(self):
        self._sync_current_script()
        window=tk.Toplevel(self);window.title("Grafisript · Pantalla grande · "+self.current_script)
        window.geometry("1050x720");window.minsize(650,420);window.configure(bg=BG)
        top=tk.Frame(window,bg=PANEL);top.pack(fill="x")
        tk.Label(top,text="SCRIPT: "+self.current_script,bg=PANEL,fg=ACCENT,font=("Segoe UI",10,"bold")).pack(side="left",padx=10,pady=8)
        editor=tk.Text(window,bg="#10141c",fg="#d8e4f2",insertbackground="white",font=("Consolas",13),wrap="none",undo=True)
        editor.pack(fill="both",expand=True,padx=6,pady=6);editor.insert("1.0",self.scripts.get(self.current_script,""))
        def sync_back():
            content=editor.get("1.0","end-1c")
            self.scripts[self.current_script]=content
            self.code.delete("1.0","end");self.code.insert("1.0",content)
        tk.Button(top,text="Aplicar y volver",command=lambda:(sync_back(),window.destroy()),bg=PANEL2,fg=TEXT,relief="flat").pack(side="right",padx=8,pady=4)
        window.protocol("WM_DELETE_WINDOW",lambda:(sync_back(),window.destroy()))
        editor.focus_set()
        self.set_status("Editor Grafisript ampliado abierto")
    def refresh_script_selector(self):
        if not hasattr(self,"script_combo"):return
        self.script_combo["values"]=list(self.scripts)
        self.script_choice.set(self.current_script)

    def _sync_current_script(self):
        if hasattr(self,"code") and self.current_script:
            source=self.code.get("1.0","end-1c")
            self.scripts[self.current_script]=source
            if hasattr(self,"script_panel_editor"):
                current=self.script_panel_editor.get("1.0","end-1c")
                if current!=source:
                    self.script_panel_editor.delete("1.0","end")
                    self.script_panel_editor.insert("1.0",source)

    def _sync_active_script_editor(self):
        if (hasattr(self,"tabs") and hasattr(self,"scripts_tab")
                and self.tabs.select()==str(self.scripts_tab)):
            self._sync_scripts_panel()
        else:
            self._sync_current_script()

    def change_script(self,event=None):
        target=self.script_choice.get()
        if target not in self.scripts or target==self.current_script:return
        self._sync_current_script();self.current_script=target
        self.code.delete("1.0","end");self.code.insert("1.0",self.scripts[target])
        if hasattr(self,"script_panel_editor"):
            self.script_panel_editor.delete("1.0","end");self.script_panel_editor.insert("1.0",self.scripts[target])

    def new_script(self):
        self._sync_active_script_editor()
        name=simpledialog.askstring("Nuevo script","Nombre del script (sin extensión):",parent=self)
        if not name:return
        name=name.strip()
        if not name or any(c in name for c in '/\\:*?"<>|') or name in self.scripts:
            messagebox.showwarning("Scripts","Nombre vacío, no válido o repetido.");return
        selected=self.get_selected_object()
        if selected and "\n" not in str(selected.get("name","")):
            target=str(selected.get("name","Jugador"))
            self.scripts[name]=(
                "# Comportamiento del objeto "+target+"\n"
                "# Asigna este script al objeto seleccionado y prueba la escena.\n"
                "Funcion Actualizar(delta)\n"
                "    Si Tecla_Derecha entonces\n"
                f"        Velocidad {target} = 220, 0\n"
                "    Si_no\n"
                "        Si Tecla_Izquierda entonces\n"
                f"            Velocidad {target} = -220, 0\n"
                "        Si_no\n"
                f"            Velocidad {target} = 0, 0\n"
                "        Fin_si\n"
                "    Fin_si\n"
                "    Si Tecla_Saltar entonces\n"
                f"        Saltar {target} = 420\n"
                "    Fin_si\n"
                "Fin_funcion"
            )
        else:
            self.scripts[name]="# Selecciona un objeto, crea su comportamiento con Actualizar(delta) y asígnale este script.\n"
        self.current_script=name
        self.code.delete("1.0","end");self.code.insert("1.0",self.scripts[name])
        if hasattr(self,"script_panel_editor"):
            self.script_panel_editor.delete("1.0","end");self.script_panel_editor.insert("1.0",self.scripts[name])
        self.refresh_script_selector();self.refresh_scripts_panel()
        self.set_status("Script creado · plantilla de juego lista para el objeto seleccionado")

    def rename_script(self):
        self._sync_active_script_editor()
        name=simpledialog.askstring("Renombrar script","Nuevo nombre:",initialvalue=self.current_script,parent=self)
        if not name:return
        name=name.strip()
        if not name or any(c in name for c in '/\\:*?"<>|') or (name in self.scripts and name!=self.current_script):
            messagebox.showwarning("Scripts","Nombre no válido o repetido.");return
        previous=self.current_script
        content=self.scripts.pop(previous);self.scripts[name]=content;self.current_script=name
        for scene in self.scenes:
            for obj in scene.get("objects",[]):
                if obj.get("attached_script")==previous:obj["attached_script"]=name
        self.refresh_script_selector();self.refresh_scripts_panel()
        self.set_status("Script renombrado y referencias actualizadas: "+name)

    def delete_script(self):
        self._sync_active_script_editor()
        if len(self.scripts)<=1:
            messagebox.showinfo("Scripts","Debe quedar al menos un script.");return
        if not messagebox.askyesno("Eliminar script","¿Eliminar "+self.current_script+"?"):return
        deleted=self.current_script
        del self.scripts[deleted]
        for scene in self.scenes:
            for obj in scene.get("objects",[]):
                if obj.get("attached_script")==deleted:
                    obj.pop("attached_script",None);obj["script_enabled"]=False
        self.current_script=next(iter(self.scripts))
        self.code.delete("1.0","end");self.code.insert("1.0",self.scripts[self.current_script])
        if hasattr(self,"script_panel_editor"):
            self.script_panel_editor.delete("1.0","end");self.script_panel_editor.insert("1.0",self.scripts[self.current_script])
        self.refresh_script_selector();self.refresh_scripts_panel()
        self.set_status("Script eliminado y referencias retiradas de los objetos")

    def open_script_file(self):
        path=filedialog.askopenfilename(title="Abrir script de Grafisript",filetypes=[("Scripts Grafisript","*.grafi"),("Todos los archivos","*.*")])
        if not path:return
        try:
            name=Path(path).stem;content=Path(path).read_text(encoding="utf-8")
            if name in self.scripts and not messagebox.askyesno("Abrir script","Ya existe un script con ese nombre. ¿Reemplazarlo?"):return
            self._sync_active_script_editor();self.scripts[name]=content;self.current_script=name
            self.code.delete("1.0","end");self.code.insert("1.0",content)
            if hasattr(self,"script_panel_editor"):
                self.script_panel_editor.delete("1.0","end");self.script_panel_editor.insert("1.0",content)
            self.refresh_script_selector()
            self.set_status("Script abierto: "+path)
        except (OSError,UnicodeError) as exc:
            messagebox.showerror("Abrir script",str(exc))

    def save_script(self):
        self._sync_active_script_editor()
        obj=self.get_selected_object()
        if obj is not None and self.current_script in self.scripts:
            obj["attached_script"]=self.current_script;obj["script_enabled"]=True
            self._script_object_context=str(obj.get("name",""))
            self.refresh_scripts_panel()
        if not self.project:
            messagebox.showinfo("Guardar script","Primero crea o abre un proyecto.");return
        folder=self.project/"Scripts";folder.mkdir(parents=True,exist_ok=True)
        path=folder/(self.current_script+".grafi")
        path.write_text(self.scripts[self.current_script],encoding="utf-8")
        # Persistir también el vínculo del objeto y el contenido dentro del proyecto.
        if self.save_project(auto=True):
            self.set_status("Script y proyecto guardados · "+str(path))
        else:
            self.set_status("Script guardado en archivo, pero no se pudo guardar el proyecto · "+str(path))
    def toggle_terminal(self):
        if self.terminal_frame.winfo_manager():self.terminal_frame.pack_forget()
        else:self.terminal_frame.pack(fill="x")
        self.set_status("Terminal "+("oculta" if not self.terminal_frame.winfo_manager() else "visible"))

    def insert_code(self,s):self.code.insert("insert",s+"\n")
    def clear_script_output(self):
        if not hasattr(self,"output"):return
        self.output.configure(state="normal")
        self.output.delete("1.0","end")
        self.output.insert("1.0","Terminal limpia. Ejecuta un script para ver sus resultados.\n")
        self.output.configure(state="disabled")

    def run_code(self):
        self._sync_active_script_editor()
        self.execute_script_console(self.scripts.get(self.current_script,""),self.current_script)

    def execute_script_console(self,source,script_name="Script",initial_variables=None):
        # Ventana de resultados persistente, con salida y variables editables.
        window=getattr(self,"script_console_window",None)
        if window is None or not window.winfo_exists():
            window=tk.Toplevel(self);window.title("Consola Grafisript · "+script_name);window.geometry("850x580");window.minsize(600,400);window.configure(bg=BG)
            self.script_console_window=window
            head=tk.Frame(window,bg=PANEL);head.pack(fill="x")
            tk.Label(head,text="CONSOLA GRAFISRIPT",bg=PANEL,fg=ACCENT,font=("Segoe UI",11,"bold")).pack(side="left",padx=10,pady=7)
            self.script_console_name=tk.StringVar(value=script_name)
            tk.Label(head,textvariable=self.script_console_name,bg=PANEL,fg=TEXT).pack(side="left",padx=8)
            tk.Button(head,text="▶ Ejecutar de nuevo",command=self.console_rerun,bg="#245a40",fg=TEXT,relief="flat").pack(side="right",padx=5,pady=4)
            tk.Button(head,text="Limpiar salida",command=self.console_clear,bg=PANEL2,fg=TEXT,relief="flat").pack(side="right",padx=5,pady=4)
            panes=tk.PanedWindow(window,orient="horizontal",bg=BG,sashwidth=5);panes.pack(fill="both",expand=True,padx=6,pady=6)
            outframe=tk.Frame(panes,bg="#10141c");varframe=tk.Frame(panes,bg=PANEL)
            panes.add(outframe,minsize=330);panes.add(varframe,minsize=240)
            tk.Label(outframe,text="SALIDA / ERRORES",bg=PANEL,fg=ACCENT).pack(anchor="w",padx=5,pady=4)
            self.script_console_output=tk.Text(outframe,bg="#0c1016",fg=GREEN,font=("Consolas",10),wrap="word",state="disabled")
            scroll=ttk.Scrollbar(outframe,orient="vertical",command=self.script_console_output.yview);self.script_console_output.configure(yscrollcommand=scroll.set)
            self.script_console_output.pack(side="left",fill="both",expand=True);scroll.pack(side="right",fill="y")
            tk.Label(varframe,text="VARIABLES EDITABLES",bg=PANEL,fg=ACCENT,font=("Segoe UI",10,"bold")).pack(anchor="w",padx=7,pady=5)
            tk.Label(varframe,text="Edita valores (números, texto, listas…); pulsa aplicar y luego vuelve a ejecutar si quieres usar esos valores.",bg=PANEL,fg=MUTED,wraplength=250,justify="left").pack(anchor="w",padx=7)
            self.script_console_vars=tk.Frame(varframe,bg=PANEL);self.script_console_vars.pack(fill="both",expand=True,padx=5,pady=5)
            tk.Button(varframe,text="Aplicar variables",command=self.console_apply_variables,bg="#35445a",fg=TEXT,relief="flat").pack(fill="x",padx=6,pady=5)
        self.script_console_source=source;self.script_console_script_name=script_name
        self.script_console_initial_variables=dict(initial_variables or {})
        self.script_console_name.set(script_name)
        self.console_run_source(source,script_name,self.script_console_initial_variables)

    def console_run_source(self,source,script_name,initial_variables=None):
        self.script_console_source=source;self.script_console_script_name=script_name
        self.script_console_name.set(script_name)
        self.script_console_output.configure(state="normal");self.script_console_output.delete("1.0","end")
        self.script_console_output.insert("end",f"> Ejecutando script: {script_name}\n")
        try:
            runtime=Runtime(scene_objects=self.scene_objects,audio_player=self._play_audio_from_script)
            runtime.project_root=str(self.project or Path.cwd())
            result=runtime.run(source,initial_variables=initial_variables)
            if runtime.has_function("Al_iniciar"):
                runtime.call_function("Al_iniciar")
            runtime.variables.update({
                "Delta":1/60,"Tecla_Izquierda":False,
                "Tecla_Derecha":False,"Tecla_Saltar":False
            })
            if runtime.has_function("Actualizar"):
                parameters=runtime.functions["Actualizar"][0]
                if len(parameters)==0:runtime.call_function("Actualizar")
                elif len(parameters)==1:runtime.call_function("Actualizar",1/60)
                else:raise GrafisriptError("Actualizar acepta cero parámetros o solo delta.")
            result="\n".join(map(str,runtime.output))
            scene_by_name={str(obj.get("name","")):obj for obj in self.scene_objects}
            for name,state in runtime.objects.items():
                obj=scene_by_name.get(name)
                if obj is None:
                    obj={"name":name,"x":state.get("x",0),"y":state.get("y",0),"size":48,"color":"#4777b6","physics":True,"collisions":True}
                    self.scene_objects.append(obj);scene_by_name[name]=obj
                for key in ("x","y","sprite","visible","vx","vy","size","color","physics","collisions","gravity","friction"):
                    if key in state:obj[key]=state[key]
            self.draw_scene();self.refresh_object_hierarchy()
            if result.strip():self.script_console_output.insert("end",result+"\n")
            else:self.script_console_output.insert("end","Script ejecutado correctamente. (No usó Mostrar para imprimir texto.)\n")
            self.script_console_output.insert("end","\n✓ Ejecución finalizada; objetos sincronizados con la escena.")
            self.script_console_variables=dict(runtime.variables);self.script_console_runtime=runtime
            self.console_render_variables()
            self.script_console_output.configure(fg=GREEN)
            self.set_status("Grafisript ejecutado · consola abierta con variables")
        except Exception as ex:
            self.script_console_output.insert("end",f"\n✗ Error de Grafisript: {ex}")
            self.script_console_variables=dict(initial_variables or {});self.console_render_variables()
            self.script_console_output.configure(fg="#ff7979")
            self.set_status("Grafisript · error de ejecución")
        self.script_console_output.configure(state="disabled");self.script_console_output.see("end")

    def console_render_variables(self):
        for child in self.script_console_vars.winfo_children():child.destroy()
        self.script_console_variable_entries={}
        variables=getattr(self,"script_console_variables",{})
        if not variables:
            tk.Label(self.script_console_vars,text="(sin variables)",bg=PANEL,fg=MUTED).pack(anchor="w",pady=4);return
        for name,value in variables.items():
            row=tk.Frame(self.script_console_vars,bg=PANEL);row.pack(fill="x",pady=2)
            tk.Label(row,text=str(name),bg=PANEL,fg=TEXT,width=13,anchor="w").pack(side="left")
            entry=tk.Entry(row,bg=PANEL2,fg=TEXT,insertbackground=TEXT,width=22)
            entry.insert(0,repr(value));entry.pack(side="left",fill="x",expand=True)
            self.script_console_variable_entries[name]=entry

    def console_apply_variables(self):
        updated={}
        try:
            for name,entry in getattr(self,"script_console_variable_entries",{}).items():
                raw=entry.get().strip()
                try:value=ast.literal_eval(raw)
                except (ValueError,SyntaxError):value=raw
                updated[name]=value
            self.script_console_variables.update(updated)
            self.console_render_variables()
            self.script_console_output.configure(state="normal")
            self.script_console_output.insert("end","\n✓ Variables editadas y aplicadas al estado de consola. Pulsa Ejecutar de nuevo para ejecutar con esos valores.")
            self.script_console_output.configure(state="disabled");self.script_console_output.see("end")
            self.set_status("Variables de consola editadas")
        except Exception as exc:messagebox.showerror("Variables",str(exc),parent=self.script_console_window)

    def console_rerun(self):
        self.console_run_source(self.script_console_source,self.script_console_script_name,getattr(self,"script_console_variables",{}))

    def console_clear(self):
        self.script_console_output.configure(state="normal");self.script_console_output.delete("1.0","end");self.script_console_output.configure(state="disabled")

    def set_selected_player(self):
        obj=self.get_selected_object()
        if obj is None:
            messagebox.showinfo("Jugador","Selecciona un objeto en la escena o la jerarquía.");return
        for item in self.scene_objects:item["is_player"]=False
        obj["is_player"]=True
        self.refresh_object_hierarchy();self.draw_scene()
        self.set_status("Jugador principal asignado: "+str(obj.get("name","Objeto")))

    def build_scripts_panel(self):
        outer=tk.Frame(self.scripts_tab,bg=BG);outer.pack(fill="both",expand=True,padx=8,pady=8)
        header=tk.Frame(outer,bg=PANEL);header.pack(fill="x")
        tk.Label(header,text="GRAFISRIPT · SCRIPT DEL OBJETO SELECCIONADO",bg=PANEL,fg=ACCENT,font=("Segoe UI",11,"bold")).pack(side="left",padx=10,pady=7)
        self.object_script_choice=tk.StringVar(value="Principal")
        self.object_script_combo=ttk.Combobox(header,textvariable=self.object_script_choice,state="readonly",width=24)
        self.object_script_combo.pack(side="left",padx=5);self.object_script_combo.bind("<<ComboboxSelected>>",lambda e:self.load_scripts_panel())
        for label,command in [("+ Crear script",self.new_script),("Guardar",self.save_script),("Asignar",self.assign_script_to_object),("Quitar",self.remove_script_from_object),("▶ Consola",self.run_script_panel),("▶ Probar escena",self.start_scene_preview)]:
            tk.Button(header,text=label,command=command,bg=PANEL2,fg=TEXT,relief="flat").pack(side="left",padx=3,pady=4)
        body=tk.PanedWindow(outer,orient="horizontal",bg=BG,sashwidth=5);body.pack(fill="both",expand=True,pady=5)
        listframe=tk.Frame(body,bg=PANEL,width=210);editframe=tk.Frame(body,bg="#10141c")
        body.add(listframe,minsize=190);body.add(editframe)
        tk.Label(listframe,text="OBJETOS · script individual",bg=PANEL,fg=ACCENT).pack(anchor="w",padx=7,pady=5)
        self.script_object_tree=ttk.Treeview(listframe,show="tree",selectmode="browse");self.script_object_tree.pack(fill="both",expand=True,padx=5,pady=4)
        self.script_object_tree.bind("<<TreeviewSelect>>",self.select_script_object)
        tk.Label(editframe,text="El script mostrado pertenece al objeto seleccionado. Guarda antes de cambiar de objeto.",bg=BG,fg=MUTED).pack(anchor="w",padx=6,pady=4)
        self.script_panel_editor=tk.Text(editframe,bg="#10141c",fg="#d8e4f2",insertbackground="white",font=("Consolas",12),wrap="none",undo=True)
        self.script_panel_editor.pack(fill="both",expand=True,padx=5,pady=5);self.script_panel_editor.insert("1.0",START_CODE)
        self._setup_grafisript_highlighting(self.script_panel_editor)
        self._script_object_context=None
        self.refresh_scripts_panel()

    def refresh_scripts_panel(self):
        if not hasattr(self,"object_script_combo"):return
        self.object_script_combo["values"]=list(self.scripts)
        if self.current_script not in self.scripts:self.current_script=next(iter(self.scripts),"Principal")
        self.object_script_choice.set(self.current_script)
        self.script_object_tree.delete(*self.script_object_tree.get_children())
        for index,obj in enumerate(self.scene_objects):
            attached=obj.get("attached_script","")
            role=" ★ JUGADOR" if obj.get("is_player") else ""
            self.script_object_tree.insert("", "end",iid=str(index),text=f"{obj.get('name','Objeto')} · {attached or 'sin script'}{role}")
        if self.selected_object is not None and 0<=self.selected_object<len(self.scene_objects):
            self.script_object_tree.selection_set(str(self.selected_object));self.script_object_tree.see(str(self.selected_object))

    def _script_draft_key(self,obj):
        scene_name=str(self.scenes[self.current_scene].get("name","Escena")) if self.scenes else "Escena"
        return scene_name+"::"+str(obj.get("name","Objeto"))

    def _script_name_for_object(self,obj):
        scene_name=str(self.scenes[self.current_scene].get("name","Escena")) if self.scenes else "Escena"
        base="Objeto_"+re.sub(r"[^A-Za-z0-9_-]+","_",scene_name).strip("_")+"_"+re.sub(r"[^A-Za-z0-9_-]+","_",str(obj.get("name","Objeto"))).strip("_")
        base=base or "Objeto"
        name=base;index=2
        while name in self.scripts and obj.get("attached_script")!=name:
            name=f"{base}_{index}";index+=1
        return name

    def load_object_script_context(self,obj):
        if obj is None or not hasattr(self,"script_panel_editor"):return
        self._sync_active_script_editor()
        name=ensure_object_script(obj,self.scripts)
        self._script_object_context=str(obj.get("name",""))
        self.current_script=name
        source=self.scripts.get(name,"")
        self.script_panel_editor.delete("1.0","end");self.script_panel_editor.insert("1.0",source)
        if hasattr(self,"code"):
            self.code.delete("1.0","end");self.code.insert("1.0",source)
        self.refresh_script_selector();self.refresh_scripts_panel()

    def load_scripts_panel(self):
        target=self.object_script_choice.get()
        if target not in self.scripts:return
        self._sync_scripts_panel();self.current_script=target
        self.script_panel_editor.delete("1.0","end");self.script_panel_editor.insert("1.0",self.scripts[target])
        self.code.delete("1.0","end");self.code.insert("1.0",self.scripts[target]);self.refresh_script_selector()

    def select_script_object(self,event=None):
        selection=self.script_object_tree.selection()
        if not selection:return
        try:self.selected_object=int(selection[0])
        except (ValueError,TypeError):return
        obj=self.scene_objects[self.selected_object]
        self.load_object_inspector(obj);self.load_object_script_context(obj);self.refresh_object_hierarchy();self.draw_scene()

    def assign_script_to_object(self):
        obj=self.get_selected_object()
        if obj is None:
            messagebox.showinfo("Scripts","Selecciona primero un objeto.");return
        self._sync_scripts_panel();obj["attached_script"]=self.object_script_choice.get();obj["script_enabled"]=True
        self._script_object_context=str(obj.get("name",""))
        self.refresh_scripts_panel();self.set_status("Script "+obj["attached_script"]+" asignado a "+str(obj.get("name","objeto")))

    def remove_script_from_object(self):
        obj=self.get_selected_object()
        if obj is None:return
        self._sync_scripts_panel();obj.pop("attached_script",None);obj["script_enabled"]=False
        self.refresh_scripts_panel();self.set_status("Script retirado del objeto")

    def _sync_scripts_panel(self):
        if hasattr(self,"script_panel_editor") and self.current_script in self.scripts:
            source=self.script_panel_editor.get("1.0","end-1c")
            self.scripts[self.current_script]=source
            if hasattr(self,"code"):
                current=self.code.get("1.0","end-1c")
                if current!=source:
                    self.code.delete("1.0","end");self.code.insert("1.0",source)

    def run_script_panel(self):
        self._sync_scripts_panel()
        obj=self.get_selected_object()
        if obj is not None and obj.get("attached_script")==self.current_script:obj["script_enabled"]=True
        self.execute_script_console(self.scripts.get(self.current_script,""),self.current_script)

    def open_object_scripts(self):
        self._sync_current_script()
        self.tabs.select(self.scripts_tab);self.refresh_scripts_panel()
        obj=self.get_selected_object()
        if obj is not None:self.load_object_script_context(obj)
        else:
            self.script_panel_editor.delete("1.0","end")
            self.script_panel_editor.insert("1.0",self.scripts.get(self.current_script,""))

    def _setup_grafisript_highlighting(self, widget):
        """Color Grafisript tokens in the PC editors without changing execution."""
        palette = {
            "event": "#C792EA", "movement": "#82AAFF", "visual": "#F78C6C",
            "physics": "#FFCB6B", "audio": "#F07178", "logic": "#C3E88D",
            "variables": "#89DDFF", "strings": "#C3E88D", "numbers": "#F78C6C",
            "comments": "#697586", "operators": "#89DDFF",
        }
        for tag, color in palette.items():
            widget.tag_configure("grafi_" + tag, foreground=color)
        def highlight(_event=None):
            try:
                text = widget.get("1.0", "end-1c")
                for tag in ("event", "movement", "visual", "physics", "audio", "logic", "variables", "strings", "numbers", "comments", "operators"):
                    widget.tag_remove("grafi_" + tag, "1.0", "end")
                # Strings and comments first; commands are colored only outside them.
                for match in re.finditer(r'"(?:\\.|[^"\\])*"', text):
                    widget.tag_add("grafi_strings", "1.0+" + str(match.start()) + "c", "1.0+" + str(match.end()) + "c")
                for match in re.finditer(r'(?m)^\\s*(?:#|//).*
        head=tk.Frame(self.nodes_tab,bg=PANEL);head.pack(fill="x")
        tk.Label(head,text="GRAFI-NODOS · lógica ejecutable",bg=PANEL,fg=ACCENT,font=("Segoe UI",10,"bold")).pack(side="left",padx=8)
        for n in ["Evento","Mostrar","Variable","Condición","Movimiento","Colisión","Audio","Animación"]:
            tk.Button(head,text="+ "+n,command=lambda name=n:self.add_node(name),bg=PANEL2,fg=TEXT,relief="flat").pack(side="left",padx=2)
        tk.Button(head,text="Configurar nodo",command=self.configure_selected_node,bg="#35445a",fg=TEXT,relief="flat").pack(side="left",padx=4)
        tk.Button(head,text="▶ Ejecutar nodos",command=self.run_nodes,bg="#245a40",fg=TEXT,relief="flat").pack(side="left",padx=4)
        tk.Button(head,text="Limpiar",command=self.clear_nodes,bg=PANEL2,fg=TEXT,relief="flat").pack(side="left",padx=4)
        self.node_canvas=tk.Canvas(self.nodes_tab,bg="#111722",highlightthickness=0);self.node_canvas.pack(fill="both",expand=True)
        self.node_canvas.bind("<Button-1>",self.node_click);self.node_canvas.bind("<Double-Button-1>",lambda e:self.configure_selected_node());self.node_canvas.bind("<B1-Motion>",self.node_drag);self.node_canvas.bind("<ButtonRelease-1>",lambda e:setattr(self,"drag_node",None))
        tk.Label(self.nodes_tab,text="Selecciona un nodo y Configurar (o doble clic): elige un objeto de la escena y define su acción. Conecta nodos y ejecuta.",bg=PANEL,fg=MUTED).pack(anchor="w",padx=5)
        self.node_data=[];self.node_items=[];self.node_links=[]
        self.add_node("Evento");self.add_node("Movimiento");self.add_node("Colisión")
    def add_node(self,name):
        if not hasattr(self,"node_canvas"):return
        x=60+(len(self.node_items)%5)*210;y=70+(len(self.node_items)//5)*100
        data={"type":name,"x":x,"y":y,"target":"","action":"","value":"","value2":"","enabled":True}
        self.node_data.append(data);self.render_nodes();self.set_status("Nodo "+name+" agregado · configura el objeto y la acción")
    def render_nodes(self):
        self.node_canvas.delete("all")
        for a,b in self.node_links:
            if a<len(self.node_data) and b<len(self.node_data):
                A=self.node_data[a];B=self.node_data[b]
                self.node_canvas.create_line(A["x"]+180,A["y"]+36,B["x"],B["y"]+36,fill="#b7f36b",width=3,arrow="last",tags="link")
        self.node_items=[]
        for i,d in enumerate(self.node_data):
            x,y=d["x"],d["y"];name=d["type"];color=NODE_COLORS.get(name,"#35445a")
            box=self.node_canvas.create_rectangle(x,y,x+180,y+72,fill=color,outline="#ffe66d" if i==getattr(self,"selected_node",None) else "#6caeff",width=2)
            summary=d.get("target") or "Selecciona objeto"
            action=d.get("action") or "Configurar acción"
            label=self.node_canvas.create_text(x+90,y+28,text=name+"\n"+summary+" · "+action,fill="#f5f8ff",font=("Segoe UI",9,"bold"),width=165)
            port=self.node_canvas.create_oval(x+172,y+30,x+186,y+42,fill="#b7f36b",outline="#273444")
            self.node_items.append((box,label,port,x,y,name))
    def configure_selected_node(self):
        idx=getattr(self,"selected_node",None)
        if idx is None or idx>=len(self.node_data):
            self.set_status("Selecciona primero un nodo.");return
        data=self.node_data[idx];dialog=tk.Toplevel(self);dialog.title("Configurar nodo · "+data["type"]);dialog.configure(bg=PANEL);dialog.transient(self);dialog.grab_set()
        tk.Label(dialog,text="OBJETO DE LA ESCENA",bg=PANEL,fg=TEXT).pack(anchor="w",padx=12,pady=(10,3))
        choices=[str(o.get("name","Objeto")) for o in self.scene_objects] or ["(escena vacía)"]
        target=tk.StringVar(value=data.get("target") if data.get("target") in choices else choices[0])
        ttk.Combobox(dialog,textvariable=target,values=choices,state="readonly",width=30).pack(fill="x",padx=12)
        actions={"Evento":["Iniciar","Al ejecutar"],"Mostrar":["Mostrar","Ocultar","Alternar visibilidad"],"Variable":["Cambiar color","Cambiar tamaño","Cambiar gravedad","Cambiar fricción"],"Condición":["Si existe objeto","Si está visible","Si tiene física"],"Movimiento":["Establecer posición","Mover relativo","Establecer velocidad","Impulso"],"Colisión":["Activar colisiones","Desactivar colisiones","Rebote"],"Audio":["Reproducir sonido (ruta)","Detener sonido"],"Animación":["Elegir animación"]}
        tk.Label(dialog,text="FUNCIÓN",bg=PANEL,fg=TEXT).pack(anchor="w",padx=12,pady=(8,3))
        action=tk.StringVar(value=data.get("action") or actions.get(data["type"],["Acción"])[0])
        combo=ttk.Combobox(dialog,textvariable=action,values=actions.get(data["type"],["Acción"]),state="readonly",width=30);combo.pack(fill="x",padx=12)
        tk.Label(dialog,text="Valor / X / ruta",bg=PANEL,fg=TEXT).pack(anchor="w",padx=12,pady=(8,3))
        value=tk.StringVar(value=data.get("value",""));tk.Entry(dialog,textvariable=value,bg=PANEL2,fg=TEXT,insertbackground=TEXT).pack(fill="x",padx=12)
        tk.Label(dialog,text="Segundo valor / Y",bg=PANEL,fg=TEXT).pack(anchor="w",padx=12,pady=(8,3))
        value2=tk.StringVar(value=data.get("value2",""));tk.Entry(dialog,textvariable=value2,bg=PANEL2,fg=TEXT,insertbackground=TEXT).pack(fill="x",padx=12)
        def save():
            data.update(target=target.get(),action=action.get(),value=value.get().strip(),value2=value2.get().strip())
            self.selected_node=idx;self.render_nodes();dialog.destroy();self.set_status("Nodo configurado para "+target.get())
        tk.Button(dialog,text="Guardar configuración",command=save,bg=ACCENT,fg="#10141c",relief="flat").pack(fill="x",padx=12,pady=12)
    def node_click(self,e):
        found=self.node_canvas.find_closest(e.x,e.y)
        for i,items in enumerate(self.node_items):
            if found and found[0] in items[:3]:
                self.selected_node=i
                if found[0]==items[2]:
                    if self.node_pick is None:self.node_pick=i
                    elif self.node_pick!=i:
                        self.node_links.append((self.node_pick,i));self.node_pick=None
                self.drag_node=i;self.render_nodes()
                self.set_status("Nodo seleccionado · doble clic o Configurar nodo");return
    def node_drag(self,e):
        if self.drag_node is None:return
        i=self.drag_node
        d=self.node_data[i];d["x"]=max(0,e.x-90);d["y"]=max(0,e.y-35);self.render_nodes()
    def clear_nodes(self):
        self.node_data=[];self.node_items=[];self.node_links=[];self.selected_node=None;self.node_pick=None;self.render_nodes()
    def run_nodes(self):
        if not self.node_data:self.set_status("No hay nodos para ejecutar.");return
        # El recorrido usa conexiones, y si no hay enlaces, el orden de creación.
        order=[];outgoing={i:[] for i in range(len(self.node_data))}
        for a,b in self.node_links:
            if a in outgoing and b in outgoing:outgoing[a].append(b)
        starts=[i for i in range(len(self.node_data)) if not any(b==i for a,b in self.node_links)]
        if self.node_links:
            current=starts[0] if starts else 0;seen=set()
            while current not in seen:
                seen.add(current);order.append(current)
                if not outgoing[current]:break
                current=outgoing[current][0]
            order.extend(i for i in range(len(self.node_data)) if i not in seen)
        else:order=list(range(len(self.node_data)))
        errors=[];executed=0;skip_next=False
        for idx in order:
            d=self.node_data[idx];obj=next((o for o in self.scene_objects if str(o.get("name"))==d.get("target")),None)
            if d["type"]=="Evento" or not d.get("action"):continue
            action=d["action"];v=d.get("value","");v2=d.get("value2","")
            if d["type"]=="Condición":
                passed=(obj is not None)
                if action=="Si está visible":passed=bool(obj and obj.get("visible",True))
                elif action=="Si tiene física":passed=bool(obj and obj.get("physics",True))
                skip_next=not passed
                executed+=1
                continue
            if skip_next:skip_next=False;continue
            if obj is None:errors.append(f"Nodo {idx+1}: selecciona un objeto válido.");continue
            try:
                if action=="Mostrar":obj["visible"]=True
                elif action=="Ocultar":obj["visible"]=False
                elif action=="Alternar visibilidad":obj["visible"]=not obj.get("visible",True)
                elif action=="Establecer posición":obj["x"]=float(v);obj["y"]=float(v2)
                elif action=="Mover relativo":obj["x"]=float(obj.get("x",0))+float(v);obj["y"]=float(obj.get("y",0))+float(v2)
                elif action=="Establecer velocidad":obj["vx"]=float(v);obj["vy"]=float(v2)
                elif action=="Impulso":obj["vx"]=float(obj.get("vx",0))+float(v);obj["vy"]=float(obj.get("vy",0))+float(v2)
                elif action=="Activar colisiones":obj["collisions"]=True
                elif action=="Desactivar colisiones":obj["collisions"]=False
                elif action=="Rebote":obj["restitution"]=max(0,min(1,float(v or 0.5)))
                elif action=="Cambiar color":obj["color"]=v
                elif action=="Cambiar tamaño":obj["size"]=max(1,float(v))
                elif action=="Cambiar gravedad":obj["gravity"]=max(0,float(v))
                elif action=="Cambiar fricción":obj["friction"]=max(0,float(v))
                elif action=="Elegir animación":obj["animation"]=v
                elif action=="Reproducir sonido (ruta)":self._play_audio_from_script(v)
                elif action=="Detener sonido":self.stop_audio()
                executed+=1
            except (ValueError,TypeError) as exc:errors.append(f"Nodo {idx+1}: valor incorrecto ({exc})")
        self.draw_scene();self.refresh_object_hierarchy()
        if errors:messagebox.showwarning("Grafi-Nodos","\n".join(errors))
        self.set_status(f"Grafi-Nodos ejecutados · {executed} acciones")
    def build_assets(self):
        self.asset_tree=ttk.Treeview(self.assets_tab,columns=("tipo","ruta"),show="headings");self.asset_tree.heading("tipo",text="Tipo");self.asset_tree.heading("ruta",text="Archivo / ruta");self.asset_tree.column("tipo",width=140);self.asset_tree.pack(fill="both",expand=True,padx=12,pady=12)
        controls=tk.Frame(self.assets_tab,bg=PANEL);controls.pack(fill="x")
        for label,cmd in [("Importar sprite / imagen",self.import_asset),("Importar fondo",self.import_background),("Importar audio",self.import_audio),("Abrir carpeta",self.open_assets_folder)]:
            tk.Button(controls,text=label,command=cmd,bg=PANEL2,fg=TEXT,relief="flat").pack(side="left",padx=8)
        audio_bar=tk.Frame(self.assets_tab,bg=PANEL);audio_bar.pack(fill="x",padx=12,pady=(0,12))
        tk.Label(audio_bar,text="AUDIO",bg=PANEL,fg=ACCENT).pack(side="left",padx=6)
        tk.Button(audio_bar,text="▶ Reproducir",command=self.preview_selected_audio,bg=PANEL2,fg=TEXT,relief="flat").pack(side="left",padx=4)
        tk.Button(audio_bar,text="■ Detener",command=self.stop_audio,bg=PANEL2,fg=TEXT,relief="flat").pack(side="left",padx=4)
        tk.Label(audio_bar,text="Volumen",bg=PANEL,fg=TEXT).pack(side="left",padx=(12,3))
        tk.Scale(audio_bar,from_=0,to=100,orient="horizontal",variable=self.audio_volume,bg=PANEL,fg=TEXT,highlightthickness=0,length=130).pack(side="left")
        self.asset_tree.bind("<Double-1>",lambda e:self.preview_selected_audio())
    def add_asset(self,path,kind):
        entry={"path":path,"type":kind}
        if entry not in self.assets:
            self.assets.append(entry)
            self.asset_tree.insert("","end",values=(kind,path))
        if hasattr(self,"resource_tree"):self.filter_resource_tree()
    def filter_resource_tree(self):
        query=self.resource_search.get().strip().lower();self.resource_tree.delete(*self.resource_tree.get_children());groups={}
        for asset in self.assets:groups.setdefault(asset["type"],[]).append(asset["path"])
        for cat,paths in groups.items():
            found=[path for path in paths if not query or query in str(path).lower() or query in cat.lower()]
            if found:
                parent=self.resource_tree.insert("","end",text="📁 "+cat,open=True)
                for path in found:self.resource_tree.insert(parent,"end",text="  "+Path(str(path)).name,values=(cat,str(path)))
        if not groups:self.resource_tree.insert("","end",text="(Sin recursos importados)")
    def select_resource(self,e=None):
        sel=self.resource_tree.selection()
        if sel:
            values=self.resource_tree.item(sel[0],"values")
            self.set_status("Recurso: "+(str(values[1]) if len(values)>1 else self.resource_tree.item(sel[0],"text")))

    def open_resource_preview(self,event=None):
        selection=self.resource_tree.selection()
        if not selection:return
        values=self.resource_tree.item(selection[0],"values")
        if len(values)<2:return
        kind,path=str(values[0]),str(values[1])
        if kind=="audio":
            try:self._play_audio_from_script(path)
            except (OSError,RuntimeError,ValueError) as exc:messagebox.showerror("Recurso de audio",str(exc),parent=self)
            return
        if kind=="Scripts":
            script_name=Path(path).stem
            if script_name in self.scripts:
                self.current_script=script_name;self.code.delete("1.0","end");self.code.insert("1.0",self.scripts[script_name])
                self.tabs.select(self.scripts_tab);self.refresh_scripts_panel()
            return
        if Image is None or ImageTk is None:return
        try:
            image=Image.open(path).convert("RGBA")
            image.thumbnail((720,560),Image.Resampling.LANCZOS)
            window=tk.Toplevel(self);window.title("Vista previa · "+Path(path).name);window.configure(bg=BG)
            photo=ImageTk.PhotoImage(image)
            label=tk.Label(window,image=photo,bg=BG);label.image=photo;label.pack(padx=10,pady=10)
            tk.Label(window,text=path,bg=BG,fg=MUTED,wraplength=700).pack(padx=8,pady=(0,8))
        except (OSError,ValueError) as exc:
            messagebox.showerror("Vista previa",f"No se pudo abrir el recurso: {exc}",parent=self)
    def import_asset(self):
        paths=filedialog.askopenfilenames(title="Importar recursos",filetypes=[("Recursos","*.png *.jpg *.jpeg *.gif *.bmp *.wav *.mp3 *.ogg *.flac"),("Todos","*.*")])
        for p in paths:
            kind="audio" if validar_audio(p) else "imagen/recurso"
            try:p=self.copiar_recurso_al_proyecto(p,kind)
            except OSError as exc:
                messagebox.showerror("Importar recurso",f"No se pudo copiar {Path(p).name}: {exc}");continue
            self.add_asset(p,kind)
    def choose_scene_background(self):
        color=colorchooser.askcolor(title="Color de fondo de la escena",parent=self)
        if not color or not color[1]:return
        self.scenes[self.current_scene]["background_color"]=color[1]
        self.scenes[self.current_scene].pop("background_image",None)
        self.draw_scene()
        self.set_status("Color de fondo aplicado a esta escena")

    def clear_scene_background(self):
        self.scenes[self.current_scene].pop("background_image",None)
        self.scenes[self.current_scene]["background_color"]="#18202c"
        self.draw_scene()
        self.set_status("Fondo de escena restablecido")

    def import_background(self):
        p=filedialog.askopenfilename(title="Seleccionar imagen de fondo",filetypes=[("Imágenes","*.png *.jpg *.jpeg *.bmp *.gif")])
        if not p:return
        if self.project:
            import shutil
            p=self.copiar_recurso_al_proyecto(p,"fondo")
        self.scenes[self.current_scene]["background_image"]=p
        self.add_asset(p,"fondo")
        self.draw_scene()
        self.set_status("Imagen de fondo aplicada a la escena actual")

    def toggle_code_dock(self):
        if self.code_dock_visible:
            self.scene_split.forget(self.bottom_dock)
            self.code_dock_visible=False
            self.set_status("Panel Grafisript oculto · más espacio para diseñar")
        else:
            self.scene_split.add(self.bottom_dock,minsize=125)
            self.code_dock_visible=True
            self.set_status("Panel Grafisript visible · arrastra la separación para cambiar su altura")
    def toggle_fullscreen(self):
        current=str(self.attributes("-fullscreen")).lower() in ("1","true")
        self.attributes("-fullscreen",not current)
        self.set_status("Pantalla completa activada" if not current else "Pantalla completa desactivada")
        self.bind("<Escape>",lambda e:self.attributes("-fullscreen",False))
    def preview_selected_audio(self):
        selection=self.asset_tree.selection()
        if not selection:self.set_status("Selecciona un archivo de audio");return
        values=self.asset_tree.item(selection[0],"values")
        if len(values)<2 or str(values[0]).lower()!="audio":self.set_status("El recurso seleccionado no es audio");return
        try:self.audio_player.play(values[1],self.audio_volume.get()/100.0);self.set_status("Reproduciendo: "+Path(values[1]).name)
        except (OSError,RuntimeError,ValueError) as exc:messagebox.showerror("Reproducción de audio",str(exc),parent=self)
    def stop_audio(self):
        self.audio_player.stop();self.set_status("Reproducción de audio detenida")
    def _play_audio_from_script(self,path):
        if path is None:self.audio_player.stop();return
        candidate=Path(str(path))
        if not candidate.is_absolute() and self.project:candidate=self.project/"Recursos"/"Audio"/candidate
        return self.audio_player.play(candidate,self.audio_volume.get()/100.0)
    def import_audio(self):
        p=filedialog.askopenfilename(title="Seleccionar sonido",filetypes=[("Audio","*.wav *.mp3 *.ogg *.flac")])
        if p:
            try:p=self.copiar_recurso_al_proyecto(p,"audio")
            except OSError as exc:messagebox.showerror("Importar audio",str(exc));return
            self.add_asset(p,"audio")
    def open_assets_folder(self):
        if not self.project:
            self.new_project()
            if not self.project:
                return
        folder=self.project/"Recursos"
        folder.mkdir(parents=True,exist_ok=True)
        try:
            if os.name=="nt":
                os.startfile(str(folder))
            elif sys.platform=="darwin":
                subprocess.Popen(["open",str(folder)])
            else:
                subprocess.Popen(["xdg-open",str(folder)])
        except (OSError, AttributeError) as exc:
            messagebox.showerror("Carpeta de recursos",f"No se pudo abrir la carpeta:\n{exc}")
    def new_project(self):
        folder=filedialog.askdirectory(title="Selecciona la carpeta para tu proyecto")
        if not folder:return
        if not self._confirm_unsaved_changes("crear un proyecto nuevo"):return
        self.project=Path(folder);self.preparar_estructura_proyecto(self.project)
        self.registrar_proyecto_reciente(self.project)
        self._saved_snapshot=self._snapshot_signature()
        self.set_status("Proyecto creado en "+folder)
    def open_project(self):
        folder=filedialog.askdirectory(title="Abrir carpeta de proyecto")
        if folder:self.abrir_proyecto_desde_ruta(folder)
    def abrir_proyecto_desde_ruta(self, folder):
        target=Path(folder).resolve()
        if self.project is not None and Path(self.project).resolve()!=target:
            if not self._confirm_unsaved_changes("abrir otro proyecto"):return False
        self.project=target;self.project.mkdir(parents=True,exist_ok=True)
        self.set_status("Proyecto abierto: "+str(self.project))
        self.scene_objects=[];self.selected_object=None;self.assets=[];self.asset_tree.delete(*self.asset_tree.get_children())
        p=self.project/"Proyecto.blockforge.json"
        recovery=self.project/".blockforge_recovery.json"
        source=p
        recovery_selected=False
        if recovery.exists():
            try:
                recovery_is_newer=not p.exists() or recovery.stat().st_mtime>p.stat().st_mtime
                if recovery_is_newer and messagebox.askyesno("Recuperación de proyecto","Se encontró un autoguardado de recuperación más reciente. ¿Quieres recuperar ese estado?",parent=self):
                    source=recovery
                    recovery_selected=True
                    self.set_status("Recuperando checkpoint automático…")
            except OSError:
                pass
        if source.exists():
            try:
                data=json.loads(source.read_text(encoding="utf-8"))
                self.scripts=data.get("scripts",{"Principal":data.get("grafisript",START_CODE)}) or {"Principal":START_CODE}
                self.current_script=data.get("current_script",next(iter(self.scripts)))
                if self.current_script not in self.scripts:self.current_script=next(iter(self.scripts))
                self.code.delete("1.0","end");self.code.insert("1.0",self.scripts[self.current_script])
                if hasattr(self,"script_combo"):self.refresh_script_selector()
                self.controls_settings=self._sanitize_controls(data.get("controls",self._default_controls()));self.node_data=data.get("nodes",getattr(self,"node_data",[]));self.node_links=data.get("node_links",getattr(self,"node_links",[]));self.selected_node=None
                if hasattr(self,"node_canvas"):self.render_nodes()
                self.scenes=data.get("scenes",[{"name":"Escena 1","objects":data.get("scene_objects",[])}]);self.scenes=self.scenes or [{"name":"Escena 1","objects":[]}];self.current_scene=max(0,min(int(data.get("current_scene",0)),len(self.scenes)-1));self.scene_objects=self.scenes[self.current_scene].setdefault("objects",[]);self.refresh_scene_selector();self.load_camera_settings();self.sprite_animations=data.get("sprite_animations",{"Reposo":data.get("frames",self.frames)});self.current_animation=data.get("current_animation","Reposo");self.animation_fps={name:8 for name in self.sprite_animations};saved_fps=data.get("animation_fps",{});self.animation_fps.update(saved_fps if isinstance(saved_fps,dict) else {});self.animation_loop=bool(data.get("animation_loop",True));self.loop_var.set(self.animation_loop);self.animation_var.set(self.current_animation);self.animation_combo["values"]=list(self.sprite_animations);self.frames=self.sprite_animations.get(self.current_animation,data.get("frames",self.frames));self.frame_index=0;self.fps.set(str(self.animation_fps.get(self.current_animation,data.get("fps","8"))));self.refresh_frames();self.draw_sprite();self.draw_scene()
                if hasattr(self,"script_panel_editor"):
                    self.script_panel_editor.delete("1.0","end");self.script_panel_editor.insert("1.0",self.scripts.get(self.current_script,START_CODE));self.refresh_scripts_panel()
                for a in data.get("assets",[]):self.add_asset(a["path"],a["type"])
                self.filter_resource_tree()
            except Exception as e:messagebox.showwarning("Proyecto",f"No se pudo leer el archivo de proyecto: {e}")
        else:
            self.scenes=[{"name":"Escena 1","objects":[]}];self.current_scene=0;self.scene_objects=self.scenes[0]["objects"]
            self.refresh_scene_selector();self.load_camera_settings();self.draw_scene()
        self.registrar_proyecto_reciente(self.project)
        if recovery_selected:
            self.save_project(auto=False)
        self._saved_snapshot=self._snapshot_signature()
        return True
    def _snapshot_signature(self):
        return json.dumps(self._project_snapshot(),ensure_ascii=False,sort_keys=True)

    def _confirm_unsaved_changes(self,action="continuar"):
        if self.project is None or getattr(self,"_saved_snapshot",None) is None:
            return True
        try:current=self._snapshot_signature()
        except Exception:return True
        if current==self._saved_snapshot:return True
        decision=messagebox.askyesnocancel(
            "Cambios sin guardar",
            f"Hay cambios desde el último guardado. ¿Quieres guardar antes de {action}?",
            parent=self
        )
        if decision is None:return False
        if decision:return bool(self.save_project())
        self._saved_snapshot=current
        return True

    def _project_snapshot(self):
        self.sprite_animations[self.current_animation]=self.frames
        self._store_current_scene()
        self._sync_active_script_editor()
        return {"nombre":self.project.name,"grafisript":self.code.get("1.0","end-1c"),"scripts":self.scripts,"current_script":self.current_script,"assets":self.assets,"scene_objects":self.scene_objects,"scenes":self.scenes,"current_scene":self.current_scene,"fps":self.fps.get(),"frames":self.frames,"sprite_animations":self.sprite_animations,"current_animation":self.current_animation,"animation_fps":self.animation_fps,"animation_loop":bool(self.loop_var.get()) if hasattr(self,"loop_var") else True,"controls":self._sanitize_controls(getattr(self,"controls_settings",None)),"nodes":getattr(self,"node_data",[]),"node_links":getattr(self,"node_links",[]),"version":"prototipo-0.6-nodes-physics"}

    @staticmethod
    def _atomic_write(path, content):
        path=Path(path)
        temp=path.with_name(path.name+".tmp")
        temp.write_text(content,encoding="utf-8")
        os.replace(temp,path)

    def _schedule_autosave(self):
        if self._autosave_job is not None:
            try:self.after_cancel(self._autosave_job)
            except tk.TclError:pass
        self._autosave_job=self.after(self.autosave_interval_ms,self._autosave_tick)

    def _autosave_tick(self):
        self._autosave_job=None
        try:
            if self.project is not None:
                self.save_project(auto=True)
        except Exception as exc:
            self.set_status("Autoguardado falló · "+str(exc))
        finally:
            if self.winfo_exists():self._schedule_autosave()

    def autosave_now(self):
        if self.project is None:
            self.set_status("Autoguardado · primero abre o crea un proyecto")
            return
        self.save_project(auto=True,forced=True)

    def close_studio(self):
        if self.project is not None:
            self.save_project(auto=True,forced=True)
        self.destroy()

    def save_project(self, auto=False, forced=False):
        if not self.project:
            if auto:return
            folder=filedialog.askdirectory(title="Carpeta del proyecto")
            if not folder:return
            self.project=Path(folder)
        try:
            self.preparar_estructura_proyecto(self.project)
            data=self._project_snapshot()
            payload=json.dumps(data,ensure_ascii=False,indent=2)
            project_file=self.project/"Proyecto.blockforge.json"
            recovery_file=self.project/".blockforge_recovery.json"
            # Checkpoint previo al guardado: se conserva solo si el proceso se interrumpe.
            self._atomic_write(recovery_file,payload)
            self._atomic_write(project_file,payload)
            self._atomic_write(self.project/"main.grafi",data["grafisript"])
            scripts_folder=self.project/"Scripts";scripts_folder.mkdir(parents=True,exist_ok=True)
            scenes_folder=self.project/"Escenas";scenes_folder.mkdir(parents=True,exist_ok=True)
            for scene in self.scenes:
                scene_name=str(scene.get("name","Escena")).strip() or "Escena"
                safe_name="".join(ch if ch.isalnum() or ch in " _-." else "_" for ch in scene_name)
                self._atomic_write(scenes_folder/(safe_name+".json"),json.dumps(scene,ensure_ascii=False,indent=2))
            for script_name,script_content in self.scripts.items():
                if script_name and not any(c in script_name for c in '/\\:*?"<>|'):
                    self._atomic_write(scripts_folder/(script_name+".grafi"),script_content)
            self.registrar_proyecto_reciente(self.project)
            self._saved_snapshot=json.dumps(data,ensure_ascii=False,sort_keys=True)
            try:recovery_file.unlink()
            except OSError:pass
            self.set_status(("Autoguardado completado · " if auto else "Proyecto guardado · ")+str(self.project))
            return True
        except (OSError,ValueError,TypeError) as exc:
            self.set_status(("Autoguardado falló · " if auto else "Guardado falló · ")+str(exc))
            if not auto:messagebox.showerror("Guardar proyecto",str(exc))
            return False
if __name__=="__main__":
    if Image is None:print("Aviso: Pillow no está instalado. Instala con: pip install pillow")
    app=Studio();app.mainloop(), text):
                    widget.tag_add("grafi_comments", "1.0+" + str(match.start()) + "c", "1.0+" + str(match.end()) + "c")
                groups = {
                    "event": r"\\b(?:Funcion|Al_iniciar|Actualizar|Fin_funcion|Retornar)\\b",
                    "movement": r"\\b(?:Mover|Posicion|Velocidad|Saltar|Camara|seguir)\\b",
                    "visual": r"\\b(?:Color|Tamaño|Visible|Sprite|Animacion|Crear objeto|Crear jugador|Crear escena)\\b",
                    "physics": r"\\b(?:Fisica|Solido|Gravedad|Aceleracion|Friccion|Actualizar fisica|Colision)\\b",
                    "audio": r"\\b(?:Reproducir sonido|Detener sonido|Volumen)\\b",
                    "logic": r"\\b(?:Si|Si_no|Fin_si|Repetir|Fin_repetir|Mientras|Fin_mientras|Mostrar|Preguntar|Crear variable|Crear constante|Cambiar|Sumar|Restar|Añadir|Quitar|grupo|Fin)\\b",
                }
                for group, pattern in groups.items():
                    for match in re.finditer(pattern, text, flags=re.IGNORECASE):
                        widget.tag_add("grafi_" + group, "1.0+" + str(match.start()) + "c", "1.0+" + str(match.end()) + "c")
                for match in re.finditer(r"\\b[A-Za-z_][A-Za-z0-9_]*\\b", text):
                    widget.tag_add("grafi_variables", "1.0+" + str(match.start()) + "c", "1.0+" + str(match.end()) + "c")
                for match in re.finditer(r"(?<![A-Za-z_])(?:\\d+(?:\\.\\d*)?|\\.\\d+)(?![A-Za-z_])", text):
                    widget.tag_add("grafi_numbers", "1.0+" + str(match.start()) + "c", "1.0+" + str(match.end()) + "c")
                for match in re.finditer(r"#[0-9A-Fa-f]{6}", text):
                    color = match.group(0)
                    tag = "grafi_hex_" + color
                    widget.tag_configure(tag, foreground=color)
                    widget.tag_add(tag, "1.0+" + str(match.start()) + "c", "1.0+" + str(match.end()) + "c")
                for tag in ("comments", "strings", "event", "movement", "visual", "physics", "audio", "logic", "variables", "numbers"):
                    widget.tag_raise("grafi_" + tag)
            except tk.TclError:
                return
        widget.bind("<KeyRelease>", lambda _e: widget.after_idle(highlight), add="+")
        widget.bind("<Paste>", lambda _e: widget.after_idle(highlight), add="+")
        widget.bind("<FocusIn>", lambda _e: widget.after_idle(highlight), add="+")
        widget.after_idle(highlight)

    def build_nodes(self):
        head=tk.Frame(self.nodes_tab,bg=PANEL);head.pack(fill="x")
        tk.Label(head,text="GRAFI-NODOS · lógica ejecutable",bg=PANEL,fg=ACCENT,font=("Segoe UI",10,"bold")).pack(side="left",padx=8)
        for n in ["Evento","Mostrar","Variable","Condición","Movimiento","Colisión","Audio","Animación"]:
            tk.Button(head,text="+ "+n,command=lambda name=n:self.add_node(name),bg=PANEL2,fg=TEXT,relief="flat").pack(side="left",padx=2)
        tk.Button(head,text="Configurar nodo",command=self.configure_selected_node,bg="#35445a",fg=TEXT,relief="flat").pack(side="left",padx=4)
        tk.Button(head,text="▶ Ejecutar nodos",command=self.run_nodes,bg="#245a40",fg=TEXT,relief="flat").pack(side="left",padx=4)
        tk.Button(head,text="Limpiar",command=self.clear_nodes,bg=PANEL2,fg=TEXT,relief="flat").pack(side="left",padx=4)
        self.node_canvas=tk.Canvas(self.nodes_tab,bg="#111722",highlightthickness=0);self.node_canvas.pack(fill="both",expand=True)
        self.node_canvas.bind("<Button-1>",self.node_click);self.node_canvas.bind("<Double-Button-1>",lambda e:self.configure_selected_node());self.node_canvas.bind("<B1-Motion>",self.node_drag);self.node_canvas.bind("<ButtonRelease-1>",lambda e:setattr(self,"drag_node",None))
        tk.Label(self.nodes_tab,text="Selecciona un nodo y Configurar (o doble clic): elige un objeto de la escena y define su acción. Conecta nodos y ejecuta.",bg=PANEL,fg=MUTED).pack(anchor="w",padx=5)
        self.node_data=[];self.node_items=[];self.node_links=[]
        self.add_node("Evento");self.add_node("Movimiento");self.add_node("Colisión")
    def add_node(self,name):
        if not hasattr(self,"node_canvas"):return
        x=60+(len(self.node_items)%5)*210;y=70+(len(self.node_items)//5)*100
        data={"type":name,"x":x,"y":y,"target":"","action":"","value":"","value2":"","enabled":True}
        self.node_data.append(data);self.render_nodes();self.set_status("Nodo "+name+" agregado · configura el objeto y la acción")
    def render_nodes(self):
        self.node_canvas.delete("all")
        for a,b in self.node_links:
            if a<len(self.node_data) and b<len(self.node_data):
                A=self.node_data[a];B=self.node_data[b]
                self.node_canvas.create_line(A["x"]+180,A["y"]+36,B["x"],B["y"]+36,fill="#b7f36b",width=3,arrow="last",tags="link")
        self.node_items=[]
        for i,d in enumerate(self.node_data):
            x,y=d["x"],d["y"];name=d["type"];color=NODE_COLORS.get(name,"#35445a")
            box=self.node_canvas.create_rectangle(x,y,x+180,y+72,fill=color,outline="#ffe66d" if i==getattr(self,"selected_node",None) else "#6caeff",width=2)
            summary=d.get("target") or "Selecciona objeto"
            action=d.get("action") or "Configurar acción"
            label=self.node_canvas.create_text(x+90,y+28,text=name+"\n"+summary+" · "+action,fill="#f5f8ff",font=("Segoe UI",9,"bold"),width=165)
            port=self.node_canvas.create_oval(x+172,y+30,x+186,y+42,fill="#b7f36b",outline="#273444")
            self.node_items.append((box,label,port,x,y,name))
    def configure_selected_node(self):
        idx=getattr(self,"selected_node",None)
        if idx is None or idx>=len(self.node_data):
            self.set_status("Selecciona primero un nodo.");return
        data=self.node_data[idx];dialog=tk.Toplevel(self);dialog.title("Configurar nodo · "+data["type"]);dialog.configure(bg=PANEL);dialog.transient(self);dialog.grab_set()
        tk.Label(dialog,text="OBJETO DE LA ESCENA",bg=PANEL,fg=TEXT).pack(anchor="w",padx=12,pady=(10,3))
        choices=[str(o.get("name","Objeto")) for o in self.scene_objects] or ["(escena vacía)"]
        target=tk.StringVar(value=data.get("target") if data.get("target") in choices else choices[0])
        ttk.Combobox(dialog,textvariable=target,values=choices,state="readonly",width=30).pack(fill="x",padx=12)
        actions={"Evento":["Iniciar","Al ejecutar"],"Mostrar":["Mostrar","Ocultar","Alternar visibilidad"],"Variable":["Cambiar color","Cambiar tamaño","Cambiar gravedad","Cambiar fricción"],"Condición":["Si existe objeto","Si está visible","Si tiene física"],"Movimiento":["Establecer posición","Mover relativo","Establecer velocidad","Impulso"],"Colisión":["Activar colisiones","Desactivar colisiones","Rebote"],"Audio":["Reproducir sonido (ruta)","Detener sonido"],"Animación":["Elegir animación"]}
        tk.Label(dialog,text="FUNCIÓN",bg=PANEL,fg=TEXT).pack(anchor="w",padx=12,pady=(8,3))
        action=tk.StringVar(value=data.get("action") or actions.get(data["type"],["Acción"])[0])
        combo=ttk.Combobox(dialog,textvariable=action,values=actions.get(data["type"],["Acción"]),state="readonly",width=30);combo.pack(fill="x",padx=12)
        tk.Label(dialog,text="Valor / X / ruta",bg=PANEL,fg=TEXT).pack(anchor="w",padx=12,pady=(8,3))
        value=tk.StringVar(value=data.get("value",""));tk.Entry(dialog,textvariable=value,bg=PANEL2,fg=TEXT,insertbackground=TEXT).pack(fill="x",padx=12)
        tk.Label(dialog,text="Segundo valor / Y",bg=PANEL,fg=TEXT).pack(anchor="w",padx=12,pady=(8,3))
        value2=tk.StringVar(value=data.get("value2",""));tk.Entry(dialog,textvariable=value2,bg=PANEL2,fg=TEXT,insertbackground=TEXT).pack(fill="x",padx=12)
        def save():
            data.update(target=target.get(),action=action.get(),value=value.get().strip(),value2=value2.get().strip())
            self.selected_node=idx;self.render_nodes();dialog.destroy();self.set_status("Nodo configurado para "+target.get())
        tk.Button(dialog,text="Guardar configuración",command=save,bg=ACCENT,fg="#10141c",relief="flat").pack(fill="x",padx=12,pady=12)
    def node_click(self,e):
        found=self.node_canvas.find_closest(e.x,e.y)
        for i,items in enumerate(self.node_items):
            if found and found[0] in items[:3]:
                self.selected_node=i
                if found[0]==items[2]:
                    if self.node_pick is None:self.node_pick=i
                    elif self.node_pick!=i:
                        self.node_links.append((self.node_pick,i));self.node_pick=None
                self.drag_node=i;self.render_nodes()
                self.set_status("Nodo seleccionado · doble clic o Configurar nodo");return
    def node_drag(self,e):
        if self.drag_node is None:return
        i=self.drag_node
        d=self.node_data[i];d["x"]=max(0,e.x-90);d["y"]=max(0,e.y-35);self.render_nodes()
    def clear_nodes(self):
        self.node_data=[];self.node_items=[];self.node_links=[];self.selected_node=None;self.node_pick=None;self.render_nodes()
    def run_nodes(self):
        if not self.node_data:self.set_status("No hay nodos para ejecutar.");return
        # El recorrido usa conexiones, y si no hay enlaces, el orden de creación.
        order=[];outgoing={i:[] for i in range(len(self.node_data))}
        for a,b in self.node_links:
            if a in outgoing and b in outgoing:outgoing[a].append(b)
        starts=[i for i in range(len(self.node_data)) if not any(b==i for a,b in self.node_links)]
        if self.node_links:
            current=starts[0] if starts else 0;seen=set()
            while current not in seen:
                seen.add(current);order.append(current)
                if not outgoing[current]:break
                current=outgoing[current][0]
            order.extend(i for i in range(len(self.node_data)) if i not in seen)
        else:order=list(range(len(self.node_data)))
        errors=[];executed=0;skip_next=False
        for idx in order:
            d=self.node_data[idx];obj=next((o for o in self.scene_objects if str(o.get("name"))==d.get("target")),None)
            if d["type"]=="Evento" or not d.get("action"):continue
            action=d["action"];v=d.get("value","");v2=d.get("value2","")
            if d["type"]=="Condición":
                passed=(obj is not None)
                if action=="Si está visible":passed=bool(obj and obj.get("visible",True))
                elif action=="Si tiene física":passed=bool(obj and obj.get("physics",True))
                skip_next=not passed
                executed+=1
                continue
            if skip_next:skip_next=False;continue
            if obj is None:errors.append(f"Nodo {idx+1}: selecciona un objeto válido.");continue
            try:
                if action=="Mostrar":obj["visible"]=True
                elif action=="Ocultar":obj["visible"]=False
                elif action=="Alternar visibilidad":obj["visible"]=not obj.get("visible",True)
                elif action=="Establecer posición":obj["x"]=float(v);obj["y"]=float(v2)
                elif action=="Mover relativo":obj["x"]=float(obj.get("x",0))+float(v);obj["y"]=float(obj.get("y",0))+float(v2)
                elif action=="Establecer velocidad":obj["vx"]=float(v);obj["vy"]=float(v2)
                elif action=="Impulso":obj["vx"]=float(obj.get("vx",0))+float(v);obj["vy"]=float(obj.get("vy",0))+float(v2)
                elif action=="Activar colisiones":obj["collisions"]=True
                elif action=="Desactivar colisiones":obj["collisions"]=False
                elif action=="Rebote":obj["restitution"]=max(0,min(1,float(v or 0.5)))
                elif action=="Cambiar color":obj["color"]=v
                elif action=="Cambiar tamaño":obj["size"]=max(1,float(v))
                elif action=="Cambiar gravedad":obj["gravity"]=max(0,float(v))
                elif action=="Cambiar fricción":obj["friction"]=max(0,float(v))
                elif action=="Elegir animación":obj["animation"]=v
                elif action=="Reproducir sonido (ruta)":self._play_audio_from_script(v)
                elif action=="Detener sonido":self.stop_audio()
                executed+=1
            except (ValueError,TypeError) as exc:errors.append(f"Nodo {idx+1}: valor incorrecto ({exc})")
        self.draw_scene();self.refresh_object_hierarchy()
        if errors:messagebox.showwarning("Grafi-Nodos","\n".join(errors))
        self.set_status(f"Grafi-Nodos ejecutados · {executed} acciones")
    def build_assets(self):
        self.asset_tree=ttk.Treeview(self.assets_tab,columns=("tipo","ruta"),show="headings");self.asset_tree.heading("tipo",text="Tipo");self.asset_tree.heading("ruta",text="Archivo / ruta");self.asset_tree.column("tipo",width=140);self.asset_tree.pack(fill="both",expand=True,padx=12,pady=12)
        controls=tk.Frame(self.assets_tab,bg=PANEL);controls.pack(fill="x")
        for label,cmd in [("Importar sprite / imagen",self.import_asset),("Importar fondo",self.import_background),("Importar audio",self.import_audio),("Abrir carpeta",self.open_assets_folder)]:
            tk.Button(controls,text=label,command=cmd,bg=PANEL2,fg=TEXT,relief="flat").pack(side="left",padx=8)
        audio_bar=tk.Frame(self.assets_tab,bg=PANEL);audio_bar.pack(fill="x",padx=12,pady=(0,12))
        tk.Label(audio_bar,text="AUDIO",bg=PANEL,fg=ACCENT).pack(side="left",padx=6)
        tk.Button(audio_bar,text="▶ Reproducir",command=self.preview_selected_audio,bg=PANEL2,fg=TEXT,relief="flat").pack(side="left",padx=4)
        tk.Button(audio_bar,text="■ Detener",command=self.stop_audio,bg=PANEL2,fg=TEXT,relief="flat").pack(side="left",padx=4)
        tk.Label(audio_bar,text="Volumen",bg=PANEL,fg=TEXT).pack(side="left",padx=(12,3))
        tk.Scale(audio_bar,from_=0,to=100,orient="horizontal",variable=self.audio_volume,bg=PANEL,fg=TEXT,highlightthickness=0,length=130).pack(side="left")
        self.asset_tree.bind("<Double-1>",lambda e:self.preview_selected_audio())
    def add_asset(self,path,kind):
        entry={"path":path,"type":kind}
        if entry not in self.assets:
            self.assets.append(entry)
            self.asset_tree.insert("","end",values=(kind,path))
        if hasattr(self,"resource_tree"):self.filter_resource_tree()
    def filter_resource_tree(self):
        query=self.resource_search.get().strip().lower();self.resource_tree.delete(*self.resource_tree.get_children());groups={}
        for asset in self.assets:groups.setdefault(asset["type"],[]).append(asset["path"])
        for cat,paths in groups.items():
            found=[path for path in paths if not query or query in str(path).lower() or query in cat.lower()]
            if found:
                parent=self.resource_tree.insert("","end",text="📁 "+cat,open=True)
                for path in found:self.resource_tree.insert(parent,"end",text="  "+Path(str(path)).name,values=(cat,str(path)))
        if not groups:self.resource_tree.insert("","end",text="(Sin recursos importados)")
    def select_resource(self,e=None):
        sel=self.resource_tree.selection()
        if sel:
            values=self.resource_tree.item(sel[0],"values")
            self.set_status("Recurso: "+(str(values[1]) if len(values)>1 else self.resource_tree.item(sel[0],"text")))

    def open_resource_preview(self,event=None):
        selection=self.resource_tree.selection()
        if not selection:return
        values=self.resource_tree.item(selection[0],"values")
        if len(values)<2:return
        kind,path=str(values[0]),str(values[1])
        if kind=="audio":
            try:self._play_audio_from_script(path)
            except (OSError,RuntimeError,ValueError) as exc:messagebox.showerror("Recurso de audio",str(exc),parent=self)
            return
        if kind=="Scripts":
            script_name=Path(path).stem
            if script_name in self.scripts:
                self.current_script=script_name;self.code.delete("1.0","end");self.code.insert("1.0",self.scripts[script_name])
                self.tabs.select(self.scripts_tab);self.refresh_scripts_panel()
            return
        if Image is None or ImageTk is None:return
        try:
            image=Image.open(path).convert("RGBA")
            image.thumbnail((720,560),Image.Resampling.LANCZOS)
            window=tk.Toplevel(self);window.title("Vista previa · "+Path(path).name);window.configure(bg=BG)
            photo=ImageTk.PhotoImage(image)
            label=tk.Label(window,image=photo,bg=BG);label.image=photo;label.pack(padx=10,pady=10)
            tk.Label(window,text=path,bg=BG,fg=MUTED,wraplength=700).pack(padx=8,pady=(0,8))
        except (OSError,ValueError) as exc:
            messagebox.showerror("Vista previa",f"No se pudo abrir el recurso: {exc}",parent=self)
    def import_asset(self):
        paths=filedialog.askopenfilenames(title="Importar recursos",filetypes=[("Recursos","*.png *.jpg *.jpeg *.gif *.bmp *.wav *.mp3 *.ogg *.flac"),("Todos","*.*")])
        for p in paths:
            kind="audio" if validar_audio(p) else "imagen/recurso"
            try:p=self.copiar_recurso_al_proyecto(p,kind)
            except OSError as exc:
                messagebox.showerror("Importar recurso",f"No se pudo copiar {Path(p).name}: {exc}");continue
            self.add_asset(p,kind)
    def choose_scene_background(self):
        color=colorchooser.askcolor(title="Color de fondo de la escena",parent=self)
        if not color or not color[1]:return
        self.scenes[self.current_scene]["background_color"]=color[1]
        self.scenes[self.current_scene].pop("background_image",None)
        self.draw_scene()
        self.set_status("Color de fondo aplicado a esta escena")

    def clear_scene_background(self):
        self.scenes[self.current_scene].pop("background_image",None)
        self.scenes[self.current_scene]["background_color"]="#18202c"
        self.draw_scene()
        self.set_status("Fondo de escena restablecido")

    def import_background(self):
        p=filedialog.askopenfilename(title="Seleccionar imagen de fondo",filetypes=[("Imágenes","*.png *.jpg *.jpeg *.bmp *.gif")])
        if not p:return
        if self.project:
            import shutil
            p=self.copiar_recurso_al_proyecto(p,"fondo")
        self.scenes[self.current_scene]["background_image"]=p
        self.add_asset(p,"fondo")
        self.draw_scene()
        self.set_status("Imagen de fondo aplicada a la escena actual")

    def toggle_code_dock(self):
        if self.code_dock_visible:
            self.scene_split.forget(self.bottom_dock)
            self.code_dock_visible=False
            self.set_status("Panel Grafisript oculto · más espacio para diseñar")
        else:
            self.scene_split.add(self.bottom_dock,minsize=125)
            self.code_dock_visible=True
            self.set_status("Panel Grafisript visible · arrastra la separación para cambiar su altura")
    def toggle_fullscreen(self):
        current=str(self.attributes("-fullscreen")).lower() in ("1","true")
        self.attributes("-fullscreen",not current)
        self.set_status("Pantalla completa activada" if not current else "Pantalla completa desactivada")
        self.bind("<Escape>",lambda e:self.attributes("-fullscreen",False))
    def preview_selected_audio(self):
        selection=self.asset_tree.selection()
        if not selection:self.set_status("Selecciona un archivo de audio");return
        values=self.asset_tree.item(selection[0],"values")
        if len(values)<2 or str(values[0]).lower()!="audio":self.set_status("El recurso seleccionado no es audio");return
        try:self.audio_player.play(values[1],self.audio_volume.get()/100.0);self.set_status("Reproduciendo: "+Path(values[1]).name)
        except (OSError,RuntimeError,ValueError) as exc:messagebox.showerror("Reproducción de audio",str(exc),parent=self)
    def stop_audio(self):
        self.audio_player.stop();self.set_status("Reproducción de audio detenida")
    def _play_audio_from_script(self,path):
        if path is None:self.audio_player.stop();return
        candidate=Path(str(path))
        if not candidate.is_absolute() and self.project:candidate=self.project/"Recursos"/"Audio"/candidate
        return self.audio_player.play(candidate,self.audio_volume.get()/100.0)
    def import_audio(self):
        p=filedialog.askopenfilename(title="Seleccionar sonido",filetypes=[("Audio","*.wav *.mp3 *.ogg *.flac")])
        if p:
            try:p=self.copiar_recurso_al_proyecto(p,"audio")
            except OSError as exc:messagebox.showerror("Importar audio",str(exc));return
            self.add_asset(p,"audio")
    def open_assets_folder(self):
        if not self.project:
            self.new_project()
            if not self.project:
                return
        folder=self.project/"Recursos"
        folder.mkdir(parents=True,exist_ok=True)
        try:
            if os.name=="nt":
                os.startfile(str(folder))
            elif sys.platform=="darwin":
                subprocess.Popen(["open",str(folder)])
            else:
                subprocess.Popen(["xdg-open",str(folder)])
        except (OSError, AttributeError) as exc:
            messagebox.showerror("Carpeta de recursos",f"No se pudo abrir la carpeta:\n{exc}")
    def new_project(self):
        folder=filedialog.askdirectory(title="Selecciona la carpeta para tu proyecto")
        if not folder:return
        if not self._confirm_unsaved_changes("crear un proyecto nuevo"):return
        self.project=Path(folder);self.preparar_estructura_proyecto(self.project)
        self.registrar_proyecto_reciente(self.project)
        self._saved_snapshot=self._snapshot_signature()
        self.set_status("Proyecto creado en "+folder)
    def open_project(self):
        folder=filedialog.askdirectory(title="Abrir carpeta de proyecto")
        if folder:self.abrir_proyecto_desde_ruta(folder)
    def abrir_proyecto_desde_ruta(self, folder):
        target=Path(folder).resolve()
        if self.project is not None and Path(self.project).resolve()!=target:
            if not self._confirm_unsaved_changes("abrir otro proyecto"):return False
        self.project=target;self.project.mkdir(parents=True,exist_ok=True)
        self.set_status("Proyecto abierto: "+str(self.project))
        self.scene_objects=[];self.selected_object=None;self.assets=[];self.asset_tree.delete(*self.asset_tree.get_children())
        p=self.project/"Proyecto.blockforge.json"
        recovery=self.project/".blockforge_recovery.json"
        source=p
        recovery_selected=False
        if recovery.exists():
            try:
                recovery_is_newer=not p.exists() or recovery.stat().st_mtime>p.stat().st_mtime
                if recovery_is_newer and messagebox.askyesno("Recuperación de proyecto","Se encontró un autoguardado de recuperación más reciente. ¿Quieres recuperar ese estado?",parent=self):
                    source=recovery
                    recovery_selected=True
                    self.set_status("Recuperando checkpoint automático…")
            except OSError:
                pass
        if source.exists():
            try:
                data=json.loads(source.read_text(encoding="utf-8"))
                self.scripts=data.get("scripts",{"Principal":data.get("grafisript",START_CODE)}) or {"Principal":START_CODE}
                self.current_script=data.get("current_script",next(iter(self.scripts)))
                if self.current_script not in self.scripts:self.current_script=next(iter(self.scripts))
                self.code.delete("1.0","end");self.code.insert("1.0",self.scripts[self.current_script])
                if hasattr(self,"script_combo"):self.refresh_script_selector()
                self.controls_settings=self._sanitize_controls(data.get("controls",self._default_controls()));self.node_data=data.get("nodes",getattr(self,"node_data",[]));self.node_links=data.get("node_links",getattr(self,"node_links",[]));self.selected_node=None
                if hasattr(self,"node_canvas"):self.render_nodes()
                self.scenes=data.get("scenes",[{"name":"Escena 1","objects":data.get("scene_objects",[])}]);self.scenes=self.scenes or [{"name":"Escena 1","objects":[]}];self.current_scene=max(0,min(int(data.get("current_scene",0)),len(self.scenes)-1));self.scene_objects=self.scenes[self.current_scene].setdefault("objects",[]);self.refresh_scene_selector();self.load_camera_settings();self.sprite_animations=data.get("sprite_animations",{"Reposo":data.get("frames",self.frames)});self.current_animation=data.get("current_animation","Reposo");self.animation_fps={name:8 for name in self.sprite_animations};saved_fps=data.get("animation_fps",{});self.animation_fps.update(saved_fps if isinstance(saved_fps,dict) else {});self.animation_loop=bool(data.get("animation_loop",True));self.loop_var.set(self.animation_loop);self.animation_var.set(self.current_animation);self.animation_combo["values"]=list(self.sprite_animations);self.frames=self.sprite_animations.get(self.current_animation,data.get("frames",self.frames));self.frame_index=0;self.fps.set(str(self.animation_fps.get(self.current_animation,data.get("fps","8"))));self.refresh_frames();self.draw_sprite();self.draw_scene()
                if hasattr(self,"script_panel_editor"):
                    self.script_panel_editor.delete("1.0","end");self.script_panel_editor.insert("1.0",self.scripts.get(self.current_script,START_CODE));self.refresh_scripts_panel()
                for a in data.get("assets",[]):self.add_asset(a["path"],a["type"])
                self.filter_resource_tree()
            except Exception as e:messagebox.showwarning("Proyecto",f"No se pudo leer el archivo de proyecto: {e}")
        else:
            self.scenes=[{"name":"Escena 1","objects":[]}];self.current_scene=0;self.scene_objects=self.scenes[0]["objects"]
            self.refresh_scene_selector();self.load_camera_settings();self.draw_scene()
        self.registrar_proyecto_reciente(self.project)
        if recovery_selected:
            self.save_project(auto=False)
        self._saved_snapshot=self._snapshot_signature()
        return True
    def _snapshot_signature(self):
        return json.dumps(self._project_snapshot(),ensure_ascii=False,sort_keys=True)

    def _confirm_unsaved_changes(self,action="continuar"):
        if self.project is None or getattr(self,"_saved_snapshot",None) is None:
            return True
        try:current=self._snapshot_signature()
        except Exception:return True
        if current==self._saved_snapshot:return True
        decision=messagebox.askyesnocancel(
            "Cambios sin guardar",
            f"Hay cambios desde el último guardado. ¿Quieres guardar antes de {action}?",
            parent=self
        )
        if decision is None:return False
        if decision:return bool(self.save_project())
        self._saved_snapshot=current
        return True

    def _project_snapshot(self):
        self.sprite_animations[self.current_animation]=self.frames
        self._store_current_scene()
        self._sync_active_script_editor()
        return {"nombre":self.project.name,"grafisript":self.code.get("1.0","end-1c"),"scripts":self.scripts,"current_script":self.current_script,"assets":self.assets,"scene_objects":self.scene_objects,"scenes":self.scenes,"current_scene":self.current_scene,"fps":self.fps.get(),"frames":self.frames,"sprite_animations":self.sprite_animations,"current_animation":self.current_animation,"animation_fps":self.animation_fps,"animation_loop":bool(self.loop_var.get()) if hasattr(self,"loop_var") else True,"controls":self._sanitize_controls(getattr(self,"controls_settings",None)),"nodes":getattr(self,"node_data",[]),"node_links":getattr(self,"node_links",[]),"version":"prototipo-0.6-nodes-physics"}

    @staticmethod
    def _atomic_write(path, content):
        path=Path(path)
        temp=path.with_name(path.name+".tmp")
        temp.write_text(content,encoding="utf-8")
        os.replace(temp,path)

    def _schedule_autosave(self):
        if self._autosave_job is not None:
            try:self.after_cancel(self._autosave_job)
            except tk.TclError:pass
        self._autosave_job=self.after(self.autosave_interval_ms,self._autosave_tick)

    def _autosave_tick(self):
        self._autosave_job=None
        try:
            if self.project is not None:
                self.save_project(auto=True)
        except Exception as exc:
            self.set_status("Autoguardado falló · "+str(exc))
        finally:
            if self.winfo_exists():self._schedule_autosave()

    def autosave_now(self):
        if self.project is None:
            self.set_status("Autoguardado · primero abre o crea un proyecto")
            return
        self.save_project(auto=True,forced=True)

    def close_studio(self):
        if self.project is not None:
            self.save_project(auto=True,forced=True)
        self.destroy()

    def save_project(self, auto=False, forced=False):
        if not self.project:
            if auto:return
            folder=filedialog.askdirectory(title="Carpeta del proyecto")
            if not folder:return
            self.project=Path(folder)
        try:
            self.preparar_estructura_proyecto(self.project)
            data=self._project_snapshot()
            payload=json.dumps(data,ensure_ascii=False,indent=2)
            project_file=self.project/"Proyecto.blockforge.json"
            recovery_file=self.project/".blockforge_recovery.json"
            # Checkpoint previo al guardado: se conserva solo si el proceso se interrumpe.
            self._atomic_write(recovery_file,payload)
            self._atomic_write(project_file,payload)
            self._atomic_write(self.project/"main.grafi",data["grafisript"])
            scripts_folder=self.project/"Scripts";scripts_folder.mkdir(parents=True,exist_ok=True)
            scenes_folder=self.project/"Escenas";scenes_folder.mkdir(parents=True,exist_ok=True)
            for scene in self.scenes:
                scene_name=str(scene.get("name","Escena")).strip() or "Escena"
                safe_name="".join(ch if ch.isalnum() or ch in " _-." else "_" for ch in scene_name)
                self._atomic_write(scenes_folder/(safe_name+".json"),json.dumps(scene,ensure_ascii=False,indent=2))
            for script_name,script_content in self.scripts.items():
                if script_name and not any(c in script_name for c in '/\\:*?"<>|'):
                    self._atomic_write(scripts_folder/(script_name+".grafi"),script_content)
            self.registrar_proyecto_reciente(self.project)
            self._saved_snapshot=json.dumps(data,ensure_ascii=False,sort_keys=True)
            try:recovery_file.unlink()
            except OSError:pass
            self.set_status(("Autoguardado completado · " if auto else "Proyecto guardado · ")+str(self.project))
            return True
        except (OSError,ValueError,TypeError) as exc:
            self.set_status(("Autoguardado falló · " if auto else "Guardado falló · ")+str(exc))
            if not auto:messagebox.showerror("Guardar proyecto",str(exc))
            return False
if __name__=="__main__":
    if Image is None:print("Aviso: Pillow no está instalado. Instala con: pip install pillow")
    app=Studio();app.mainloop()