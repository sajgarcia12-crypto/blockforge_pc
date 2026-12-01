"""Standalone runtime used by exported BlockForge games."""
import json, os, sys, time, math
from pathlib import Path
import tkinter as tk
try:
 from PIL import Image,ImageTk
except ImportError: Image=ImageTk=None
from core.script_scene_host import ScriptSceneHost
from core.physics2d import step_physics,hitbox_rect
try:
 from core.audio_assets import AudioPlayer
except ModuleNotFoundError:
 from studio_pc.core.audio_assets import AudioPlayer

def bundle_path(rel):
 base=Path(getattr(sys,"_MEIPASS",Path(__file__).resolve().parent))
 return base/rel

def make_game_audio_callback(audio_player, root=None):
 base=Path(root or getattr(sys,"_MEIPASS",Path(__file__).resolve().parent)).resolve()
 def play(path):
  if path in (None,""):
   audio_player.stop();return
  candidate=Path(str(path)).expanduser()
  if not candidate.is_absolute():candidate=base/"Recursos"/"Audio"/candidate
  candidate=candidate.resolve()
  try:candidate.relative_to(base)
  except ValueError:raise ValueError("La ruta de audio debe permanecer dentro del juego exportado.")
  audio_player.play(str(candidate),1.0)
 return play

def clamp_camera_center(cx,cy,viewport_w,viewport_h,zoom,world_w,world_h,bounds=True,y_anchor=0.45):
 if not bounds:return cx,cy
 zoom=max(0.05,float(zoom));vw=max(1.0,float(viewport_w));vh=max(1.0,float(viewport_h));ww=max(1.0,float(world_w));wh=max(1.0,float(world_h))
 half_w=vw/(2.0*zoom);top=vh*max(0.0,min(1.0,float(y_anchor)))/zoom;bottom=vh*(1.0-max(0.0,min(1.0,float(y_anchor))))/zoom
 cx=ww/2.0 if ww<=vw/zoom else max(half_w,min(ww-half_w,float(cx)))
 cy=wh/2.0 if wh<=vh/zoom else max(top,min(wh-bottom,float(cy)))
 return cx,cy

def object_script_controls(obj, host):
 return bool(obj.get("script_enabled",True) and obj.get("attached_script") and obj.get("attached_script") in getattr(host,"runtimes",{}))

def find_transition_zone_request(objects, player_index, current_scene_name):
 try:
  if not objects or not isinstance(player_index,int) or not 0<=player_index<len(objects):return None
  player=objects[player_index];ps=player.get("size",48);pw,ph=ps if isinstance(ps,(list,tuple)) and len(ps)==2 else (ps,ps)
  px,py=float(player.get("x",0)),float(player.get("y",0))
  if not all(math.isfinite(float(v)) and float(v)>0 for v in (pw,ph)) or not all(math.isfinite(v) for v in (px,py)):return None
  for zone in objects:
   config=zone.get("transition_zone")
   if not isinstance(config,dict) or not zone.get("visible",True):continue
   zs=zone.get("size",48);zw,zh=zs if isinstance(zs,(list,tuple)) and len(zs)==2 else (zs,zs)
   zx,zy=float(zone.get("x",0)),float(zone.get("y",0))
   if not all(math.isfinite(float(v)) and float(v)>0 for v in (zw,zh)) or not all(math.isfinite(v) for v in (zx,zy)):continue
   if px<zx+zw and px+pw>zx and py<zy+zh and py+ph>zy:
    dest=str(config.get("scene","")).strip()
    if dest and dest!=str(current_scene_name):
     try:fade=max(.05,min(5.0,float(config.get("fade_seconds",.35))))
     except (TypeError,ValueError):fade=.35
     spawn=config.get("spawn")
     if not isinstance(spawn,(list,tuple)) or len(spawn)!=2:spawn=None
     return {"scene":dest,"fade_seconds":fade,"spawn":spawn}
 except (TypeError,ValueError,IndexError,OverflowError):
  return None
 return None

class Game:
 def __init__(self):
  data=json.loads(bundle_path("game_data/game.json").read_text(encoding="utf-8"))
  self.data=data;self.scenes=data.get("scenes",[]);self.scene_index=0;self.scripts=data.get("scripts",{})
  self.audio_player=AudioPlayer();self.audio_callback=make_game_audio_callback(self.audio_player)
  self.win=tk.Tk();self.win.title(data.get("name","Juego"));self.win.geometry("960x600");self.win.minsize(480,320)
  self.canvas=tk.Canvas(self.win,bg="#18202c",highlightthickness=0);self.canvas.pack(fill="both",expand=True)
  self.keys=set();self.win.bind("<KeyPress>",lambda e:self.keys.add(e.keysym.lower()));self.win.bind("<KeyRelease>",lambda e:self.keys.discard(e.keysym.lower()));self.win.bind("<Escape>",lambda e:self.close());self.win.protocol("WM_DELETE_WINDOW",self.close)
  self.objects=[];self.velocities={};self.grounded=set();self.pairs=set();self.particles=[];self.transition_state=None;self.last=time.perf_counter();self.fps_time=self.last;self.fps_count=0;self.fps=0;self.scenehost=None
  if not self.scenes:raise ValueError('El juego exportado no contiene escenas.')
  self.load_scene(0);self.win.after(16,self.tick)
 def scene_index_by_name(self,name):
  return next((i for i,scene in enumerate(self.scenes) if str(scene.get('name',''))==str(name)),None)
 def load_scene(self,index):
  if not isinstance(index,int) or index<0 or index>=len(self.scenes):raise IndexError('Índice de escena inválido.')
  self.scene_index=index;scene=self.scenes[index];self.objects=[dict(o) for o in scene.get("objects",[])];self.player=next((i for i,o in enumerate(self.objects) if o.get("is_player") or o.get("sprite_role")=="Jugador"),0)
  self.velocities={i:[float(o.get("vx",0)),float(o.get("vy",0))] for i,o in enumerate(self.objects)};self.grounded=set();self.pairs=set()
  self.cfg=scene.get("camera",{});self.zoom=max(.5,min(3,float(self.cfg.get("zoom",1))));self.world_w=max(1,float(self.cfg.get("world_width",2000)));self.world_h=max(1,float(self.cfg.get("world_height",600)));self.cx=self.cy=0
  if self.objects:
   o=self.objects[self.player];size=o.get("size",48);sx,sy=size if isinstance(size,(list,tuple)) else (size,size);self.cx=float(o.get("x",0))+sx/2;self.cy=float(o.get("y",0))+sy/2
  self.host=ScriptSceneHost(self.objects,self.scripts,audio_player=self.audio_callback,project_root=str(bundle_path("")),scene_name=scene.get("name","Principal"));self.errors=list(self.host.start());self.cache={};self.bgphoto=None;self.runtime_message=None
 def transition_zone_request(self):
  if not self.objects or not self.host:return None
  return find_transition_zone_request(self.objects,self.player,self.scenes[self.scene_index].get("name",""))
 def draw(self):
  c=self.canvas;c.delete("all");w=max(1,c.winfo_width());h=max(1,c.winfo_height());scene=self.scenes[self.scene_index]
  c.configure(bg=scene.get("background_color","#18202c"))
  bg=scene.get("background_image")
  if bg and Image and ImageTk:
   try:
    p=bundle_path(bg);key=("background",str(p),w,h);photo=self.cache.get(key)
    if photo is None:
     im=Image.open(p).convert("RGBA");im.thumbnail((w,h));photo=ImageTk.PhotoImage(im);self.cache[key]=photo
     if len(self.cache)>80:self.cache.pop(next(iter(self.cache)))
    self.bgphoto=photo;c.create_image(w/2,h/2,image=photo)
   except Exception:pass
  ox=w/2-self.cx*self.zoom;oy=h*.45-self.cy*self.zoom;ground=float(self.cfg.get("world_height",600))
  for i,o in enumerate(self.objects):
   if not o.get("visible",True):continue
   size=o.get("size",48);sx,sy=size if isinstance(size,(list,tuple)) else (size,size);x=ox+float(o.get("x",0))*self.zoom;y=oy+float(o.get("y",0))*self.zoom;rw=max(1,sx*self.zoom);rh=max(1,sy*self.zoom)
   drawn=False
   sprite=o.get("sprite")
   if sprite and Image and ImageTk:
    try:
     path=bundle_path(sprite);stat=path.stat();key=(str(path),stat.st_mtime_ns,rw,rh,float(o.get("rotation",0)))
     if not hasattr(self,"cache"):self.cache={}
     photo=self.cache.get(key)
     if photo is None:
      im=Image.open(path).convert("RGBA").resize((int(rw),int(rh)))
      rot=float(o.get("rotation",0))
      if rot:im=im.rotate(-rot,expand=False)
      photo=ImageTk.PhotoImage(im);self.cache[key]=photo
      if len(self.cache)>80:self.cache.pop(next(iter(self.cache)))
     c.create_image(x+rw/2,y+rh/2,image=photo);drawn=True
    except Exception:pass
   color="#ffe66d" if i==self.player else o.get("color","#4777b6")
   c.create_rectangle(x,y,x+rw,y+rh,outline=color,width=2,fill="" if drawn else color)
   c.create_text(x+rw/2,y-8,text=o.get("name","Objeto"),fill="white")
  c.create_text(10,10,anchor="nw",fill="#b7f36b",text=f"{self.data.get('name','Juego')}   FPS {self.fps}")
  if self.runtime_message:c.create_text(10,34,anchor='nw',fill='#ffaaaa',text=self.runtime_message)
  if self.transition_state:
   alpha=float(self.transition_state.get("alpha",0))
   if alpha>=.75:c.create_rectangle(0,0,w,h,fill="#000000",outline="")
   elif alpha>=.5:c.create_rectangle(0,0,w,h,fill="#000000",outline="",stipple="gray50")
   elif alpha>=.25:c.create_rectangle(0,0,w,h,fill="#000000",outline="",stipple="gray25")
 def tick(self):
  if not self.win.winfo_exists():return
  now=time.perf_counter();dt=min(.04,max(0,now-self.last));self.last=now;self.pairs=set()
  if self.transition_state:
   tr=self.transition_state;tr["elapsed"]+=dt;dur=max(.05,float(tr.get("duration",.35)))
   if tr["phase"]=="fade_out":
    tr["alpha"]=min(1.0,tr["elapsed"]/dur)
    if tr["alpha"]>=1:
     idx=self.scene_index_by_name(tr["scene"])
     if idx is None:self.runtime_message="Escena destino no encontrada: "+str(tr["scene"]);self.transition_state=None
     else:
      spawn=tr.get("spawn");self.load_scene(idx)
      if spawn and self.objects:
       try:
        sx,sy=float(spawn[0]),float(spawn[1])
        if math.isfinite(sx) and math.isfinite(sy):
         self.objects[self.player]["x"]=sx;self.objects[self.player]["y"]=sy;self.cx=sx;self.cy=sy
       except (TypeError,ValueError,IndexError):self.runtime_message="Punto de entrada inválido; se usó el inicio de escena."
      self.transition_state={"phase":"fade_in","elapsed":0.0,"duration":dur,"alpha":1.0,"scene":tr["scene"]}
   else:
    tr["alpha"]=max(0.0,1.0-tr["elapsed"]/dur)
    if tr["alpha"]<=0:self.transition_state=None
   self.draw();self.win.after(16,self.tick);return
  if self.objects:
   for i,o in enumerate(self.objects):o["on_ground"]=i in self.grounded
   ctl=self.data.get("controls",{});left=set(str(x).lower() for x in ctl.get("left",["a","left"]));right=set(str(x).lower() for x in ctl.get("right",["d","right"]));jump=set(str(x).lower() for x in ctl.get("jump",["space","w","up"]))
   self.host.update(dt,{"Tecla_Izquierda":bool(self.keys&left),"Tecla_Derecha":bool(self.keys&right),"Tecla_Saltar":bool(self.keys&jump)},now)
   self.errors=list(self.host.errors)
   transition=self.host.requested_transition or self.transition_zone_request()
   if transition and not self.transition_state:
    try:duration=max(0.05,min(5.0,float(transition.get("fade_seconds",0.35))))
    except (TypeError,ValueError):duration=0.35
    self.transition_state={"phase":"fade_out","elapsed":0.0,"duration":duration,"alpha":0.0,"scene":str(transition.get("scene","")),"spawn":transition.get("spawn")}
    self.draw();self.win.after(16,self.tick);return
   requested=self.host.requested_scene
   if requested:
    target=self.scene_index_by_name(requested)
    if target is not None:
     self.load_scene(target);self.win.after(16,self.tick);return
    self.runtime_message='Escena solicitada no encontrada: '+str(requested)
   p=self.objects[self.player];v=self.velocities.setdefault(self.player,[0.,0.]);direction=int(bool(self.keys&right))-int(bool(self.keys&left))
   script_controls_player=object_script_controls(p,self.host)
   if p.get("physics",True) and not script_controls_player:
    accel=max(50,float(p.get("move_acceleration",1800)));speed=max(40,float(p.get("move_speed",260)));v[0]=max(-speed,min(speed,v[0]+direction*accel*dt))
    if not direction:v[0]*=max(0,1-float(p.get("move_braking",2200))*dt)
    if self.keys&jump and self.player in self.grounded:v[1]=-float(p.get("jump_force",430));self.grounded.discard(self.player)
   self.pairs=step_physics(self.objects,self.velocities,self.grounded,dt,self.world_h)
   for i,o in enumerate(self.objects):
    vv=self.velocities.get(i,[0,0]);o["vx"],o["vy"]=vv;o["on_ground"]=i in self.grounded
   if self.cfg.get("follow",True):
    o=p;size=o.get("size",48);sx,sy=size if isinstance(size,(list,tuple)) else (size,size);tx=float(o.get("x",0))+sx/2+float(self.cfg.get("offset_x",0));ty=float(o.get("y",0))+sy/2+float(self.cfg.get("offset_y",0));dzx=float(self.cfg.get("deadzone_x",0));dzy=float(self.cfg.get("deadzone_y",0))
    if abs(tx-self.cx)>dzx:self.cx+=(tx-self.cx-(dzx if tx>self.cx else -dzx))*min(1,float(self.cfg.get("smooth",8))*dt)
    if abs(ty-self.cy)>dzy:self.cy+=(ty-self.cy-(dzy if ty>self.cy else -dzy))*min(1,float(self.cfg.get("smooth",8))*dt)
  self.cx,self.cy=clamp_camera_center(self.cx,self.cy,self.canvas.winfo_width(),self.canvas.winfo_height(),self.zoom,self.world_w,self.world_h,self.cfg.get("bounds",True))
  self.fps_count+=1
  if now-self.fps_time>=1:self.fps=self.fps_count;self.fps_count=0;self.fps_time=now
  self.draw();self.win.after(16,self.tick)
 def close(self):
  try:self.audio_player.stop()
  except Exception:pass
  try:self.win.destroy()
  except tk.TclError:pass
 def run(self):self.win.mainloop()
if __name__=="__main__":Game().run()
