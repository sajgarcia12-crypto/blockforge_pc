"""Exportación de juegos BlockForge a ejecutables nativos (Windows/Linux)."""
from __future__ import annotations
import json, os, platform, shutil, subprocess, sys, tempfile, threading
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
    """Copy data and resources, rewrite references to portable bundle-relative paths."""
    root=Path(project_root).resolve();out=Path(output_dir).resolve();target=target or platform_target()
    if target not in ("windows","linux"):raise ValueError("Destino no compatible.")
    if not isinstance(snapshot,dict):raise ValueError("El proyecto no tiene datos válidos.")
    scenes=snapshot.get("scenes") or [{"name":"Escena 1","objects":snapshot.get("scene_objects",[])}]
    scripts=snapshot.get("scripts") or {"Principal":snapshot.get("grafisript","")}
    if not scenes:raise ValueError("El proyecto no tiene escenas.")
    for scene in scenes:
        if not isinstance(scene,dict) or not isinstance(scene.get("objects",[]),list):
            raise ValueError("Hay una escena con formato inválido.")
    from .script_scene_host import ScriptSceneHost
    script_errors=[]
    for scene in scenes:
        check_objects=[dict(o) for o in scene.get("objects",[])]
        check=ScriptSceneHost(check_objects,scripts,project_root=str(root),scene_name=scene.get("name","Principal"))
        script_errors.extend(check.start())
    if script_errors:
        raise ValueError("Errores de scripts detectados antes de exportar:\\n"+"\\n".join(script_errors))
    missing=[]
    resources=root/"Recursos"
    def copy_resources():
        if resources.exists():shutil.copytree(resources,out/"Recursos",dirs_exist_ok=True)
    if resources.exists():copy_resources()
    else:(out/"Recursos").mkdir(parents=True,exist_ok=True)
    def portable(path):
        if not path:return path
        p=Path(str(path))
        if not p.is_absolute():
            candidate=root/p
            if candidate.exists():p=candidate
        try:
            relative=p.resolve().relative_to(root)
            if (out/relative).exists():return str(relative).replace("\\","/")
        except (ValueError,OSError):pass
        if p.is_file():
            dest=out/"Recursos"/"Otros"/p.name
            dest.parent.mkdir(parents=True,exist_ok=True)
            if not dest.exists():shutil.copy2(p,dest)
            return str(dest.relative_to(out)).replace("\\","/")
        missing.append(str(path));return str(path)
    # Copy project Resources plus loose external paths and rewrite scene refs.
    for scene in scenes:
        for obj in scene.get("objects",[]):
            if obj.get("sprite"):obj["sprite"]=portable(obj["sprite"])
        for key in ("background_image",):
            if scene.get(key):scene[key]=portable(scene[key])
    # Asset manifest includes resources referenced by scripts and project metadata.
    for asset in snapshot.get("assets",[]):
        if isinstance(asset,dict) and asset.get("path"):portable(asset["path"])
    if missing:raise FileNotFoundError("Recursos ausentes: "+", ".join(dict.fromkeys(missing)))
    game={"format":"blockforge-game","version":1,"name":snapshot.get("nombre",root.name),"scenes":scenes,"scripts":scripts,"controls":snapshot.get("controls",{}),"sprite_animations":snapshot.get("sprite_animations",{}),"animation_fps":snapshot.get("animation_fps",{}),"animation_loop":snapshot.get("animation_loop",True)}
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
        if progress:progress("Preparando runtime y recursos…")
        # Use a system Python for building exported games.
        python_cmd=[sys.executable]
        if getattr(sys,"frozen",False):
            python_cmd=None
            candidates=[shutil.which("python"),shutil.which("python3")]
            if target=="windows" and shutil.which("py"):candidates.append(shutil.which("py"))
            for candidate in candidates:
                if not candidate:continue
                cmd=[candidate,"-3"] if target=="windows" and Path(candidate).name.lower()=="py.exe" else [candidate]
                probe=subprocess.run(cmd+["-c","import PyInstaller"],capture_output=True,text=True)
                if probe.returncode==0:python_cmd=cmd;break
            if python_cmd is None:
                raise RuntimeError("Exportar desde la versión empaquetada requiere Python 3 y PyInstaller instalados. Instala Python y ejecuta: python -m pip install pyinstaller")
        else:
            probe=subprocess.run(python_cmd+["-c","import PyInstaller"],capture_output=True,text=True)
            if probe.returncode!=0:raise RuntimeError("Falta PyInstaller. Instálalo con: python -m pip install pyinstaller")
        args=["--noconfirm","--clean","--onefile","--windowed","--name",name,"--collect-all","PIL","--add-data",str(stage/"game.json")+os.pathsep+"game_data",str(script),"--distpath",str(output),"--workpath",str(stage/"build"),"--specpath",str(stage)]
        if (stage/"Recursos").exists():args.extend(["--add-data",str(stage/"Recursos")+os.pathsep+"Recursos"])
        result=subprocess.run(python_cmd+["-m","PyInstaller"]+args,capture_output=True,text=True)
        if result.returncode!=0:raise RuntimeError("PyInstaller falló:\\n"+(result.stderr or result.stdout)[-6000:])
        artifact=output/(name+".exe" if target=="windows" else name)
        if not artifact.exists() or artifact.stat().st_size<100000:raise RuntimeError("PyInstaller terminó pero el ejecutable no apareció o parece incompleto.")
        if progress:progress("Compilación finalizada.")
        return artifact
    finally:shutil.rmtree(stage,ignore_errors=True)
