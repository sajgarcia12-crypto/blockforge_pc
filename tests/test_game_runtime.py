import sys
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"studio_pc"))
from runtime_juego import Game

class RuntimeSceneLookupTests(unittest.TestCase):
    def test_scene_transition_target_resolves_by_name(self):
        game=SimpleNamespace(scenes=[{"name":"Inicio"},{"name":"Nivel 2"}])
        self.assertEqual(Game.scene_index_by_name(game,"Nivel 2"),1)
    def test_missing_scene_transition_returns_none(self):
        game=SimpleNamespace(scenes=[{"name":"Inicio"}])
        self.assertIsNone(Game.scene_index_by_name(game,"No existe"))

import unittest
if __name__=="__main__":unittest.main()
