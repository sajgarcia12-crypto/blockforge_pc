import ast
import unittest
from pathlib import Path

class GrafisriptHighlightingTests(unittest.TestCase):
    def test_editor_source_compiles_and_has_highlighter(self):
        source = Path("studio_pc/blockforge_studio.py").read_text(encoding="utf-8")
        ast.parse(source)
        self.assertIn("def _setup_grafisript_highlighting(self, widget):", source)
        self.assertEqual(source.count("self._setup_grafisript_highlighting("), 2)

    def test_palette_contains_distinct_command_categories(self):
        source = Path("studio_pc/blockforge_studio.py").read_text(encoding="utf-8")
        for category in ("event", "movement", "visual", "physics", "audio", "logic", "variables", "strings", "numbers", "comments"):
            self.assertIn('"'+category+'": "#', source)
        for token in ("Funcion", "Mover", "Color", "Fisica", "Reproducir sonido", "Crear variable"):
            self.assertIn(token, source)

    def test_command_colors_have_priority_over_identifier_colors(self):
        source = Path("studio_pc/blockforge_studio.py").read_text(encoding="utf-8")
        highlighter = source[source.index("def _setup_grafisript_highlighting"):source.index("def build_nodes")]
        self.assertIn('for tag in ("variables", "numbers", "event", "movement', highlighter)
        self.assertIn('widget.bind("<KeyRelease>"', highlighter)
        self.assertIn('widget.bind("<<Paste>>"', highlighter)

if __name__ == "__main__":
    unittest.main()
