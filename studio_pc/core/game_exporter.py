"""Exportación de juegos BlockForge a ejecutables nativos (Windows/Linux)."""
from __future__ import annotations
import copy, json, os, platform, shutil, subprocess, sys, tempfile
from pathlib import Path

def platform_target():
    system=platform.system().lower()
    if system not in ("windows","linux"):
        raise RuntimeError("La exportación solo está habilitada para Windows y Linux por ahora.")
    return system

def _safe_name(name):
    clean="".join(c if c.isalnum() or c in "-_" else "_" for c in str(name)).strip("_")
    return clean[:64] or "Juego"

def prepare_bundle(project_root, snapshot, output_dir, target=None):
    """Copy data/resources and rewrite all resource references to portable paths."""
    root=Path(project_root).resolve();out=Path(output_dir).resolve();target=target or platform_target()
    if target not in ("windows","linux"):raise ValueError("Destino no compatible.")
    if not isinstance(snapshot,dict):raise ValueError("El proyecto no tiene datos válidos.")
    scenes=copy.deepcopy(snapshot.get("scenes") or [{"name":"Escena 1","objects":snapshot.get("scene_objects",[])}])
    scripts=copy.deepcopy(snapshot.get("scripts") or {"Principal":snapshot.get("grafisript","")})
    if not isinstance(scenes,list) or not scenes:raise ValueError("El proyecto no tiene escenas.")
    if not isinstance(scripts,dict) or any(not isinstance(k,str) or not isinstance(v,str) for k,v in scripts.items()):
        raise ValueError("Los scripts deben ser un diccionario de nombres y código de texto.")
    scene_names=[]
    for scene in scenes:
        if not isinstance(scene,dict) or not isinstance(scene.get("objects",[]),list):
            raise ValueError("Hay una escena con formato inválido.")
        name=str(scene.get("name") or "").strip()
        if not name:raise ValueError("Cada escena debe tener nombre.")
        if name in scene_names:raise ValueError(f"Nombre de escena duplicado: {name}")
        scene_names.append(name)
        if any(not isinstance(o,dict) for o in scene.get("objects",[])):
            raise ValueError(f"La escena {name} contiene un objeto inválido.")
    from .script_scene_host import ScriptSceneHost
    script_errors=[]
    for scene in scenes:
        check_objects=copy.deepcopy(scene.get("objects",[]))
        check=ScriptSceneHost(check_objects,scripts,audio_player=lambda _path: None,project_root=str(root),scene_name=scene.get("name","Principal"))
        check.start()
        check.update(0.0,{"Tecla_Izquierda":False,"Tecla_Derecha":False,"Tecla_Saltar":False},now=0.0)
        script_errors.extend(check.errors)
    if script_errors:
        raise ValueError("Errores de scripts detectados antes de exportar:\\n"+"\\n".join(script_errors))
    missing=[]
    resources=root/"Recursos"
    if resources.is_dir():shutil.copytree(resources,out/"Recursos",dirs_exist_ok=True)
    else:(out/"Recursos").mkdir(parents=True,exist_ok=True)
    copied_external={}
    def portable(path):
        if not path:return path
        raw=str(path);p=Path(raw).expanduser()
        if not p.is_absolute():
            candidate=root/p
            if candidate.exists():p=candidate
        try:
            relative=p.resolve().relative_to(root)
            if (out/relative).exists():return relative.as_posix()
        except (ValueError,OSError):pass
        if p.is_file():
            source=p.resolve()
            if source in copied_external:return copied_external[source]
            # Keep same-name external assets distinct; never silently reuse another file.
            base=p.name or "recurso"
            dest=out/"Recursos"/"Otros"/base
            dest.parent.mkdir(parents=True,exist_ok=True)
            if dest.exists() and dest.read_bytes()!=p.read_bytes():
                stem,suffix=p.stem,p.suffix;counter=2
                while True:
                    candidate=dest.with_name(f"{stem}_{counter}{suffix}")
                    if not candidate.exists() or candidate.read_bytes()==p.read_bytes():
                        dest=candidate;break
                    counter+=1
            if not dest.exists():shutil.copy2(p,dest)
            portable_path=dest.relative_to(out).as_posix()
            copied_external[source]=portable_path
            return portable_path
        missing.append(raw);return raw
    for scene in scenes:
        for obj in scene.get("objects",[]):
            if obj.get("sprite"):obj["sprite"]=portable(obj["sprite"])
        if scene.get("background_image"):scene["background_image"]=portable(scene["background_image"])
    for asset in snapshot.get("assets",[]):
        if isinstance(asset,dict) and asset.get("path"):portable(asset["path"])
    if missing:raise FileNotFoundError("Recursos ausentes: "+", ".join(dict.fromkeys(missing)))
    game={"format":"blockforge-game","version":1,"name":snapshot.get("nombre",root.name),"scenes":scenes,"scripts":scripts,"controls":copy.deepcopy(snapshot.get("controls",{})),"sprite_animations":copy.deepcopy(snapshot.get("sprite_animations",{})),"animation_fps":copy.deepcopy(snapshot.get("animation_fps",{})),"animation_loop":snapshot.get("animation_loop",True)}
    (out/"game.json").write_text(json.dumps(game,ensure_ascii=False,indent=2),encoding="utf-8")
    return game

def build_game(project_root,snapshot,output_dir,target=None,progress=None):
    target=target or platform_target()
    if target!=platform_target():raise RuntimeError(f"Solo puedes compilar {target} desde {platform_target()}. La compilación cruzada no está soportada.")
    output=Path(output_dir).resolve();output.mkdir(parents=True,exist_ok=True)
    name=_safe_name(snapshot.get("nombre") or Path(project_root).name)
    stage=Path(tempfile.mkdtemp(prefix="blockforge-export-"))
    try:
        prepare_bundle(project_root,snapshot,stage,target)
        script=Path(__file__).resolve().parent.parent/"runtime_juego.py"
        if not script.is_file():raise FileNotFoundError(f"No se encontró el runtime de juego: {script}")
        if progress:progress("Preparando runtime y recursos…")
        python_cmd=[sys.executable]
        if getattr(sys,"frozen",False):
            python_cmd=None
            candidates=[shutil.which("python"),shutil.which("python3")]
            if target=="windows" and shutil.which("py"):candidates.append(shutil.which("py"))
            for candidate in candidates:
                if not candidate:continue
                cmd=[candidate,"-3"] if target=="windows" and Path(candidate).name.lower()=="py.exe" else [candidate]
                try:probe=subprocess.run(cmd+["-c","import PyInstaller"],capture_output=True,text=True,timeout=15)
                except (OSError,subprocess.TimeoutExpired):continue
                if probe.returncode==0:python_cmd=cmd;break
            if python_cmd is None:
                raise RuntimeError("Exportar desde la versión empaquetada requiere Python 3 y PyInstaller instalados. Instala Python y ejecuta: python -m pip install pyinstaller")
        else:
            try:probe=subprocess.run(python_cmd+["-c","import PyInstaller"],capture_output=True,text=True,timeout=15)
            except subprocess.TimeoutExpired as exc:raise RuntimeError("La comprobación de PyInstaller agotó el tiempo.") from exc
            if probe.returncode!=0:raise RuntimeError("Falta PyInstaller. Instálalo con: python -m pip install pyinstaller")
        args=["--noconfirm","--clean","--onefile","--windowed","--name",name,"--collect-all","PIL","--add-data",str(stage/"game.json")+os.pathsep+"game_data",str(script),"--distpath",str(output),"--workpath",str(stage/"build"),"--specpath",str(stage)]
        if (stage/"Recursos").exists():args.extend(["--add-data",str(stage/"Recursos")+os.pathsep+"Recursos"])
        if progress:progress("Compilando ejecutable nativo…")
        try:result=subprocess.run(python_cmd+["-m","PyInstaller"]+args,capture_output=True,text=True,timeout=900)
        except subprocess.TimeoutExpired as exc:raise RuntimeError("PyInstaller tardó más de 15 minutos; exportación cancelada.") from exc
        if result.returncode!=0:raise RuntimeError("PyInstaller falló:\\n"+(result.stderr or result.stdout)[-6000:])
        artifact=output/(name+".exe" if target=="windows" else name)
        if not artifact.exists() or artifact.stat().st_size<100000:raise RuntimeError("PyInstaller terminó pero el ejecutable no apareció o parece incompleto.")
        if progress:progress("Compilación finalizada.")
        return artifact
    finally:shutil.rmtree(stage,ignore_errors=True)
