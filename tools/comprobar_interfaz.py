"""Comprueba que la ventana principal y sus controles se construyen sin errores."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from studio_pc.blockforge_studio import Studio


def main():
    app = Studio()
    try:
        app.update_idletasks()
    finally:
        app.destroy()


if __name__ == "__main__":
    main()
