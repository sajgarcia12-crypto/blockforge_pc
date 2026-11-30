import sys, unittest
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"studio_pc"))
from runtime_juego import Game, clamp_camera_center, find_transition_zone_request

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
