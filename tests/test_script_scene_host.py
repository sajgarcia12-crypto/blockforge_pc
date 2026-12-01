import unittest
import tempfile
from pathlib import Path

from studio_pc.core.script_scene_host import ScriptSceneHost, ensure_object_script
from studio_pc.core.physics2d import step_physics


class ScriptSceneHostTests(unittest.TestCase):
    def test_object_scripts_are_uniquely_bound_and_persisted(self):
        scripts = {"Objeto_Heroe": "# existing script"}
        first = {"name": "Heroe"}
        second = {"name": "Moneda"}
        first_name = ensure_object_script(first, scripts)
        second_name = ensure_object_script(second, scripts)
        self.assertNotEqual(first_name, second_name)
        self.assertEqual(first["attached_script"], first_name)
        self.assertTrue(first["script_enabled"])
        self.assertEqual(second["attached_script"], second_name)
        self.assertTrue(second["script_enabled"])
        self.assertIn("\n", scripts[first_name])
        self.assertNotIn("\\n", scripts[first_name])
        self.assertEqual(ensure_object_script(first, scripts), first_name)
        self.assertEqual(len(scripts), 3)

    def test_attached_script_initializes_once_and_updates_live_scene(self):
        scene = [{
            "name": "Heroe", "x": 0, "y": 0, "size": 32,
            "attached_script": "Jugador", "script_enabled": True,
        }]
        source = (
            "Crear variable Cuenta = 0\n"
            "Funcion Al_iniciar()\n"
            " Mover Heroe a 5, 10\n"
            "Fin_funcion\n"
            "Funcion Actualizar(delta)\n"
            " Cambiar Cuenta = Cuenta + 1\n"
            " Mover Heroe a Cuenta * 10, 20\n"
            "Fin_funcion"
        )
        host = ScriptSceneHost(scene, {"Jugador": source})
        self.assertEqual(host.start(), [])
        self.assertEqual((scene[0]["x"], scene[0]["y"]), (5, 10))
        host.update(1 / 60, now=1.0)
        host.update(1 / 60, now=1.02)
        self.assertEqual((scene[0]["x"], scene[0]["y"]), (20, 20))
        self.assertEqual(host.runtimes["Jugador"].variables["Cuenta"], 2)

    def test_attached_script_can_read_live_input_and_delta(self):
        scene = [{
            "name": "Heroe", "x": 0, "y": 0,
            "attached_script": "Control", "script_enabled": True,
        }]
        source = (
            "Crear variable Posicion = 0\n"
            "Funcion Actualizar(delta)\n"
            " Si Tecla_Derecha entonces\n"
            "  Cambiar Posicion = Delta * 100\n"
            " Fin_si\n"
            "Fin_funcion"
        )
        host = ScriptSceneHost(scene, {"Control": source})
        self.assertEqual(host.start(), [])
        host.update(0.25, {"Tecla_Derecha": True})
        self.assertEqual(host.runtimes["Control"].variables["Posicion"], 25)

    def test_relative_sprite_path_resolves_inside_project_resources(self):
        with tempfile.TemporaryDirectory() as folder:
            sprite = Path(folder) / "Recursos" / "Sprites" / "hero.png"
            sprite.parent.mkdir(parents=True)
            sprite.write_bytes(b"sprite-placeholder")
            scene = [{
                "name": "Heroe", "attached_script": "Sprite",
                "script_enabled": True,
            }]
            host = ScriptSceneHost(
                scene, {"Sprite": 'Cambiar sprite de Heroe a "hero.png"'},
                project_root=folder,
            )
            self.assertEqual(host.start(), [])
            self.assertEqual(scene[0]["sprite"], str(sprite.resolve()))

    def test_camera_follow_target_is_exposed_to_preview(self):
        scene = [
            {"name": "Heroe", "attached_script": "Camara", "script_enabled": True},
            {"name": "Objetivo"},
        ]
        host = ScriptSceneHost(scene, {"Camara": "Camara seguir Objetivo"})
        self.assertEqual(host.start(), [])
        self.assertEqual(host.runtimes["Camara"].camera_target, "Objetivo")

    def test_scene_change_is_reported_to_game_preview(self):
        scene = [{
            "name": "Heroe", "attached_script": "Portal",
            "script_enabled": True,
        }]
        host = ScriptSceneHost(
            scene, {"Portal": 'Cambiar escena a "Nivel2"'},
            scene_name="Nivel1",
        )
        self.assertEqual(host.start(), [])
        self.assertEqual(host.requested_scene, "Nivel2")

    def test_script_movement_command_activates_preview_physics(self):
        scene = [{
            "name": "Heroe", "x": 0, "y": 0, "vx": 0, "vy": 0,
            "physics": False, "attached_script": "Movimiento",
            "script_enabled": True,
        }]
        host = ScriptSceneHost(scene, {"Movimiento": "Mover Heroe = Derecha"})
        self.assertEqual(host.start(), [])
        self.assertTrue(scene[0]["physics"])
        velocities = {0: [scene[0]["vx"], scene[0]["vy"]]}
        grounded = set()
        step_physics(scene, velocities, grounded, 0.02, ground_y=1000)
        self.assertGreater(scene[0]["x"], 0)
        self.assertEqual(scene[0]["vx"], 250)

    def test_script_velocity_is_applied_to_live_scene(self):
        scene = [{
            "name": "Heroe", "vx": 0, "vy": 0,
            "attached_script": "Movimiento", "script_enabled": True,
        }]
        source = "Velocidad Heroe = 180, -40"
        host = ScriptSceneHost(scene, {"Movimiento": source})
        self.assertEqual(host.start(), [])
        self.assertEqual((scene[0]["vx"], scene[0]["vy"]), (180, -40))

    def test_attached_script_changes_live_appearance_properties(self):
        scene = [{"name": "Heroe", "size": 32, "color": "#50A0F0",
                  "attached_script": "Apariencia", "script_enabled": True}]
        source = (
            "Tamaño Heroe = 60, 20\n"
            'Color Heroe = "#FF0000"\n'
            "Visible Heroe = Falso"
        )
        host = ScriptSceneHost(scene, {"Apariencia": source})
        self.assertEqual(host.start(), [])
        self.assertEqual(scene[0]["size"], [60.0, 20.0])
        self.assertEqual(scene[0]["color"], "#FF0000")
        self.assertFalse(scene[0]["visible"])
    def test_script_created_objects_are_added_to_live_scene(self):
        scene = [{
            "name": "Heroe", "attached_script": "Spawner",
            "script_enabled": True,
        }]
        host = ScriptSceneHost(scene, {"Spawner": "Crear objeto Moneda\nMover Moneda a 40, 50"})
        self.assertEqual(host.start(), [])
        self.assertEqual(len(scene), 2)
        self.assertEqual((scene[1]["name"], scene[1]["x"], scene[1]["y"]), ("Moneda", 40, 50))

    def test_attached_update_changes_live_scene_properties_each_frame(self):
        scene = [{
            "name": "Heroe", "visible": True, "physics": False,
            "attached_script": "Animacion", "script_enabled": True,
        }]
        source = (
            "Crear variable Contador = 0\n"
            "Funcion Actualizar(delta)\n"
            " Cambiar Contador = Contador + 1\n"
            " Si Contador >= 2 entonces\n"
            "  Visible Heroe = Falso\n"
            "  Fisica Heroe = Verdadero\n"
            " Fin_si\n"
            "Fin_funcion"
        )
        host = ScriptSceneHost(scene, {"Animacion": source})
        self.assertEqual(host.start(), [])
        self.assertTrue(scene[0]["visible"])
        host.update(1 / 60)
        self.assertTrue(scene[0]["visible"])
        host.update(1 / 60)
        self.assertFalse(scene[0]["visible"])
        self.assertTrue(scene[0]["physics"])
        self.assertEqual(host.runtimes["Animacion"].variables["Contador"], 2)

    def test_live_input_can_control_scene_object_velocity(self):
        scene = [{
            "name": "Heroe", "vx": 0, "vy": 0,
            "attached_script": "Control", "script_enabled": True,
        }]
        source = (
            "Funcion Actualizar(delta)\n"
            " Si Tecla_Derecha entonces\n"
            "  Velocidad Heroe = 220, 0\n"
            " Si_no\n"
            "  Velocidad Heroe = 0, 0\n"
            " Fin_si\n"
            "Fin_funcion"
        )
        host = ScriptSceneHost(scene, {"Control": source})
        self.assertEqual(host.start(), [])
        host.update(1 / 60, {"Tecla_Derecha": True})
        self.assertEqual(scene[0]["vx"], 220)
        host.update(1 / 60, {"Tecla_Derecha": False})
        self.assertEqual(scene[0]["vx"], 0)

    def test_script_can_jump_using_grounded_state_and_live_input(self):
        scene = [{
            "name": "Heroe", "x": 0, "y": 0, "vx": 0, "vy": 0,
            "on_ground": True, "attached_script": "Salto", "script_enabled": True,
        }]
        source = (
            "Funcion Actualizar(delta)\n"
            " Si Tecla_Saltar entonces\n"
            "  Saltar Heroe = 420\n"
            " Fin_si\n"
            "Fin_funcion"
        )
        host = ScriptSceneHost(scene, {"Salto": source})
        self.assertEqual(host.start(), [])
        host.update(1 / 60, {"Tecla_Saltar": True})
        self.assertEqual(scene[0]["vy"], -420)
        self.assertFalse(scene[0]["on_ground"])

    def test_each_object_has_independent_attached_script_runtime(self):
        scene = [
            {"name": "Heroe", "x": 0, "vx": 0, "vy": 0, "physics": False,
             "attached_script": "ControlHeroe", "script_enabled": True},
            {"name": "Moneda", "x": 10, "visible": True,
             "attached_script": "ControlMoneda", "script_enabled": True},
        ]
        scripts = {
            "ControlHeroe": "Funcion Actualizar(delta)\n Velocidad Heroe = 120, 0\nFin_funcion",
            "ControlMoneda": "Funcion Actualizar(delta)\n Visible Moneda = Falso\nFin_funcion",
        }
        host = ScriptSceneHost(scene, scripts)
        self.assertEqual(host.start(), [])
        host.update(1 / 60)
        self.assertEqual(scene[0]["vx"], 120)
        self.assertTrue(scene[0]["physics"])
        self.assertFalse(scene[1]["visible"])
        self.assertNotEqual(host.runtimes["ControlHeroe"], host.runtimes["ControlMoneda"])

    def test_script_effects_survive_frame_sync_and_are_applied_to_physics(self):
        scene = [{"name": "Heroe", "x": 0, "y": 0, "vx": 0, "vy": 0,
                  "physics": False, "attached_script": "Move", "script_enabled": True}]
        source = "Funcion Actualizar(delta)\n Velocidad Heroe = 180, 0\nFin_funcion"
        host = ScriptSceneHost(scene, {"Move": source})
        self.assertEqual(host.start(), [])
        velocities = {0: [0.0, 0.0]}; grounded = set()
        host.update(0.016)
        velocities[0] = [scene[0]["vx"], scene[0]["vy"]]
        step_physics(scene, velocities, grounded, 0.016, ground_y=1000)
        self.assertGreater(scene[0]["x"], 0)
        self.assertEqual(scene[0]["vx"], 180)

    def test_missing_attached_script_is_reported_in_diagnostics(self):
        scene = [{"name": "Heroe", "attached_script": "Inexistente", "script_enabled": True}]
        host = ScriptSceneHost(scene, {})
        errors=host.start()
        self.assertIn("Script Inexistente: no existe en el proyecto.",errors[0])
        self.assertIn("Auto-recuperación",errors[0])
        self.assertFalse(scene[0]["script_enabled"])
        self.assertEqual(host.runtimes, {})
        self.assertEqual(host.recovery_events[0]["action"],"desactivar enlace")

    def test_startup_error_does_not_leave_partial_runtime_enabled(self):
        scene = [{"name": "Heroe", "attached_script": "Fallido", "script_enabled": True}]
        host = ScriptSceneHost(scene, {"Fallido": "Al_iniciar()\n"})
        errors = host.start()
        self.assertTrue(errors)
        self.assertNotIn("Fallido", host.runtimes)
    def test_invalid_frame_delta_is_recovered_as_zero(self):
        scene=[{"name":"Heroe","attached_script":"Delta","script_enabled":True}]
        scripts={"Delta":"Crear variable Recibido = -1\nFuncion Actualizar(delta)\n Cambiar Recibido = Delta\nFin_funcion"}
        host=ScriptSceneHost(scene,scripts)
        self.assertEqual(host.start(),[])
        host.update(float("nan"))
        self.assertEqual(host.runtimes["Delta"].variables["Recibido"],0)
        self.assertEqual(host.recovery_events[-1]["action"],"clamp delta to zero")

    def test_large_frame_delta_is_clamped(self):
        scene=[{"name":"Heroe","attached_script":"Delta","script_enabled":True}]
        scripts={"Delta":"Crear variable Recibido = 0\nFuncion Actualizar(delta)\n Cambiar Recibido = Delta\nFin_funcion"}
        host=ScriptSceneHost(scene,scripts)
        self.assertEqual(host.start(),[])
        host.update(1.5)
        self.assertEqual(host.runtimes["Delta"].variables["Recibido"],0.25)

    def test_nonfinite_engine_input_is_discarded_without_quarantining_script(self):
        scene=[{"name":"Heroe","attached_script":"Input","script_enabled":True}]
        scripts={"Input":"Crear variable Sensor = 2\nFuncion Actualizar(delta)\n Cambiar Sensor = Sensor + 1\nFin_funcion"}
        host=ScriptSceneHost(scene,scripts)
        self.assertEqual(host.start(),[])
        host.update(0.016,inputs={"Sensor":float("inf")})
        self.assertIn("Input",host.runtimes)
        self.assertEqual(host.runtimes["Input"].variables["Sensor"],3)
        self.assertTrue(any("Entrada Sensor no finita descartada" in error for error in host.errors))

    def test_disabled_script_does_not_execute(self):
        scene = [{
            "name": "Heroe", "x": 0, "attached_script": "Off",
            "script_enabled": False,
        }]
        host = ScriptSceneHost(scene, {"Off": "Mover Heroe a 100, 100"})
        self.assertEqual(host.start(), [])
        self.assertEqual(scene[0]["x"], 0)
        self.assertEqual(host.runtimes, {})


    def test_startup_failure_rolls_back_scene_and_quarantines_script(self):
        scene = [{"name":"Heroe","x":1,"y":2,"attached_script":"Bad","script_enabled":True}]
        scripts = {"Bad":"Mover Heroe a 100, 200\nFuncion Al_iniciar()\n Mover Heroe a 500, 600\n OrdenMala\nFin_funcion"}
        host = ScriptSceneHost(scene, scripts)
        errors = host.start()
        self.assertEqual((scene[0]["x"],scene[0]["y"]),(1,2))
        self.assertFalse(scene[0]["script_enabled"])
        self.assertNotIn("Bad",host.runtimes)
        self.assertIn("Auto-recuperación",errors[0])

    def test_update_failure_rolls_back_frame_and_quarantines_script(self):
        scene = [{"name":"Heroe","x":0,"y":0,"attached_script":"Bad","script_enabled":True}]
        scripts = {"Bad":"Crear variable Cuenta = 0\nFuncion Actualizar(delta)\n Cambiar Cuenta = Cuenta + 1\n Mover Heroe a 99, 88\n OrdenMala\nFin_funcion"}
        host = ScriptSceneHost(scene,scripts)
        self.assertEqual(host.start(),[])
        errors=host.update(0.016)
        self.assertEqual((scene[0]["x"],scene[0]["y"]),(0,0))
        self.assertFalse(scene[0]["script_enabled"])
        self.assertNotIn("Bad",host.runtimes)
        self.assertIn("Auto-recuperación",errors[-1])

    def test_failed_script_is_quarantined_only_once_and_other_scripts_continue(self):
        scene = [
            {"name":"Heroe","x":0,"attached_script":"Bad","script_enabled":True},
            {"name":"Moneda","visible":True,"attached_script":"Good","script_enabled":True},
        ]
        scripts = {
            "Bad":"Funcion Actualizar(delta)\n OrdenMala\nFin_funcion",
            "Good":"Funcion Actualizar(delta)\n Visible Moneda = Falso\nFin_funcion",
        }
        host=ScriptSceneHost(scene,scripts)
        self.assertEqual(host.start(),[])
        first=host.update(0.016)
        second=host.update(0.016)
        self.assertFalse(scene[0]["script_enabled"])
        self.assertFalse(scene[1]["visible"])
        self.assertEqual(len(first),1)
        self.assertEqual(len(second),1)

    def test_invalid_actualizar_signature_is_quarantined_at_scene_start(self):
        scene=[{"name":"Heroe","attached_script":"Bad","script_enabled":True}]
        host=ScriptSceneHost(scene,{"Bad":"Funcion Actualizar(delta, extra)\n Mostrar delta\nFin_funcion"})
        errors=host.start()
        self.assertEqual(len(errors),1)
        self.assertFalse(scene[0]["script_enabled"])
        self.assertNotIn("Bad",host.runtimes)
        self.assertIn("Actualizar acepta",errors[0])

    def test_grafisript_audio_commands_reach_the_game_audio_backend(self):
        scene=[{"name":"Heroe","attached_script":"Audio","script_enabled":True}]
        played=[]
        source=("Funcion Al_iniciar()\n Reproducir sonido \"inicio.wav\"\nFin_funcion\n"
                "Funcion Actualizar(delta)\n Detener sonido\nFin_funcion")
        host=ScriptSceneHost(scene,{"Audio":source},audio_player=played.append)
        self.assertEqual(host.start(),[])
        host.update(1/60)
        self.assertEqual(played,["inicio.wav",None])
    def test_transition_request_is_exposed_and_consumed_once(self):
        scene=[{"name":"Player","attached_script":"T","script_enabled":True}]
        scripts={"T":'Transicion a "Nivel 2"'}
        host=ScriptSceneHost(scene,scripts,scene_name="Inicio")
        self.assertEqual(host.start(),[])
        self.assertEqual(host.requested_transition,{"scene":"Nivel 2","fade_seconds":0.35})
        self.assertIsNone(host.requested_transition)

if __name__ == "__main__":
    unittest.main()
