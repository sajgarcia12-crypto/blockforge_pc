import json
import tempfile
import unittest
from pathlib import Path

from studio_pc.core.game_exporter import prepare_bundle, _safe_name

class GameExporterBundleTests(unittest.TestCase):
    def test_portable_bundle_rewrites_project_sprite(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"project";out=Path(tmp)/"bundle"
            sprite=root/"Recursos"/"Sprites"/"hero.png"
            sprite.parent.mkdir(parents=True);sprite.write_bytes(b"sprite fixture")
            scene={"name":"Inicio","objects":[{"name":"Player","x":1,"y":2,"size":[24,30],"sprite":str(sprite),"is_player":True}]}
            snapshot={"nombre":"Test game","scenes":[scene],"scripts":{"Principal":""},"assets":[{"path":str(sprite),"type":"sprite"}]}
            data=prepare_bundle(root,snapshot,out,target="linux")
            self.assertEqual(data["format"],"blockforge-game")
            self.assertEqual(data["scenes"][0]["objects"][0]["sprite"],"Recursos/Sprites/hero.png")
            self.assertTrue((out/"Recursos"/"Sprites"/"hero.png").is_file())
            saved=json.loads((out/"game.json").read_text(encoding="utf-8"))
            self.assertEqual(saved["name"],"Test game")
    def test_missing_sprite_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"project";out=Path(tmp)/"bundle";root.mkdir()
            snapshot={"scenes":[{"name":"Main","objects":[{"sprite":str(root/"missing.png")}]}],"scripts":{}}
            with self.assertRaisesRegex(FileNotFoundError,"Recursos ausentes"):
                prepare_bundle(root,snapshot,out,target="windows")
    def test_name_sanitizer(self):
        self.assertEqual(_safe_name("Mi juego: versión 2"),"Mi_juego__versión_2")
        self.assertEqual(_safe_name(""),"Juego")

if __name__=="__main__":unittest.main()
