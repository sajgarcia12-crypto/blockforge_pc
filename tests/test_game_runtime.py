import sys, unittest
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"studio_pc"))
from runtime_juego import Game, clamp_camera_center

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

if __name__=="__main__":unittest.main()
