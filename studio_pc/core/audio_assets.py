"""Registro de audio del proyecto. Reproducción se conecta a un backend en fase posterior."""
import os
FORMATOS={".wav",".mp3",".ogg",".flac"}
def validar_audio(path):
 return os.path.splitext(path)[1].lower() in FORMATOS
