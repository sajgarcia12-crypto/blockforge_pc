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
 def test_input_coerces_typed_number_and_boolean(self):
  answers=iter(["42.5","si"])
  rt=Runtime(input_provider=lambda prompt:next(answers))
  rt.run('Crear numero Edad = 1\nCrear booleano Activo = Falso\nPreguntar "Edad?" y guardar en Edad\nPreguntar "Activo?" y guardar en Activo')
  self.assertEqual(rt.variables["Edad"],42.5)
  self.assertIs(rt.variables["Activo"],True)

 def test_input_rejects_invalid_typed_number(self):
  rt=Runtime(input_provider=lambda prompt:"muchos")
  with self.assertRaisesRegex(GrafisriptError,"debe ser numérica"):
   rt.run('Crear numero Edad = 1\nPreguntar "Edad?" y guardar en Edad')

 def test_input_cannot_modify_constant(self):
  rt=Runtime(input_provider=lambda prompt:"2")
  with self.assertRaisesRegex(GrafisriptError,"constante"):
   rt.run('Crear constante Maximo = 1\nPreguntar "Valor" y guardar en Maximo')

 def test_2d_object_movement_sprite_scene(self):
  code='Crear jugador Heroe\nMover Heroe a 12, 34\nCambiar sprite de Heroe a "hero.png"\nMostrar posición de Heroe\nCambiar escena a "Nivel2"'
  rt=Runtime();self.assertEqual(rt.run(code),'Heroe: (12, 34)');self.assertEqual(rt.objects["Heroe"]["sprite"],"hero.png");self.assertEqual(rt.scene,"Nivel2")
 def test_scene_objects_are_available_to_script(self):
  scene=[{"name":"Heroe","x":4,"y":8,"size":32,"color":"#ff0000"}]
  rt=Runtime(scene_objects=scene)
  rt.run('Mover Heroe a 20, 30')
  self.assertEqual(rt.objects["Heroe"]["x"],20)
  self.assertEqual(rt.objects["Heroe"]["y"],30)
  self.assertEqual(rt.objects["Heroe"]["size"],32)
 def test_velocity_command_sets_object_velocity(self):
  rt=Runtime(scene_objects=[{"name":"Heroe","x":0,"y":0}])
  rt.run("Velocidad de Heroe = 120, -30")
  self.assertEqual(rt.objects["Heroe"]["vx"],120)
  self.assertEqual(rt.objects["Heroe"]["vy"],-30)
 def test_velocity_rejects_nonfinite(self):
  with self.assertRaises(GrafisriptError):Runtime(scene_objects=[{"name":"Heroe"}]).run("Velocidad de Heroe = 1e309, 0")
 def test_created_objects_are_exposed(self):
  rt=Runtime()
  rt.run('Crear jugador Heroe\nMover Heroe a 12, 34')
  self.assertEqual(rt.objects["Heroe"]["x"],12)
  self.assertEqual(rt.objects["Heroe"]["y"],34)
 def test_groups_add_remove_and_show_members_in_pc_runtime(self):
  rt=Runtime()
  output=rt.run('Crear objeto Jugador\nCrear objeto Guardia\nAñadir Jugador al grupo "Personajes"\nAñadir Guardia al grupo "Personajes"\nAñadir Jugador al grupo "Personajes"\nMostrar grupo "Personajes"\nQuitar Guardia del grupo "Personajes"\nMostrar grupo "Personajes"')
  self.assertEqual(output,"Jugador, Guardia\nJugador")
  self.assertEqual(rt.objects["Jugador"]["groups"],["Personajes"])
  self.assertEqual(rt.objects["Guardia"]["groups"],[])
 def test_scene_object_groups_are_preserved_and_removable(self):
  rt=Runtime(scene_objects=[{"name":"Heroe","groups":["Jugadores"]}])
  self.assertEqual(rt.run('Mostrar grupo "Jugadores"\nQuitar Heroe del grupo "Jugadores"\nMostrar grupo "Jugadores"'),"Heroe\n")
 def test_scene_initial_numeric_properties_must_be_finite(self):
  scene=[{"name":"Bad","x":float("nan")}]
  with self.assertRaisesRegex(GrafisriptError,"número finito"):
   Runtime(scene_objects=scene).run("")

 def test_scene_initial_size_is_validated(self):
  scene=[{"name":"Bad","size":[float("inf"),32]}]
  with self.assertRaisesRegex(GrafisriptError,"fuera de rango"):
   Runtime(scene_objects=scene).run("")

 def test_gravity_rejects_infinity(self):
  with self.assertRaisesRegex(GrafisriptError,"Número no finito"):
   Runtime().run("Gravedad = 1e309")

 def test_size_rejects_infinity(self):
  with self.assertRaisesRegex(GrafisriptError,"Número no finito"):
   Runtime(scene_objects=[{"name":"Heroe"}]).run("Tamaño Heroe = 1e309, 20")

 def test_grafisript_lists_normalize_values_to_text(self):
  rt=Runtime()
  rt.run('Crear lista Datos = [1, 2.5, Verdadero, "texto"]\nAñadir 7 a Datos')
  self.assertEqual(rt.variables["Datos"],["1","2.5","Verdadero","texto","7"])
  self.assertEqual(rt.variables["Datos"][-1],"7")
 def test_constant_list_cannot_be_mutated(self):
  with self.assertRaisesRegex(GrafisriptError,"constante inmutable"):
   Runtime().run('Crear constante Items = ["a"]\nAñadir "b" a Items')

 def test_scene_duplicate_names_are_rejected(self):
  scene=[{"name":"Heroe","x":0,"y":0},{"name":"Heroe","x":10,"y":10}]
  with self.assertRaises(GrafisriptError):Runtime(scene_objects=scene).run("")
 def test_move_rejects_non_numeric_coordinates(self):
  rt=Runtime()
  with self.assertRaises(GrafisriptError):rt.run('Crear jugador Heroe\nMover Heroe a "izquierda", 20')
 def test_move_rejects_infinite_coordinates(self):
  rt=Runtime()
  with self.assertRaises(GrafisriptError):rt.run('Crear jugador Heroe\nMover Heroe a 1e309, 20')
 def test_function_local_constants_do_not_leak(self):
  rt=Runtime()
  rt.run("""
Funcion Local()
 Crear constante Temporal = 8
 Retornar Temporal
Fin_funcion
Mostrar Local()
""")
  self.assertNotIn("Temporal",rt.variables)
  self.assertNotIn("Temporal",rt.constants)
 def test_failed_function_rolls_back_mutable_global_values(self):
  rt=Runtime()
  code="""
Crear variable Lista = [1, 2]
Funcion Fallar()
 Añadir 3 a Lista
 OrdenIncorrecta
Fin_funcion
Fallar()
"""
  with self.assertRaises(GrafisriptError):rt.run(code)
  self.assertEqual(rt.variables["Lista"],["1","2"])
 def test_function_scope_is_restored_after_runtime_error(self):
  rt=Runtime()
  code='Crear variable Global = 1\nFuncion Fallar()\n Cambiar Global = 2\n OrdenIncorrecta\nFin_funcion\nFallar()'
  with self.assertRaises(GrafisriptError):rt.run(code)
  self.assertEqual(rt.variables["Global"],1)
 def test_update_callback_preserves_global_state_between_frames(self):
  rt=Runtime()
  rt.run('Crear variable Contador = 0\nFuncion Actualizar(delta)\n Cambiar Contador = Contador + 1\nFin_funcion')
  self.assertTrue(rt.has_function("Actualizar"))
  rt.call_function("Actualizar",1/60)
  rt.call_function("Actualizar",1/60)
  self.assertEqual(rt.variables["Contador"],2)

 def test_update_callback_does_not_leak_local_variables(self):
  rt=Runtime()
  rt.run('Crear variable Contador = 0\nFuncion Actualizar(delta)\n Crear variable Temporal = 99\n Cambiar Contador = Contador + 1\nFin_funcion')
  rt.call_function("Actualizar",1/60)
  self.assertNotIn("Temporal",rt.variables)
  self.assertEqual(rt.variables["Contador"],1)

 def test_invalid_expression_is_not_silently_treated_as_text(self):
  with self.assertRaises(GrafisriptError):
   Runtime().run("Crear variable Resultado = 1 +")

 def test_global_instruction_budget_stops_unbounded_loop(self):
  rt=Runtime(instruction_budget=100)
  with self.assertRaises(GrafisriptError):
   rt.run("Crear variable Cuenta = 1\nMientras Cuenta > 0\n Mostrar Cuenta\nFin_mientras")

 def test_update_callback_has_fresh_instruction_budget_each_frame(self):
  rt=Runtime(instruction_budget=100)
  rt.run("Crear variable Cuenta = 0\nFuncion Actualizar(delta)\n Cambiar Cuenta = Cuenta + 1\nFin_funcion")
  for _ in range(150):
   rt.call_function("Actualizar",1/60)
  self.assertEqual(rt.variables["Cuenta"],150)

 def test_unknown_command(self):
  with self.assertRaises(GrafisriptError):Runtime().run('OrdenInventada')

 def test_cpp_spanish_2d_commands_are_available_in_pc_runtime(self):
  rt=Runtime()
  code='Crear escena "Nivel 1"\nCrear objeto Jugador\nPosicion Jugador = 10, 10\nTamaño Jugador = 20, 20\nColor Jugador = #33AAFF\nVisible Jugador = Verdadero\nFisica Jugador = Verdadero\nSolido Jugador = Verdadero\nAceleracion Jugador = 0, 0\nFriccion Jugador = 0\nVelocidad Jugador = 120, 0\nGravedad = 0\nActualizar fisica = 0.05\nMover Jugador = Quieto'
  rt.run(code)
  obj=rt.objects["Jugador"]
  self.assertEqual(rt.scene,"Nivel 1")
  self.assertEqual(obj["size"],[20.0,20.0])
  self.assertEqual(obj["color"],"#33AAFF")
  self.assertTrue(obj["visible"]);self.assertTrue(obj["physics"]);self.assertTrue(obj["collisions"])
 def test_cpp_spanish_assignment_updates_existing_variable(self):
  rt=Runtime()
  self.assertEqual(rt.run("Crear variable Vida = 100\nCambiar Vida = 80\nMostrar Vida"),"80")
 def test_spanish_while_without_hacer_is_supported(self):
  self.assertEqual(Runtime().run("Crear variable Cuenta = 3\nMientras Cuenta > 0\n Restar 1 a Cuenta\nFin_mientras\nMostrar Cuenta"),"0")
 def test_play_sound_calls_audio_backend(self):
  played=[]
  rt=Runtime(audio_player=lambda path:played.append(path))
  rt.run('Reproducir sonido "coin.wav"')
  self.assertEqual(played,["coin.wav"])
 def test_stop_sound_calls_audio_backend_with_none(self):
  played=[]
  rt=Runtime(audio_player=lambda path:played.append(path))
  rt.run('Detener sonido')
  self.assertEqual(played,[None])
 def test_audio_command_without_backend_reports_error(self):
  with self.assertRaises(GrafisriptError):Runtime().run('Reproducir sonido "coin.wav"')


 def test_nested_while_without_hacer_inside_if_else(self):
  code='Crear variable Cuenta = 2\nSi Cuenta > 0 entonces\n Mientras Cuenta > 0\n  Restar 1 a Cuenta\n Fin_mientras\nSi_no\n Mostrar "incorrecto"\nFin_si\nMostrar Cuenta'
  self.assertEqual(Runtime().run(code),'0')
 def test_runtime_physics_accepts_legacy_scalar_sizes(self):
  scene=[{'name':'Jugador','x':0,'y':0,'size':20,'physics':True,'collisions':True},{'name':'Pared','x':30,'y':0,'size':40,'physics':False,'collisions':True}]
  rt=Runtime(scene_objects=scene)
  rt.run('Velocidad Jugador = 100, 0\nActualizar fisica = 0.2')
  self.assertLessEqual(rt.objects['Jugador']['x'],10.001)

 def test_initial_variables_reject_nonfinite_values(self):
  with self.assertRaisesRegex(GrafisriptError,"contiene números no finitos"):
   Runtime().run("Mostrar 1",initial_variables={"Sensor":float("nan")})

 def test_unknown_variable_is_reported_instead_of_becoming_text(self):
  with self.assertRaisesRegex(GrafisriptError,"Variable no definida"):
   Runtime().run("Mostrar Vidas")

 def test_text_interpolation_rejects_missing_variable(self):
  with self.assertRaisesRegex(GrafisriptError,"Variable no definida en texto"):
   Runtime().run('Mostrar "Valor: {NoExiste}"')

 def test_typed_number_rejects_text_reassignment(self):
  with self.assertRaisesRegex(GrafisriptError,"conserva el tipo numero"):
   Runtime().run('Crear numero Vida = 3\nCambiar Vida = "mucho"')

 def test_sum_rejects_overflow_in_untyped_variables(self):
  with self.assertRaisesRegex(GrafisriptError,"números no finitos"):
   Runtime().run("Crear variable X = 1e308\nSumar 1e308 a X")

 def test_typed_number_rejects_nonfinite_assignment(self):
  with self.assertRaises(GrafisriptError):
   Runtime().run("Crear numero Valor = 1e309")

 def test_typed_declaration_duplicate_is_diagnostic(self):
  with self.assertRaisesRegex(GrafisriptError,"ya declarada"):
   Runtime().run("Crear numero Edad = 10\nCrear numero Edad = 12")

 def test_repeat_requires_integer_count(self):
  with self.assertRaisesRegex(GrafisriptError,"entero entre 0 y 10000"):
   Runtime().run("Repetir 2.5 veces\n Mostrar 1\nFin_repetir")

 def test_repeat_rejects_negative_count(self):
  with self.assertRaisesRegex(GrafisriptError,"entero entre 0 y 10000"):
   Runtime().run("Repetir -1 veces\n Mostrar 1\nFin_repetir")

 def test_nested_function_calls_share_instruction_budget(self):
  rt=Runtime(instruction_budget=100)
  source="Funcion Tick()\n Mostrar 1\nFin_funcion\nRepetir 60 veces\n Tick()\nFin_repetir"
  with self.assertRaisesRegex(GrafisriptError,"se superó el límite"):
   rt.run(source)

 def test_argument_splitter_handles_nested_calls_and_commas_in_strings(self):
  code='Funcion Eco(texto)\n Retornar texto\nFin_funcion\nMostrar Eco("uno, dos")'
  self.assertEqual(Runtime().run(code),"uno, dos")

 def test_argument_splitter_rejects_unbalanced_delimiters(self):
  rt=Runtime()
  rt.run('Funcion Eco(valor)\n Retornar valor\nFin_funcion')
  with self.assertRaisesRegex(GrafisriptError,"delimitadores"):
   rt.call_function("Eco",*[rt._split_args("([1, 2)")])

 def test_arithmetic_failures_are_reported_as_language_errors(self):
  with self.assertRaisesRegex(GrafisriptError,"Operación aritmética inválida"):
   Runtime().run("Mostrar 5 / 0")

 def test_incompatible_comparison_reports_language_error(self):
  with self.assertRaisesRegex(GrafisriptError,"Comparación incompatible"):
   Runtime().run('Mostrar "texto" > 2')

 def test_arithmetic_rejects_nonfinite_result(self):
  with self.assertRaisesRegex(GrafisriptError,"no finito"):
   Runtime().run("Mostrar 1e308 * 1e308")

 def test_scene_transition_request_command(self):
  rt=Runtime(initial_scene="Inicio")
  rt.run('Transicion a "Nivel 2"')
  self.assertEqual(rt.transition_request,{"scene":"Nivel 2","fade_seconds":0.35})

 def test_scene_transition_request_rejects_empty_destination(self):
  with self.assertRaisesRegex(GrafisriptError,"destino de transición vacío"):
   Runtime().run('Transicion a ""')

 if __name__=='__main__':unittest.main()
