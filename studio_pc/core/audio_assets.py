"""Validación y reproducción multiplataforma de audio para BlockForge Studio."""
import shutil, subprocess, sys
from pathlib import Path
FORMATOS={".wav",".mp3",".ogg",".flac"}
def validar_audio(path): return Path(str(path)).suffix.lower() in FORMATOS
class AudioPlayer:
    def __init__(self): self.process=None; self._winsound=None
    def stop(self):
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:self.process.wait(timeout=1)
            except subprocess.TimeoutExpired:self.process.kill()
        self.process=None
        if self._winsound:
            try:self._winsound.PlaySound(None,self._winsound.SND_PURGE)
            except RuntimeError:pass
    def play(self,path,volume=1.0,loop=False):
        path=str(Path(path).expanduser())
        if not validar_audio(path) or not Path(path).is_file():raise ValueError("El archivo no existe o su formato no es compatible.")
        self.stop();volume=max(0.0,min(1.0,float(volume)))
        if volume<=0:return False
        if sys.platform=="win32" and Path(path).suffix.lower()==".wav":
            import winsound
            self._winsound=winsound;flags=winsound.SND_FILENAME|winsound.SND_ASYNC
            if loop:flags|=winsound.SND_LOOP
            winsound.PlaySound(path,flags);return True
        if sys.platform=="darwin" and shutil.which("afplay"):command=["afplay","-v",str(volume),path]
        elif shutil.which("ffplay"):
            command=["ffplay","-nodisp","-autoexit","-loglevel","error","-volume",str(round(volume*100)),path]
            if loop:command[1:1]=["-loop","0"]
        elif Path(path).suffix.lower()==".wav" and shutil.which("paplay"):command=["paplay",path]
        elif Path(path).suffix.lower()==".wav" and shutil.which("aplay"):command=["aplay","-q",path]
        else:raise RuntimeError("No se encontró reproductor compatible. Instala FFmpeg (ffplay) o usa WAV en Windows.")
        self.process=subprocess.Popen(command,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);return True
