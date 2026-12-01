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
    def test_preflight_rejects_invalid_actualizar_signature(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"project";out=Path(tmp)/"bundle";root.mkdir()
            snapshot={"scenes":[{"name":"Main","objects":[{"name":"Player","attached_script":"PlayerScript","script_enabled":True}]}],
                      "scripts":{"PlayerScript":"Funcion Actualizar(delta, extra)\\n Mostrar delta\\nFin_funcion"}}
            with self.assertRaisesRegex(ValueError,"Actualizar acepta"):
                prepare_bundle(root,snapshot,out,target="linux")

    def test_preflight_allows_audio_calls_in_script_callbacks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"project";out=Path(tmp)/"bundle";root.mkdir()
            source=("Funcion Al_iniciar()\\n Reproducir sonido \\"inicio.wav\\"\\nFin_funcion\\n"
                    "Funcion Actualizar(delta)\\n Reproducir sonido \\"paso.wav\\"\\nFin_funcion")
            snapshot={"scenes":[{"name":"Main","objects":[{"name":"Player","attached_script":"PlayerScript","script_enabled":True}]}],
                      "scripts":{"PlayerScript":source}}
            data=prepare_bundle(root,snapshot,out,target="linux")
            self.assertEqual(data["scripts"]["PlayerScript"],source)

    def test_missing_sprite_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"project";out=Path(tmp)/"bundle";root.mkdir()
            snapshot={"scenes":[{"name":"Main","objects":[{"sprite":str(root/"missing.png")}]}],"scripts":{}}
            with self.assertRaisesRegex(FileNotFoundError,"Recursos ausentes"):
                prepare_bundle(root,snapshot,out,target="windows")

    def test_duplicate_scene_names_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"project";out=Path(tmp)/"bundle";root.mkdir()
            snapshot={"scenes":[{"name":"Inicio","objects":[]},{"name":"Inicio","objects":[]}],"scripts":{}}
            with self.assertRaisesRegex(ValueError,"duplicado"):
                prepare_bundle(root,snapshot,out,target="linux")
    def test_bundle_does_not_mutate_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"project";out=Path(tmp)/"bundle"
            sprite=root/"Recursos"/"Sprites"/"hero.png"
            sprite.parent.mkdir(parents=True);sprite.write_bytes(b"sprite")
            scene={"name":"Inicio","objects":[{"sprite":str(sprite)}]}
            snapshot={"scenes":[scene],"scripts":{}}
            before=json.loads(json.dumps(snapshot))
            prepare_bundle(root,snapshot,out,target="linux")
            self.assertEqual(snapshot,before)
    def test_external_assets_with_same_name_are_not_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"project";out=Path(tmp)/"bundle"
            root.mkdir()
            one=Path(tmp)/"one"/"shared.png";two=Path(tmp)/"two"/"shared.png"
            one.parent.mkdir();two.parent.mkdir();one.write_bytes(b"first");two.write_bytes(b"second")
            snapshot={"scenes":[{"name":"Main","objects":[{"sprite":str(one)},{"sprite":str(two)}]}],"scripts":{}}
            game=prepare_bundle(root,snapshot,out,target="linux")
            refs=[o["sprite"] for o in game["scenes"][0]["objects"]]
            self.assertNotEqual(refs[0],refs[1])
            self.assertEqual((out/refs[0]).read_bytes(),b"first")
            self.assertEqual((out/refs[1]).read_bytes(),b"second")
    def test_name_sanitizer(self):
        self.assertEqual(_safe_name("Mi juego: versión 2"),"Mi_juego__versión_2")
        self.assertEqual(_safe_name(""),"Juego")

if __name__=="__main__":unittest.main()
