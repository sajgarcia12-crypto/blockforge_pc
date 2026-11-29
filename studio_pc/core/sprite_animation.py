"""Utilidades del formato interno de sprites y animaciones."""
import json
class AnimacionSprite:
 def __init__(self,nombre="Animacion",fps=8,fotogramas=None):
  self.nombre=nombre;self.fps=max(1,int(fps));self.fotogramas=fotogramas or []
 def duplicar(self,indice):
  self.fotogramas.append(json.loads(json.dumps(self.fotogramas[indice])))
 def serializar(self):return {"nombre":self.nombre,"fps":self.fps,"fotogramas":self.fotogramas}
