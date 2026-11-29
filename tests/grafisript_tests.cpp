#include "../src/core/grafisript.hpp"
#include <cassert>
#include <vector>
int main(){
 using namespace blockforge::grafisript;
 std::vector<std::string> out;
 Runtime vm("test-project",[&](const std::string&s){out.push_back(s);});
 vm.ejecutar(R"(
Crear variable Vida = 10
Sumar 5 a Vida
Poner_texto: ("Vida: {Vida}")
Crear lista Inventario = ["Llave", "Mapa"]
Añadir "Poción" a Inventario
Quitar "Mapa" de Inventario
Mostrar "OK"
)");
 assert(out.size()==2&&out[0]=="Vida: 15"&&out[1]=="OK");
 assert(std::get<double>(vm.variables().at("Vida"))==15);
 assert(std::get<Lista>(vm.variables().at("Inventario")).size()==2);
 bool bad=false;try{vm.ejecutar("Sumar 1 a NoExiste");}catch(const Error&e){bad=e.linea==1;}assert(bad);
 Runtime juego("test-project");
 juego.ejecutar(R"(
Crear escena "Prueba 2D"
Crear objeto Jugador
Crear objeto Suelo
Posicion Jugador = 10, 10
Tamaño Jugador = 20, 20
Color Jugador = #33AAFF
Fisica Jugador = Verdadero
Posicion Suelo = 0, 25
Tamaño Suelo = 200, 20
Solido Suelo = Verdadero
Gravedad = 0
Camara seguir Jugador
)");
 const auto&m=juego.mundo_2d();
 assert(m.nombre=="Prueba 2D");
 assert(m.objetos.size()==2);
 assert(m.buscar("Jugador")!=nullptr&&m.buscar("Jugador")->fisica);
 assert(m.buscar("Jugador")->color.r==0x33&&m.buscar("Jugador")->color.g==0xAA);
 assert(m.objetivo_camara()=="Jugador");
 assert(m.detectar_colisiones().size()==1);
 blockforge::dosd::Mundo fisica;
 fisica.crear("Jugador");
 fisica.crear("Piso");
 fisica.posicion("Jugador",0,0);
 fisica.tamano("Jugador",10,10);
 fisica.activar_fisica("Jugador");
 fisica.posicion("Piso",-100,20);
 fisica.tamano("Piso",200,10);
 fisica.activar_solido("Piso");
 for(int i=0;i<60;++i)fisica.paso(1.0/60.0);
 assert(fisica.buscar("Jugador")->posicion.y==10);
 assert(fisica.buscar("Jugador")->velocidad.y==0);\n assert(fisica.buscar("Jugador")->suelo);\n blockforge::dosd::Mundo mejoras;\n mejoras.crear("Actor");mejoras.activar_fisica("Actor");mejoras.aceleracion("Actor",100,0);mejoras.friccion("Actor",10);\n mejoras.paso(0.05);\n assert(mejoras.buscar("Actor")->posicion.x>0);\n mejoras.visible("Actor",false);assert(!mejoras.buscar("Actor")->visible);\n Runtime conectado("test-project");\n conectado.ejecutar(R"(\nCrear objeto Actor\nFisica Actor = Verdadero\nAceleracion Actor = 100, 0\nFriccion Actor = 5\nActualizar fisica = 0.05\nVisible Actor = Falso\n)");\n assert(conectado.mundo_2d().buscar("Actor")->posicion.x>0);\n assert(!conectado.mundo_2d().buscar("Actor")->visible);
 Runtime controles("test-project");
 controles.ejecutar(R"(
Crear objeto Jugador
Crear objeto Piso
Posicion Jugador = 0, 0
Tamaño Jugador = 10, 10
Posicion Piso = -100, 20
Tamaño Piso = 200, 10
Gravedad = 100
Fisica Jugador = Verdadero
Actualizar fisica = 0.5
)");
 const auto*pj=controles.mundo_2d().buscar("Jugador");
 assert(pj->suelo);
 controles.ejecutar("Mover Jugador = Derecha\\nSaltar Jugador");
 pj=controles.mundo_2d().buscar("Jugador");
 assert(pj->suelo==false);
 assert(pj->velocidad.x==250);
 assert(pj->velocidad.y<0);
}
