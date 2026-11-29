"""Modelos serializables para escenas 2D, objetos y recursos."""
from dataclasses import dataclass,asdict,field
@dataclass
class Objeto2D:
    nombre:str="Objeto"
    x:float=0
    y:float=0
    escala_x:float=1
    escala_y:float=1
    rotacion:float=0
    sprite:str=""
    colision:str="Ninguna"
    gravedad:bool=False
    masa:float=1
    visible:bool=True
@dataclass
class Escena:
    nombre:str="Escena"
    objetos:list=field(default_factory=list)
    recursos:list=field(default_factory=list)
    def serializar(self):return asdict(self)
