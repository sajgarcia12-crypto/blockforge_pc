#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <vector>
namespace blockforge::dosd {
struct Vector2 { double x=0,y=0; };
struct Color { std::uint8_t r=80,g=160,b=240,a=255; };
struct Objeto {
 std::string nombre,sprite;Vector2 posicion{},tamano{32,32},velocidad{},aceleracion{};Color color{};
 std::vector<std::string> grupos;
 double friccion=0,velocidad_control=250,fuerza_salto=420;bool fisica=false,solido=true,visible=true,suelo=false;
};
struct Colision{std::string a,b;};
class Mundo {
public:
 std::string nombre="Escena";Vector2 camara{};double gravedad=980.0,escala=1.0,camara_suavidad=8.0;
 std::vector<Objeto>objetos;std::vector<Colision>colisiones;
 Objeto&crear(const std::string&n){if(n.empty())throw std::runtime_error("Nombre de objeto vacío");if(buscar(n))throw std::runtime_error("Ya existe el objeto: "+n);objetos.emplace_back();objetos.back().nombre=n;return objetos.back();}
 Objeto*buscar(const std::string&n){auto i=std::find_if(objetos.begin(),objetos.end(),[&](const Objeto&o){return o.nombre==n;});return i==objetos.end()?nullptr:&*i;}
 const Objeto*buscar(const std::string&n)const{auto i=std::find_if(objetos.begin(),objetos.end(),[&](const Objeto&o){return o.nombre==n;});return i==objetos.end()?nullptr:&*i;}
 void posicion(const std::string&n,double x,double y){if(!std::isfinite(x)||!std::isfinite(y))throw std::runtime_error("Posición debe ser finita");exigir(n).posicion={x,y};}
 void tamano(const std::string&n,double w,double h){if(!std::isfinite(w)||!std::isfinite(h)||w<=0||h<=0||w>8192||h>8192)throw std::runtime_error("Tamaño 2D fuera de rango");exigir(n).tamano={w,h};}
 void velocidad(const std::string&n,double x,double y){if(!std::isfinite(x)||!std::isfinite(y))throw std::runtime_error("Velocidad debe ser finita");exigir(n).velocidad={x,y};}
 void mover_horizontal(const std::string&n,int direccion){if(direccion<-1||direccion>1)throw std::runtime_error("Dirección horizontal fuera de rango");auto&o=exigir(n);o.velocidad.x=direccion*o.velocidad_control;}
 void saltar(const std::string&n,double fuerza=-1){auto&o=exigir(n);if(!o.suelo)return;double impulso=fuerza<0?o.fuerza_salto:fuerza;if(!std::isfinite(impulso)||impulso<=0||impulso>5000)throw std::runtime_error("Fuerza de salto fuera de rango");o.velocidad.y=-impulso;o.suelo=false;}
 void aceleracion(const std::string&n,double x,double y){if(!std::isfinite(x)||!std::isfinite(y))throw std::runtime_error("Aceleración debe ser finita");exigir(n).aceleracion={x,y};}
 void friccion(const std::string&n,double f){if(!std::isfinite(f)||f<0||f>10000)throw std::runtime_error("Fricción fuera de rango");exigir(n).friccion=f;}
 void color(const std::string&n,Color c){exigir(n).color=c;}
 void sprite(const std::string&n,const std::string&r){exigir(n).sprite=r;}
 void activar_fisica(const std::string&n,bool v=true){exigir(n).fisica=v;}
 void activar_solido(const std::string&n,bool v=true){exigir(n).solido=v;}
 void visible(const std::string&n,bool v){exigir(n).visible=v;}
 void agregar_grupo(const std::string&n,const std::string&grupo){if(grupo.empty())throw std::runtime_error("Nombre de grupo vacío");auto&o=exigir(n);if(std::find(o.grupos.begin(),o.grupos.end(),grupo)==o.grupos.end())o.grupos.push_back(grupo);}
 void quitar_grupo(const std::string&n,const std::string&grupo){auto&o=exigir(n);auto i=std::find(o.grupos.begin(),o.grupos.end(),grupo);if(i!=o.grupos.end())o.grupos.erase(i);}
 bool pertenece_grupo(const std::string&n,const std::string&grupo)const{auto*o=buscar(n);if(!o)throw std::runtime_error("Objeto no definido: "+n);return std::find(o->grupos.begin(),o->grupos.end(),grupo)!=o->grupos.end();}
 std::vector<std::string> objetos_en_grupo(const std::string&grupo)const{std::vector<std::string>r;for(const auto&o:objetos)if(std::find(o.grupos.begin(),o.grupos.end(),grupo)!=o.grupos.end())r.push_back(o.nombre);return r;}
 void seguir(const std::string&n){if(!buscar(n))throw std::runtime_error("No existe el objeto de cámara: "+n);objetivoCamara=n;}
 const std::string&objetivo_camara()const{return objetivoCamara;}
 bool colisionan(const Objeto&a,const Objeto&b)const{return a.visible&&b.visible&&a.posicion.x<b.posicion.x+b.tamano.x&&a.posicion.x+a.tamano.x>b.posicion.x&&a.posicion.y<b.posicion.y+b.tamano.y&&a.posicion.y+a.tamano.y>b.posicion.y;}
 std::vector<Colision>detectar_colisiones()const{std::vector<Colision>r;for(size_t i=0;i<objetos.size();++i)for(size_t j=i+1;j<objetos.size();++j)if(objetos[i].solido&&objetos[j].solido&&colisionan(objetos[i],objetos[j]))r.push_back({objetos[i].nombre,objetos[j].nombre});return r;}
 void paso(double dt){if(!std::isfinite(dt))throw std::runtime_error("Delta física no finito");dt=std::clamp(dt,0.0,0.05);if(dt==0)return;
  for(auto&o:objetos){o.suelo=false;if(!o.visible||!o.fisica)continue;
   const double oldX=o.posicion.x,oldY=o.posicion.y;
   o.velocidad.x+=o.aceleracion.x*dt;o.velocidad.y+=(o.aceleracion.y+gravedad)*dt;
   if(o.friccion>0){const double drop=o.friccion*dt;o.velocidad.x=std::abs(o.velocidad.x)<=drop?0:o.velocidad.x-std::copysign(drop,o.velocidad.x);}
   o.posicion.x+=o.velocidad.x*dt;
   for(const auto&p:objetos){if(&o==&p||!p.visible||!p.solido||!o.solido)continue;bool overlapY=o.posicion.y<p.posicion.y+p.tamano.y&&o.posicion.y+o.tamano.y>p.posicion.y;if(!overlapY)continue;
    if(o.velocidad.x>0&&oldX+o.tamano.x<=p.posicion.x&&o.posicion.x+o.tamano.x>p.posicion.x){o.posicion.x=p.posicion.x-o.tamano.x;o.velocidad.x=0;}
    else if(o.velocidad.x<0&&oldX>=p.posicion.x+p.tamano.x&&o.posicion.x<p.posicion.x+p.tamano.x){o.posicion.x=p.posicion.x+p.tamano.x;o.velocidad.x=0;}}
   o.posicion.y+=o.velocidad.y*dt;
   for(const auto&p:objetos){if(&o==&p||!p.visible||!p.solido||!o.solido)continue;bool overlapX=o.posicion.x<p.posicion.x+p.tamano.x&&o.posicion.x+o.tamano.x>p.posicion.x;if(!overlapX)continue;
    if(o.velocidad.y>0&&oldY+o.tamano.y<=p.posicion.y&&o.posicion.y+o.tamano.y>=p.posicion.y){o.posicion.y=p.posicion.y-o.tamano.y;o.velocidad.y=0;o.suelo=true;}
    else if(o.velocidad.y<0&&oldY>=p.posicion.y+p.tamano.y&&o.posicion.y<=p.posicion.y+p.tamano.y){o.posicion.y=p.posicion.y+p.tamano.y;o.velocidad.y=0;}}
  }
  if(!objetivoCamara.empty())if(auto*p=buscar(objetivoCamara)){Vector2 target{p->posicion.x+p->tamano.x/2,p->posicion.y+p->tamano.y/2};double blend=std::clamp(camara_suavidad*dt,0.0,1.0);camara.x+=(target.x-camara.x)*blend;camara.y+=(target.y-camara.y)*blend;}
 }
private:std::string objetivoCamara;Objeto&exigir(const std::string&n){auto*p=buscar(n);if(!p)throw std::runtime_error("Objeto no definido: "+n);return*p;}
};
}