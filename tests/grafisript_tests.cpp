#include "../src/core/grafisript.hpp"
#include <cassert>
#include <vector>
#include <limits>

int main() {
    using namespace blockforge::grafisript;

    std::vector<std::string> output;
    Runtime vm("test-project", [&](const std::string& value) { output.push_back(value); });
    vm.ejecutar(R"(
Crear variable Vida = 10
Sumar 5 a Vida
Poner_texto: ("Vida: {Vida}")
Crear lista Inventario = ["Llave", "Mapa"]
Añadir "Poción" a Inventario
Quitar "Mapa" de Inventario
Mostrar "OK"
)");
    assert(output.size() == 2);
    assert(output[0] == "Vida: 15");
    assert(output[1] == "OK");
    assert(std::get<double>(vm.variables().at("Vida")) == 15);
    assert(std::get<Lista>(vm.variables().at("Inventario")).size() == 2);

    std::vector<std::string> salida_grupos;
    Runtime grupos("test-project", [&](const std::string& value) { salida_grupos.push_back(value); });
    grupos.ejecutar(R"(
Crear objeto Jugador
Crear objeto Guardia
Añadir Jugador al grupo "Personajes"
Añadir Guardia al grupo "Personajes"
Añadir Jugador al grupo "Personajes"
Mostrar grupo "Personajes"
Quitar Guardia del grupo "Personajes"
Mostrar grupo "Personajes"
)");
    assert(salida_grupos.size() == 2);
    assert(salida_grupos[0] == "Jugador, Guardia");
    assert(salida_grupos[1] == "Jugador");
    assert(grupos.mundo_2d().pertenece_grupo("Jugador", "Personajes"));
    assert(!grupos.mundo_2d().pertenece_grupo("Guardia", "Personajes"));
    assert(grupos.mundo_2d().objetos_en_grupo("Personajes").size() == 1);

    bool bad = false;
    try {
        vm.ejecutar("Sumar 1 a NoExiste");
    } catch (const Error& error) {
        bad = error.linea == 1;
    }
    assert(bad);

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
    const auto& mundo = juego.mundo_2d();
    assert(mundo.nombre == "Prueba 2D");
    assert(mundo.objetos.size() == 2);
    assert(mundo.buscar("Jugador") != nullptr);
    assert(mundo.buscar("Jugador")->fisica);
    assert(mundo.buscar("Jugador")->color.r == 0x33);
    assert(mundo.buscar("Jugador")->color.g == 0xAA);
    assert(mundo.objetivo_camara() == "Jugador");
    assert(mundo.detectar_colisiones().size() == 1);

    blockforge::dosd::Mundo fisica;
    fisica.crear("Jugador");
    fisica.crear("Piso");
    fisica.posicion("Jugador", 0, 0);
    fisica.tamano("Jugador", 10, 10);
    fisica.activar_fisica("Jugador");
    fisica.posicion("Piso", -100, 20);
    fisica.tamano("Piso", 200, 10);
    fisica.activar_solido("Piso");
    for (int i = 0; i < 60; ++i) fisica.paso(1.0 / 60.0);
    assert(fisica.buscar("Jugador")->posicion.y == 10);
    assert(fisica.buscar("Jugador")->velocidad.y == 0);
    assert(fisica.buscar("Jugador")->suelo);

    blockforge::dosd::Mundo mejoras;
    mejoras.crear("Actor");
    mejoras.activar_fisica("Actor");
    mejoras.aceleracion("Actor", 100, 0);
    mejoras.friccion("Actor", 10);
    mejoras.paso(0.05);
    assert(mejoras.buscar("Actor")->posicion.x > 0);
    mejoras.visible("Actor", false);
    assert(!mejoras.buscar("Actor")->visible);

    Runtime conectado("test-project");
    conectado.ejecutar(R"(
Crear objeto Actor
Fisica Actor = Verdadero
Aceleracion Actor = 100, 0
Friccion Actor = 5
Actualizar fisica = 0.05
Visible Actor = Falso
)");
    assert(conectado.mundo_2d().buscar("Actor")->posicion.x > 0);
    assert(!conectado.mundo_2d().buscar("Actor")->visible);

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
    const auto* jugador = controles.mundo_2d().buscar("Jugador");
    assert(jugador != nullptr && jugador->suelo);
    controles.ejecutar("Mover Jugador = Derecha\nSaltar Jugador");
    jugador = controles.mundo_2d().buscar("Jugador");
    assert(jugador != nullptr);
    assert(!jugador->suelo);
    assert(jugador->velocidad.x == 250);
    assert(jugador->velocidad.y < 0);
    const double velocidad_salto = jugador->velocidad.y;
    controles.ejecutar("Saltar Jugador");
    jugador = controles.mundo_2d().buscar("Jugador");
    assert(jugador->velocidad.y == velocidad_salto);

    Runtime comentarios("test-project", [&](const std::string& value) { output.push_back(value); });
    comentarios.ejecutar("// comentario Grafisript normal\nMostrar \"comentario aceptado\"");
    assert(output.back() == "comentario aceptado");

    bool repeticion_decimal_rechazada = false;
    try {
        Runtime repeticiones("test-project");
        repeticiones.ejecutar("Repetir 2.5 veces\nMostrar 1\nFin_repetir");
    } catch (const std::exception&) {
        repeticion_decimal_rechazada = true;
    }
    assert(repeticion_decimal_rechazada);

    bool repeticion_negativa_rechazada = false;
    try {
        Runtime repeticiones("test-project");
        repeticiones.ejecutar("Repetir -1 veces\nMostrar 1\nFin_repetir");
    } catch (const std::exception&) {
        repeticion_negativa_rechazada = true;
    }
    assert(repeticion_negativa_rechazada);

    Runtime tipadas("test-project");
    tipadas.ejecutar("Crear numero Edad = 12\nCambiar Edad = 13\nCrear texto Nombre = \"Ana\"\nCrear booleano Activo = Verdadero");
    assert(std::get<double>(tipadas.variables().at("Edad")) == 13);
    assert(std::get<std::string>(tipadas.variables().at("Nombre")) == "Ana");
    assert(std::get<bool>(tipadas.variables().at("Activo")));
    bool cambio_tipo_rechazado = false;
    try { tipadas.ejecutar("Cambiar Edad = \"trece\""); }
    catch (const Error&) { cambio_tipo_rechazado = true; }
    assert(cambio_tipo_rechazado);

    Runtime constantes("test-project");
    constantes.ejecutar("Crear constante Maximo = 10");
    bool constante_rechazada = false;
    try { constantes.ejecutar("Cambiar Maximo = 11"); }
    catch (const Error&) { constante_rechazada = true; }
    assert(constante_rechazada);
    constantes.ejecutar("Crear constante Items = [\"a\"]");
    bool lista_constante_rechazada = false;
    try { constantes.ejecutar("Añadir \"b\" a Items"); }
    catch (const Error&) { lista_constante_rechazada = true; }
    assert(lista_constante_rechazada);

    Runtime entradas("test-project");
    std::vector<std::string> respuestas={"27.5","si"};
    std::size_t indice=0;
    entradas.set_entrada([&](const std::string&){return respuestas.at(indice++);});
    entradas.ejecutar("Crear numero Edad = 0\nCrear booleano Activo = Falso\nPreguntar \"Edad?\" y guardar en Edad\nPreguntar \"Activo?\" y guardar en Activo");
    assert(std::get<double>(entradas.variables().at("Edad")) == 27.5);
    assert(std::get<bool>(entradas.variables().at("Activo")));

    Runtime listas("test-project");
    listas.ejecutar("Crear lista Comas = [\"uno, dos\", 3, Verdadero]");
    const auto& lista_comas=std::get<Lista>(listas.variables().at("Comas"));
    assert(lista_comas.size()==3);
    assert(lista_comas[0]=="uno, dos");
    assert(lista_comas[1]=="3");
    assert(lista_comas[2]=="Verdadero");

    Runtime lista_entrada("test-project");
    lista_entrada.set_entrada([](const std::string&){return std::string("[\"uno, dos\", 3]");});
    lista_entrada.ejecutar("Crear lista Items = []\nPreguntar \"Lista?\" y guardar en Items");
    const auto& items_entrada=std::get<Lista>(lista_entrada.variables().at("Items"));
    assert(items_entrada.size()==2);
    assert(items_entrada[0]=="uno, dos");
    assert(items_entrada[1]=="3");

    std::vector<std::string> salidas_funciones;
    Runtime funciones("test-project", [&](const std::string& value) { salidas_funciones.push_back(value); });
    funciones.ejecutar("Crear variable Global = 1\nFuncion Doble(n)\n Retornar n * 2\nFin_funcion\nFuncion Incrementar()\n Cambiar Global = Global + 1\n Retornar Global\nFin_funcion\nCrear variable Resultado = Doble(5)\nMostrar Resultado\nMostrar Incrementar()\nMostrar Global");
    assert(salidas_funciones.size()==3);
    assert(salidas_funciones[0]=="10");
    assert(salidas_funciones[1]=="2");
    assert(salidas_funciones[2]=="2");

    Runtime matematica("test-project", [&](const std::string& value) { output.push_back(value); });
    matematica.ejecutar("Mostrar 1e3 + 2\\nMostrar 2.5e-2 * 100");
    assert(output[output.size()-2] == "1002");
    assert(output.back() == "2.5");

    Runtime comparaciones("test-project");
    comparaciones.ejecutar("Crear variable Numero = 12\\nCrear variable Texto = \\"12\\"");
    bool tipos_distintos=false;
    try { comparaciones.ejecutar("Si Numero == Texto entonces\\n Mostrar \\"incorrecto\\"\\nFin_si"); }
    catch (const Error&) { tipos_distintos=true; }
    // Typed equality should evaluate false without coercing unlike types.
    assert(!tipos_distintos);

    bool parametros_duplicados=false;
    try { Runtime invalid("test-project"); invalid.ejecutar("Funcion Doble(x, x)\\n Retornar x\\nFin_funcion"); }
    catch (const Error&) { parametros_duplicados=true; }
    assert(parametros_duplicados);
    bool parametro_invalido=false;
    try { Runtime invalid("test-project"); invalid.ejecutar("Funcion Doble(2x)\\n Retornar 1\\nFin_funcion"); }
    catch (const Error&) { parametro_invalido=true; }
    assert(parametro_invalido);

    Runtime overflow("test-project");
    overflow.ejecutar("Crear variable X = 1e308");
    bool suma_overflow_rechazada=false;
    try { overflow.ejecutar("Sumar 1e308 a X"); }
    catch (const Error&) { suma_overflow_rechazada=true; }
    assert(suma_overflow_rechazada);

    blockforge::dosd::Mundo validaciones;
    validaciones.crear("Objeto");
    bool nan_posicion=false;
    try { validaciones.posicion("Objeto",std::numeric_limits<double>::quiet_NaN(),0); }
    catch (const std::runtime_error&) { nan_posicion=true; }
    assert(nan_posicion);
    bool tamano_infinito=false;
    try { validaciones.tamano("Objeto",std::numeric_limits<double>::infinity(),10); }
    catch (const std::runtime_error&) { tamano_infinito=true; }
    assert(tamano_infinito);
    bool friccion_nan=false;
    try { validaciones.friccion("Objeto",std::numeric_limits<double>::quiet_NaN()); }
    catch (const std::runtime_error&) { friccion_nan=true; }
    assert(friccion_nan);
}
