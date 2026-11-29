import unittest
from studio_pc.core.grafisript_runtime import Runtime, GrafisriptError
class RuntimeTests(unittest.TestCase):
 def test_variables_and_arithmetic(self):
  self.assertEqual(Runtime().run('Crear variable Vida = 10\nSumar 5 a Vida\nMostrar Vida'), '15')
 def test_if_else(self):
  code='Crear variable X = 2\nSi X > 1 entonces\n Mostrar "bien"\nSi_no\n Mostrar "mal"\nFin_si'
  self.assertEqual(Runtime().run(code),'bien')
 def test_repeat(self):
  self.assertEqual(Runtime().run('Repetir 3 veces\n Mostrar "a"\nFin_repetir'),'a\na\na')
 def test_nested(self):
  code='Crear variable X = 1\nRepetir 2 veces\n Si X > 0 entonces\n  Mostrar "ok"\n Fin_si\nFin_repetir'
  self.assertEqual(Runtime().run(code),'ok\nok')
 def test_text_interpolation(self):
  code='Crear variable Puntos = 12\nMostrar "Puntos: {Puntos}"'
  self.assertEqual(Runtime().run(code),'Puntos: 12')
 def test_unknown_command(self):
  with self.assertRaises(GrafisriptError):Runtime().run('OrdenInventada')
if __name__=='__main__':unittest.main()
