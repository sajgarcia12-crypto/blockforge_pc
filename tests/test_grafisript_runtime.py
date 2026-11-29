import unittest
from studio_pc.core.grafisript_runtime import Runtime, GrafisriptError
class RuntimeTests(unittest.TestCase):
 def test_variables_math(self):
  self.assertEqual(Runtime().run('Crear variable Vida = 10\nSumar 5 a Vida\nMostrar Vida'),'15')
 def test_if_else(self):
  code='Crear variable X = 2\nSi X > 1 entonces\n Mostrar "bien"\nSi_no\n Mostrar "mal"\nFin_si'
  self.assertEqual(Runtime().run(code),'bien')
 def test_repeat_nested(self):
  code='Repetir 2 veces\n Si 1 < 2 entonces\n  Mostrar "ok"\n Fin_si\nFin_repetir'
  self.assertEqual(Runtime().run(code),'ok\nok')
 def test_interpolation(self):
  self.assertEqual(Runtime().run('Crear variable Puntos = 12\nMostrar "Puntos: {Puntos}"'),'Puntos: 12')
 def test_constant_immutable(self):
  with self.assertRaises(GrafisriptError):Runtime().run('Crear constante Maximo = 3\nCambiar Maximo = 4')
 def test_typed_declarations(self):
  self.assertEqual(Runtime().run('Crear numero Edad = 10\nCrear texto Nombre = "Ana"\nMostrar Nombre'),'Ana')
  with self.assertRaises(GrafisriptError):Runtime().run('Crear numero Edad = "diez"')
 def test_function_return(self):
  code='Funcion Doble(n)\n Retornar n * 2\nFin_funcion\nCrear variable Resultado = Doble(5)\nMostrar Resultado'
  self.assertEqual(Runtime().run(code),'10')
 def test_input_provider(self):
  rt=Runtime(input_provider=lambda p:"Santiago")
  self.assertEqual(rt.run('Preguntar "Nombre?" y guardar en Nombre\nMostrar Nombre'),'Santiago')
 def test_2d_object_movement_sprite_scene(self):
  code='Crear jugador Heroe\nMover Heroe a 12, 34\nCambiar sprite de Heroe a "hero.png"\nMostrar posición de Heroe\nCambiar escena a "Nivel2"'
  rt=Runtime();self.assertEqual(rt.run(code),'Heroe: (12, 34)');self.assertEqual(rt.objects["Heroe"]["sprite"],"hero.png");self.assertEqual(rt.scene,"Nivel2")
 def test_unknown_command(self):
  with self.assertRaises(GrafisriptError):Runtime().run('OrdenInventada')
if __name__=='__main__':unittest.main()
