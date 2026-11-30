"""Build and launch a tiny exported game as a CI smoke test."""
import platform,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from studio_pc.core.game_exporter import build_game
def main():
 target=platform.system().lower()
 if target not in ("windows","linux"):raise SystemExit("Unsupported runner.")
 with tempfile.TemporaryDirectory(prefix="bf-export-smoke-") as tmp:
  root=Path(tmp)/"project";root.mkdir()
  snap={"nombre":"SmokeGame","scenes":[{"name":"Inicio","background_color":"#101820","camera":{"follow":True,"world_height":600,"world_width":1200},"objects":[{"name":"Jugador","x":100,"y":100,"size":[32,32],"color":"#f0c040","is_player":True,"physics":True},{"name":"Plataforma","x":0,"y":500,"size":[1200,32],"color":"#60a060","physics":False,"collisions":True}]}],"scripts":{"Principal":""},"controls":{"left":["a","left"],"right":["d","right"],"jump":["space","w","up"]}}
  print(f"Starting exporter smoke build on {target}; Python={sys.executable}",flush=True)
  try:
   import PyInstaller
   print(f"PyInstaller module: {PyInstaller.__file__}",flush=True)
  except Exception as exc:
   print(f"PyInstaller import failed: {exc!r}",flush=True)
   raise
  artifact=build_game(root,snap,Path(tmp)/"dist",target,progress=lambda msg:print(msg,flush=True))
  if not artifact.is_file() or artifact.stat().st_size<100000:raise RuntimeError(f"Exported binary invalid: {artifact}")
  print(f"Artifact built: {artifact} ({artifact.stat().st_size} bytes)")
  try:
   proc=subprocess.run([str(artifact)],timeout=4,check=False,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
  except subprocess.TimeoutExpired:
   print("Launch smoke test passed: game remained running for 4 seconds.")
   return
  if proc.returncode!=0:
   raise RuntimeError(f"Game startup exited {proc.returncode}. stdout={proc.stdout[-1000:]} stderr={proc.stderr[-1000:]}")
  print("Game exited cleanly during launch smoke test.")
if __name__=="__main__":main()
