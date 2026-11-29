#!/usr/bin/env python3
"""BlockForge Studio PC — editor de prototipo en español. Requiere Python 3.11 y Pillow."""
import json, os, sys, subprocess, threading, time, tkinter as tk
from tkinter import ttk, filedialog, messagebox, colorchooser, simpledialog
from pathlib import Path
try:
    from studio_pc.core.grafisript_runtime import Runtime, GrafisriptError
    from studio_pc.core.audio_assets import validar_audio
except ModuleNotFoundError:
    from core.grafisript_runtime import Runtime, GrafisriptError
    from core.audio_assets import validar_audio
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
        self.project=None; self.assets=[]; self.sprite_size=32; self.frames=[self.blank_frame()]; self.frame_index=0
        self.pixel_color="#ffffff"; self.paint_mode="pintar"; self.cells={}; self.image_cache=[]; self.node_items=[]; self.drag_node=None; self.node_pick=None; self.node_links=[]; self.playing=False; self.liquid_type=tk.StringVar(value="Agua"); self.liquid_color="#39a9ff"
        self.build_ui(); self.set_status("Listo · Proyecto nuevo · Guardado local")
    def blank_frame(self):
        return [["#00000000" for _ in range(32)] for __ in range(32)]
    def build_ui(self):
        # Layout de estudio acoplado inspirado en la referencia.
        menu=tk.Frame(self,bg="#10141c",height=30);menu.pack(fill="x")
        for title in ["Archivo","Editar","Proyecto","Escena","Objetos","Herramientas","Ventana","Ayuda"]:
            tk.Button(menu,text=title,bg="#10141c",fg=TEXT,relief="flat",activebackground=PANEL2,
                     font=("Segoe UI",9),command=lambda t=title:self.set_status(f"Menú {t} · opciones en desarrollo")).pack(side="left",padx=6)
        top=tk.Frame(self,bg="#10141c",height=44);top.pack(fill="x")
        tk.Label(top,text="◆ BLOCKFORGE",font=("Segoe UI",15,"bold"),bg="#10141c",fg=ACCENT).pack(side="left",padx=12)
        tk.Label(top,text="STUDIO PC",font=("Segoe UI",9,"bold"),bg="#10141c",fg=TEXT).pack(side="left",padx=2)
        for label,cmd in [("Nuevo",self.new_project),("Abrir",self.open_project),("Guardar",self.save_project),("▶ Jugar",self.run_code),("Importar",self.import_asset)]:
            tk.Button(top,text=label,command=cmd,bg=PANEL2,fg=TEXT,activebackground=ACCENT,relief="flat",
                     font=("Segoe UI",9),padx=10,pady=5).pack(side="left",padx=4,pady=4)
        self.modebar=tk.Frame(top,bg="#10141c");self.modebar.pack(side="right",padx=10)
        self.tabs=ttk.Notebook(self);self.tabs.pack(fill="both",expand=True,padx=7,pady=5)
        self.scene_tab=tk.Frame(self.tabs,bg=BG);self.sprite_tab=tk.Frame(self.tabs,bg=BG);self.code_tab=tk.Frame(self.tabs,bg=BG);self.nodes_tab=tk.Frame(self.tabs,bg=BG);self.assets_tab=tk.Frame(self.tabs,bg=BG)
        self.tabs.add(self.scene_tab,text="Diseño");self.tabs.add(self.code_tab,text="Código");self.tabs.add(self.nodes_tab,text="Nodos");self.tabs.add(self.sprite_tab,text="Sprites");self.tabs.add(self.assets_tab,text="Recursos")
        self.build_scene();self.build_sprite();self.build_code();self.build_nodes();self.build_assets()
        bottom=tk.Frame(self,bg="#10141c",height=26);bottom.pack(fill="x",side="bottom")
        self.status=tk.Label(bottom,text="",bg="#10141c",fg=MUTED,anchor="w",font=("Segoe UI",9));self.status.pack(fill="x",padx=10,pady=3)
    def set_status(self,msg):self.status.config(text=msg)
    def build_scene(self):
        pane=tk.PanedWindow(self.scene_tab,orient="horizontal",bg=BG,sashwidth=5,relief="flat");pane.pack(fill="both",expand=True)
        left=tk.Frame(pane,bg=PANEL,width=215);center=tk.Frame(pane,bg="#111722");right=tk.Frame(pane,bg=PANEL,width=255)
        pane.add(left,minsize=185);pane.add(center);pane.add(right,minsize=225)
        tk.Label(left,text="RECURSOS",bg=PANEL,fg=ACCENT,font=("Segoe UI",10,"bold")).pack(anchor="w",padx=10,pady=7)
        self.resource_search=tk.StringVar()
        search=tk.Entry(left,textvariable=self.resource_search,bg=PANEL2,fg=TEXT,insertbackground=TEXT,relief="flat")
        search.pack(fill="x",padx=8,pady=4);search.insert(0,"Buscar recursos...")
        self.resource_tree=ttk.Treeview(left,show="tree");self.resource_tree.pack(fill="both",expand=True,padx=6,pady=5)
        for category,items in [("Fondos",["mundo.png","cielo.png"]),("Sprites",["jugador.png","enemigo.png","moneda.png"]),("Sonidos",["salto.wav","coin.wav","musica.ogg"]),("Scripts",["nivel1.grafi"]),("Escenas",["nivel1.tscn"])]:
            parent=self.resource_tree.insert("", "end",text="📁 "+category,open=True)
            for item in items:self.resource_tree.insert(parent,"end",text="  "+item)
        tk.Button(left,text="+ Importar recurso",command=self.import_asset,bg=PANEL2,fg=TEXT,relief="flat").pack(fill="x",pad=7)
        self.center_split=tk.PanedWindow(center,orient="vertical",bg=BG,sashwidth=5,relief="flat");self.center_split.pack(fill="both",expand=True)
        viewport=tk.Frame(self.center_split,bg="#111722");dock=tk.Frame(self.center_split,bg=PANEL)
        self.center_split.add(viewport,minsize=180);self.center_split.add(dock,minsize=120)
        self.scene_canvas=tk.Canvas(viewport,bg="#18202c",highlightthickness=0);self.scene_canvas.pack(fill="both",expand=True)
        self.scene_canvas.bind("<Configure>",lambda e:self.draw_scene())
        tk.Button(viewport,text="+ Crear objeto",command=self.add_scene_object,bg=PANEL2,fg=TEXT,relief="flat").pack(anchor="w",pad=3)
        self.bottom_dock=ttk.Notebook(dock);self.bottom_dock.pack(fill="both",expand=True)
        for panel,title in [(self.code_tab,"Grafisript"),(self.nodes_tab,"Nodos"),(self.sprite_tab,"Sprites")]:self.bottom_dock.add(panel,text=title)
        tk.Label(right,text="INSPECTOR",bg=PANEL,fg=ACCENT,font=("Segoe UI",10,"bold")).pack(anchor="w",padx=10,pady=7)
        self.inspector_name=tk.StringVar(value="Jugador")
        tk.Entry(right,textvariable=self.inspector_name,bg=PANEL2,fg=TEXT,relief="flat").pack(fill="x",padx=7)
        def group(title):
            box=tk.LabelFrame(right,text=title,bg=PANEL,fg=TEXT,font=("Segoe UI",9,"bold"));box.pack(fill="x",pad=5);return box
        tr=group("Transformación")
        self.inspector_x=tk.StringVar(value="100");self.inspector_y=tk.StringVar(value="120")
        row=tk.Frame(tr,bg=PANEL);row.pack(fill="x",pad=4)
        for label,var in [("X",self.inspector_x),("Y",self.inspector_y)]:
            tk.Label(row,text=label,bg=PANEL,fg=MUTED).pack(side="left");tk.Entry(row,textvariable=var,width=6,bg=PANEL2,fg=TEXT,relief="flat").pack(side="left",pad=(2,8))
        tk.Button(tr,text="Aplicar posición al código",command=self.apply_inspector_position,bg=PANEL2,fg=TEXT,relief="flat").pack(fill="x",pad=4)
        phys=group("Física 2D")
        self.physics_enabled=tk.BooleanVar(value=True)
        tk.Checkbutton(phys,text="Habilitar física",variable=self.physics_enabled,bg=PANEL,fg=TEXT,selectcolor=PANEL2,activebackground=PANEL).pack(anchor="w",pad=3)
        self.gravity_var=tk.StringVar(value="980");self.friction_var=tk.StringVar(value="5")
        for label,var in [("Gravedad",self.gravity_var),("Fricción",self.friction_var)]:
            row=tk.Frame(phys,bg=PANEL);row.pack(fill="x",pad=3);tk.Label(row,text=label,bg=PANEL,fg=MUTED).pack(side="left");tk.Entry(row,textvariable=var,width=7,bg=PANEL2,fg=TEXT,relief="flat").pack(side="right")
        spr=group("Sprite");tk.Label(spr,text="Archivo · Animación",bg=PANEL,fg=MUTED).pack(anchor="w",pad=4);tk.Button(spr,text="Seleccionar sprite",command=self.import_sprite,bg=PANEL2,fg=TEXT,relief="flat").pack(fill="x",pad=4)
        col=group("Colisiones");self.collisions_enabled=tk.BooleanVar(value=True);tk.Checkbutton(col,text="Colisiones habilitadas",variable=self.collisions_enabled,bg=PANEL,fg=TEXT,selectcolor=PANEL2).pack(anchor="w",pad=3)
        self.draw_scene()
    def apply_inspector_position(self):
        try:x=float(self.inspector_x.get());y=float(self.inspector_y.get())
        except ValueError:messagebox.showerror("Inspector","X e Y deben ser números.");return
        self.insert_code(f"Posicion {self.inspector_name.get()} = {x:g}, {y:g}")
        self.set_status("Posición escrita en Grafisript · ejecuta para comprobar")
    def draw_scene(self):
        c=self.scene_canvas;c.delete("all");w=max(c.winfo_width(),450);h=max(c.winfo_height(),300)
        c.create_rectangle(0,0,w,h,fill="#18202c",outline="")
        for x in range(0,w,32):c.create_line(x,0,x,h,fill="#273244")
        for y in range(0,h,32):c.create_line(0,y,w,y,fill="#273244")
        # Escena de demostración en estilo pixel-art simple para el editor.
        c.create_rectangle(0,h*.70,w,h,fill="#754426",outline="")
        c.create_rectangle(0,h*.68,w,h*.72,fill="#58b849",outline="")
        c.create_rectangle(w*.15,h*.58,w*.30,h*.68,fill="#4777b6",outline="#35c8ff",width=2)
        c.create_rectangle(w*.48,h*.45,w*.70,h*.55,fill="#4777b6",outline="#35c8ff",width=2)
        c.create_rectangle(w*.60,h*.42,w*.78,h*.45,fill="#58b849",outline="")
        c.create_rectangle(w*.42,h*.55,w*.46,h*.68,fill="#9c6235",outline="#d99b5d")
        c.create_oval(w*.24,h*.50,w*.31,h*.58,fill="#47a84a",outline="#2d7734")
        c.create_oval(w*.70,h*.24,w*.78,h*.33,fill="#dc554b",outline="#ff9a83",width=2)
        c.create_text(w*.22,h*.53,text="●",fill="#7ed5ff",font=("Segoe UI",16))
        c.create_text(16,12,text="VISTA DE ESCENA",anchor="nw",fill=MUTED,font=("Segoe UI",9))
        c.create_text(16,h-18,text="Cuadrícula 32 px · escena de ejemplo",anchor="w",fill=MUTED,font=("Segoe UI",9))
    def add_liquid(self):
        self.set_status("Capa líquida creada como marcador · simulación no implementada");self.draw_scene()
    def add_scene_object(self):
        name=simpledialog.askstring("Nuevo objeto","Nombre del objeto:")
        if name:
            self.inspector_name.set(name);self.set_status("Objeto agregado al inspector: "+name+" · aún no se guarda como objeto de escena")
    def build_sprite(self):
        outer=tk.Frame(self.sprite_tab,bg=BG);outer.pack(fill="both",expand=True)
        tools=tk.Frame(outer,bg=PANEL,width=200);tools.pack(side="left",fill="y")
        tk.Label(tools,text="TALLER DE SPRITES",bg=PANEL,fg=ACCENT,font=("Segoe UI",10,"bold")).pack(padx=10,pady=12)
        self.sprite_canvas=tk.Canvas(outer,bg="#18202c",width=640,height=640,highlightthickness=1,highlightbackground="#394456");self.sprite_canvas.pack(side="left",fill="both",expand=True,padx=8,pady=8)
        self.sprite_canvas.bind("<Configure>",lambda e:self.draw_sprite());self.sprite_canvas.bind("<Button-1>",self.paint);self.sprite_canvas.bind("<B1-Motion>",self.paint)
        tk.Label(tools,text="Paleta",bg=PANEL,fg=TEXT).pack()
        colors=["#ffffff","#000000","#ff4d4d","#ff9f43","#ffe66d","#70e000","#00d4aa","#4dabf7","#4361ee","#b5179e","#9b5de5","#8d6e63","#888888"]
        pal=tk.Frame(tools,bg=PANEL);pal.pack(padx=8,pady=4)
        for i,col in enumerate(colors):tk.Button(pal,bg=col,width=2,command=lambda c=col:self.choose_color(c)).grid(row=i//4,column=i%4,padx=2,pady=2)
        tk.Button(tools,text="Elegir color",command=self.pick_color,bg=PANEL2,fg=TEXT,relief="flat").pack(fill="x",pad=5)
        tk.Button(tools,text="🖌 Pintar",command=lambda:self.set_mode("pintar"),bg=PANEL2,fg=TEXT,relief="flat").pack(fill="x",pad=5)
        tk.Button(tools,text="⌫ Borrador",command=lambda:self.set_mode("borrar"),bg=PANEL2,fg=TEXT,relief="flat").pack(fill="x",pad=5)
        tk.Button(tools,text="Importar imagen",command=self.import_sprite,bg=PANEL2,fg=TEXT,relief="flat").pack(fill="x",pad=5)
        tk.Button(tools,text="▶ Reproducir animación",command=self.toggle_animation,bg=PANEL2,fg=TEXT,relief="flat").pack(fill="x",pad=5)
        tk.Button(tools,text="Exportar PNG",command=self.export_sprite,bg=PANEL2,fg=TEXT,relief="flat").pack(fill="x",pad=5)
        tk.Button(tools,text="Exportar atlas",command=self.export_atlas,bg=PANEL2,fg=TEXT,relief="flat").pack(fill="x",pad=5)
        tk.Button(tools,text="Limpiar fotograma",command=self.clear_frame,bg=PANEL2,fg=TEXT,relief="flat").pack(fill="x",pad=5)
        tk.Label(tools,text="Tamaño: 32×32\nDibuja pixel a pixel\n",bg=PANEL,fg=MUTED,justify="left").pack(padx=10,pady=8)
        timeline=tk.Frame(outer,bg=PANEL);timeline.pack(side="bottom",fill="x")
        tk.Label(timeline,text="ANIMACIÓN · FOTOGRAMAS",bg=PANEL,fg=ACCENT).pack(side="left",pad=10)
        self.frame_list=tk.Listbox(timeline,height=3,bg=PANEL2,fg=TEXT,width=30);self.frame_list.pack(side="left",pad=6)
        self.frame_list.bind("<<ListboxSelect>>",self.select_frame)
        tk.Button(timeline,text="+ Fotograma",command=self.add_frame,bg=PANEL2,fg=TEXT,relief="flat").pack(side="left",pad=5)
        tk.Button(timeline,text="Duplicar",command=self.duplicate_frame,bg=PANEL2,fg=TEXT,relief="flat").pack(side="left",pad=5)
        tk.Button(timeline,text="Eliminar",command=self.delete_frame,bg=PANEL2,fg=TEXT,relief="flat").pack(side="left",pad=5)
        tk.Label(timeline,text="FPS",bg=PANEL,fg=TEXT).pack(side="left",pad=(14,2));self.fps=tk.StringVar(value="8");tk.Entry(timeline,textvariable=self.fps,width=4).pack(side="left")
        self.refresh_frames();self.draw_sprite()
    def toggle_animation(self):
        if self.playing:self.playing=False;self.set_status("Animación detenida");return
        self.playing=True;self.animate()
    def animate(self):
        if not self.playing:return
        self.frame_index=(self.frame_index+1)%len(self.frames);self.refresh_frames();self.draw_sprite()
        try:delay=max(20,int(1000/float(self.fps.get())))
        except Exception:delay=125
        self.after(delay,self.animate)
    def set_mode(self,m):self.paint_mode=m
    def choose_color(self,c):self.pixel_color=c
    def pick_color(self):
        c=colorchooser.askcolor(color=self.pixel_color,title="Color del pincel")[1]
        if c:self.pixel_color=c
    def draw_sprite(self):
        c=self.sprite_canvas;c.delete("all");w=max(c.winfo_width(),300);h=max(c.winfo_height(),300);size=min(w,h)-36;cell=size/32;x0=(w-size)/2;y0=(h-size)/2
        self.cells={"cell":cell,"x":x0,"y":y0}
        for y,row in enumerate(self.frames[self.frame_index]):
            for x,col in enumerate(row):
                x1=x0+x*cell;y1=y0+y*cell
                c.create_rectangle(x1,y1,x1+cell,y1+cell,fill="#303847" if (x+y)%2 else "#252d3a",outline="#394456",width=.3)
                if col!="#00000000":c.create_rectangle(x1+1,y1+1,x1+cell-1,y1+cell-1,fill=col,outline="")
        c.create_text(w/2,14,text=f"Fotograma {self.frame_index+1} · 32×32",fill=MUTED)
    def paint(self,e):
        if not self.cells:return
        cell=self.cells["cell"];x=int((e.x-self.cells["x"])/cell);y=int((e.y-self.cells["y"])/cell)
        if 0<=x<32 and 0<=y<32:self.frames[self.frame_index][y][x]="#00000000" if self.paint_mode=="borrar" else self.pixel_color;self.draw_sprite()
    def clear_frame(self):self.frames[self.frame_index]=self.blank_frame();self.draw_sprite()
    def refresh_frames(self):
        self.frame_list.delete(0,"end")
        for i in range(len(self.frames)):self.frame_list.insert("end",f"Fotograma {i+1}")
        self.frame_list.selection_set(self.frame_index)
    def select_frame(self,e=None):
        sel=self.frame_list.curselection()
        if sel:self.frame_index=sel[0];self.draw_sprite()
    def add_frame(self):self.frames.append(self.blank_frame());self.frame_index=len(self.frames)-1;self.refresh_frames();self.draw_sprite()
    def duplicate_frame(self):self.frames.append([r[:] for r in self.frames[self.frame_index]]);self.frame_index=len(self.frames)-1;self.refresh_frames();self.draw_sprite()
    def delete_frame(self):
        if len(self.frames)<=1:return
        del self.frames[self.frame_index];self.frame_index=max(0,self.frame_index-1);self.refresh_frames();self.draw_sprite()
    def import_sprite(self):
        if Image is None:messagebox.showerror("Falta Pillow","Instala Pillow para importar imágenes.");return
        path=filedialog.askopenfilename(title="Importar sprite",filetypes=[("Imágenes","*.png *.gif *.bmp *.jpg *.jpeg"),("Todos","*.*")])
        if not path:return
        try:
            im=Image.open(path).convert("RGBA").resize((32,32),Image.Resampling.NEAREST);self.frames=[self.blank_frame()]
            for y in range(32):
                for x in range(32):
                    r,g,b,a=im.getpixel((x,y));self.frames[0][y][x]=f"#{r:02x}{g:02x}{b:02x}" if a else "#00000000"
            self.frame_index=0;self.refresh_frames();self.draw_sprite();self.add_asset(path,"sprite")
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
        pane=tk.PanedWindow(self.code_tab,orient="horizontal",bg=BG,sashwidth=5);pane.pack(fill="both",expand=True)
        left=tk.Frame(pane,bg=PANEL,width=200);right=tk.Frame(pane,bg="#10141c")
        pane.add(left,minsize=180);pane.add(right)
        tk.Label(left,text="GRAFISRIPT",bg=PANEL,fg=ACCENT,font=("Segoe UI",11,"bold")).pack(anchor="w",pad=10)
        snippets={"Mostrar":"Mostrar \"Texto\"","Variable":"Crear variable Nombre = 10","Condición":"Si Nombre > 0 entonces\n    Mostrar \"Correcto\"\nFin_si","Bucle":"Repetir 5 veces\n    Mostrar \"Hola\"\nFin_repetir","Lista":"Crear lista Elementos = [\"A\", \"B\"]"}
        for title,code in snippets.items():tk.Button(left,text=title,command=lambda c=code:self.insert_code(c),bg=PANEL2,fg=TEXT,relief="flat").pack(fill="x",pad=5)
        self.code=tk.Text(right,bg="#10141c",fg="#d8e4f2",insertbackground="white",font=("Consolas",12),wrap="none",undo=True);self.code.pack(fill="both",expand=True)
        self.code.insert("1.0",START_CODE)
        outputbox=tk.Frame(self.code_tab,bg=PANEL);outputbox.pack(fill="x")
        tk.Label(outputbox,text="SALIDA / DIAGNÓSTICOS",bg=PANEL,fg=ACCENT).pack(anchor="w",pad=5)
        self.output=tk.Text(outputbox,height=6,bg="#0c1016",fg=GREEN,font=("Consolas",10));self.output.pack(fill="x",pad=5)
        tk.Button(outputbox,text="Ejecutar script (modo prototipo)",command=self.run_code,bg=PANEL2,fg=TEXT,relief="flat").pack(anchor="e",pad=6)
    def insert_code(self,s):self.code.insert("insert",s+"\n")
    def run_code(self):
        code=self.code.get("1.0","end-1c")
        try:
            result=Runtime().run(code)
            self.output.delete("1.0","end")
            self.output.insert("1.0",result or "Script ejecutado correctamente (sin salida).")
            self.set_status("Grafisript ejecutado · intérprete inicial")
        except Exception as ex:
            self.output.delete("1.0","end")
            self.output.insert("1.0",f"Error de Grafisript: {ex}")
            self.set_status("Grafisript · error de ejecución")
    def build_nodes(self):
        head=tk.Frame(self.nodes_tab,bg=PANEL);head.pack(fill="x")
        tk.Label(head,text="GRAFI-NODOS · editor visual inicial",bg=PANEL,fg=ACCENT,font=("Segoe UI",10,"bold")).pack(side="left",pad=10)
        for n in ["Evento","Mostrar","Variable","Condición","Movimiento","Colisión","Audio","Animación"]:
            tk.Button(head,text="+ "+n,command=lambda name=n:self.add_node(name),bg=PANEL2,fg=TEXT,relief="flat").pack(side="left",pad=3)
        self.node_canvas=tk.Canvas(self.nodes_tab,bg="#111722",highlightthickness=0);self.node_canvas.pack(fill="both",expand=True)
        self.node_canvas.bind("<Button-1>",self.node_click);self.node_canvas.bind("<B1-Motion>",self.node_drag);self.node_canvas.bind("<ButtonRelease-1>",lambda e:setattr(self,"drag_node",None))
        tk.Label(self.nodes_tab,text="Nodos coloridos · clic en dos nodos para conectar · arrastra para organizar. Las conexiones son visuales (la ejecución por nodos aún no está conectada).",bg=PANEL,fg=MUTED).pack(anchor="w",pad=5)
        self.add_node("Evento");self.add_node("Movimiento");self.add_node("Colisión")
    def add_node(self,name):
        if not hasattr(self,"node_canvas"):return
        x=60+len(self.node_items)*70;y=70+(len(self.node_items)%4)*85
        node_color=NODE_COLORS.get(name,"#35445a")
        item=self.node_canvas.create_rectangle(x,y,x+170,y+65,fill=node_color,outline="#6caeff",width=1.5)
        text=self.node_canvas.create_text(x+85,y+25,text=name,fill="#f5f8ff",font=("Segoe UI",10,"bold"))
        port=self.node_canvas.create_oval(x+160,y+26,x+174,y+40,fill="#b7f36b",outline="#273444",width=1)
        self.node_items.append((item,text,port,x,y,name));self.set_status(f"Nodo agregado: {name} · prototipo visual")
    def node_click(self,e):
        found=self.node_canvas.find_closest(e.x,e.y)
        for i,items in enumerate(self.node_items):
            if found[0] in items[:3]:
                if self.node_pick is None:
                    self.node_pick=i;self.set_status("Nodo seleccionado · pulsa otro para enlazar")
                elif self.node_pick!=i:
                    self.node_links.append((self.node_pick,i));self.node_pick=None;self.draw_node_links()
                    self.set_status("Conexión visual añadida · todavía no genera lógica")
                self.drag_node=i;return
    def draw_node_links(self):
        self.node_canvas.delete("link")
        for a,b in self.node_links:
            A=self.node_items[a];B=self.node_items[b]
            self.node_canvas.create_line(A[3]+170,A[4]+33,B[3],B[4]+33,fill="#b7f36b",width=3,arrow="last",tags="link")
    def node_drag(self,e):
        if self.drag_node is None:return
        item,text,port,x,y,name=self.node_items[self.drag_node];dx=e.x-x;dy=e.y-y
        self.node_canvas.coords(item,x+dx,y+dy,x+dx+170,y+dy+65);self.node_canvas.coords(text,x+dx+85,y+dy+20);self.node_canvas.coords(port,x+dx+160,y+dy+26,x+dx+174,y+dy+40)
        self.node_items[self.drag_node]=(item,text,port,x+dx,y+dy,name)
        self.draw_node_links()
    def build_assets(self):
        self.asset_tree=ttk.Treeview(self.assets_tab,columns=("tipo","ruta"),show="headings");self.asset_tree.heading("tipo",text="Tipo");self.asset_tree.heading("ruta",text="Archivo / ruta");self.asset_tree.column("tipo",width=140);self.asset_tree.pack(fill="both",expand=True,padx=12,pady=12)
        controls=tk.Frame(self.assets_tab,bg=PANEL);controls.pack(fill="x")
        for label,cmd in [("Importar sprite / imagen",self.import_asset),("Importar fondo",self.import_background),("Importar audio",self.import_audio),("Abrir carpeta",self.open_assets_folder)]:
            tk.Button(controls,text=label,command=cmd,bg=PANEL2,fg=TEXT,relief="flat").pack(side="left",pad=8)
    def add_asset(self,path,kind):
        self.assets.append({"path":path,"type":kind});self.asset_tree.insert("","end",values=(kind,path))
    def import_asset(self):
        paths=filedialog.askopenfilenames(title="Importar recursos",filetypes=[("Recursos","*.png *.jpg *.jpeg *.gif *.bmp *.wav *.mp3 *.ogg *.flac"),("Todos","*.*")])
        for p in paths:self.add_asset(p,"audio" if validar_audio(p) else "imagen/recurso")
    def import_background(self):
        p=filedialog.askopenfilename(title="Seleccionar fondo",filetypes=[("Imagen","*.png *.jpg *.jpeg *.bmp")])
        if p:self.add_asset(p,"fondo")
    def import_audio(self):
        p=filedialog.askopenfilename(title="Seleccionar sonido",filetypes=[("Audio","*.wav *.mp3 *.ogg *.flac")])
        if p:self.add_asset(p,"audio")
    def open_assets_folder(self):
        if not self.project:self.new_project()
        folder=self.project/"Recursos";folder.mkdir(exist_ok=True)
        try:os.startfile(folder)
        except Exception:subprocess.Popen(["xdg-open",str(folder)])
    def new_project(self):
        folder=filedialog.askdirectory(title="Selecciona la carpeta para tu proyecto")
        if not folder:return
        self.project=Path(folder);(self.project/"Recursos").mkdir(exist_ok=True);(self.project/"Escenas").mkdir(exist_ok=True)
        self.set_status("Proyecto creado en "+folder)
    def open_project(self):
        folder=filedialog.askdirectory(title="Abrir carpeta de proyecto")
        if not folder:return
        self.project=Path(folder);self.set_status("Proyecto abierto: "+folder)
        p=self.project/"Proyecto.blockforge.json"
        if p.exists():
            try:
                data=json.loads(p.read_text(encoding="utf-8"));self.code.delete("1.0","end");self.code.insert("1.0",data.get("grafisript",START_CODE));self.assets=[]
                for a in data.get("assets",[]):self.add_asset(a["path"],a["type"])
            except Exception as e:messagebox.showwarning("Proyecto",f"No se pudo leer el archivo de proyecto: {e}")
    def save_project(self):
        if not self.project:
            folder=filedialog.askdirectory(title="Carpeta del proyecto")
            if not folder:return
            self.project=Path(folder)
        (self.project/"Recursos").mkdir(exist_ok=True)
        data={"nombre":self.project.name,"grafisript":self.code.get("1.0","end-1c"),"assets":self.assets,"fps":self.fps.get(),"frames":self.frames,"version":"prototipo-0.1"}
        (self.project/"Proyecto.blockforge.json").write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
        (self.project/"main.grafi").write_text(data["grafisript"],encoding="utf-8")
        self.set_status("Proyecto guardado · "+str(self.project))
if __name__=="__main__":
    if Image is None:print("Aviso: Pillow no está instalado. Instala con: pip install pillow")
    app=Studio();app.mainloop()
