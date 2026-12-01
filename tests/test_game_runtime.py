import sys, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"studio_pc"))
from runtime_juego import Game, clamp_camera_center, find_transition_zone_request

class FakeAudioPlayer:
    def __init__(self):self.played=[];self.stops=0
    def play(self,path,volume=1.0):self.played.append((path,volume))
    def stop(self):self.stops+=1


class ExportedGameAudioTests(unittest.TestCase):
    def test_relative_audio_path_resolves_inside_export_bundle(self):
        from runtime_juego import make_game_audio_callback
        with tempfile.TemporaryDirectory() as folder:
            audio=Path(folder)/"Recursos"/"Otros"/"click.wav"
            audio.parent.mkdir(parents=True);audio.write_bytes(b"wav fixture")
            player=FakeAudioPlayer();callback=make_game_audio_callback(player,folder)
            callback("Recursos/Otros/click.wav")
            self.assertEqual(player.played,[(str(audio.resolve()),1.0)])
            callback(None)
            self.assertEqual(player.stops,1)

    def test_audio_path_cannot_escape_export_bundle(self):
        from runtime_juego import make_game_audio_callback
        with tempfile.TemporaryDirectory() as folder:
            player=FakeAudioPlayer();callback=make_game_audio_callback(player,folder)
            with self.assertRaisesRegex(ValueError,"dentro del juego"):
                callback("../outside.wav")

class ObjectScriptControlTests(unittest.TestCase):
    def test_disabled_or_missing_object_script_does_not_block_native_controls(self):
        from runtime_juego import object_script_controls
        host=SimpleNamespace(runtimes={"PlayerScript":object()})
        self.assertTrue(object_script_controls({"attached_script":"PlayerScript","script_enabled":True},host))
        self.assertFalse(object_script_controls({"attached_script":"PlayerScript","script_enabled":False},host))
        self.assertFalse(object_script_controls({"attached_script":"Missing","script_enabled":True},host))
        self.assertFalse(object_script_controls({},host))

class RuntimeSceneLookupTests(unittest.TestCase):
    def test_scene_transition_target_resolves_by_name(self):
        game=SimpleNamespace(scenes=[{"name":"Inicio"},{"name":"Nivel 2"}])
        self.assertEqual(Game.scene_index_by_name(game,"Nivel 2"),1)
    def test_camera_clamp_keeps_view_inside_world_bounds(self):
        self.assertEqual(clamp_camera_center(0,0,800,600,1,2000,1200,True),(400.0,270.0))
    def test_camera_clamp_centers_small_world(self):
        self.assertEqual(clamp_camera_center(900,900,800,600,1,300,200,True),(150.0,100.0))
    def test_camera_bounds_toggle_preserves_free_position(self):
        self.assertEqual(clamp_camera_center(-100,200,800,600,1,2000,1200,False),(-100,200))
    def test_missing_scene_transition_returns_none(self):
        game=SimpleNamespace(scenes=[{"name":"Inicio"}])
        self.assertIsNone(Game.scene_index_by_name(game,"No existe"))

class TransitionZoneDetectionTests(unittest.TestCase):
    def test_trigger_detects_overlap_and_returns_destination_spawn(self):
        objects=[{"name":"Player","x":12,"y":15,"size":[20,30]},{"name":"Door","x":20,"y":20,"size":[40,50],"transition_zone":{"scene":"Room B","spawn":[100,200],"fade_seconds":0.5}}]
        self.assertEqual(find_transition_zone_request(objects,0,"Room A"),{"scene":"Room B","fade_seconds":0.5,"spawn":[100,200]})
    def test_trigger_ignores_nonoverlap_and_same_scene(self):
        objects=[{"x":0,"y":0,"size":10},{"x":50,"y":50,"size":10,"transition_zone":{"scene":"Room A"}}]
        self.assertIsNone(find_transition_zone_request(objects,0,"Room A"))
        objects[1]["x"]=5
        self.assertIsNone(find_transition_zone_request(objects,0,"Room A"))
    def test_invalid_zone_data_does_not_crash_runtime(self):
        objects=[{"x":"bad","y":0,"size":10},{"x":0,"y":0,"size":10,"transition_zone":{"scene":"B"}}]
        self.assertIsNone(find_transition_zone_request(objects,0,"A"))

if __name__=="__main__":unittest.main()
