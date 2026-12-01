"""Comprueba que la ventana principal y sus controles se construyen sin errores."""
import sys
import time
import tkinter as tk
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from studio_pc.blockforge_studio import Studio


def main():
    app = Studio()
    try:
        app.update_idletasks()
        assert len(app.scene_split.panes()) == 2, "Scene and dock should be separated by a vertical sash"
        assert app.bottom_dock.winfo_parent() == str(app.scene_split), "Dock should be a direct child of the vertical paned window"

        # Verify scene editing: select and drag an object.
        test_object = {"name": "Prueba", "x": 100.0, "y": 100.0, "size": 48, "color": "#4777b6", "physics": False}
        app.scenes[app.current_scene]["objects"] = [test_object]
        app.scene_objects = app.scenes[app.current_scene]["objects"]
        app.scene_select(type("Event", (), {"x": 110, "y": 110})())
        assert app.selected_object == 0, "Click should select the scene object"
        app.scene_move(type("Event", (), {"x": 150, "y": 140})())
        assert test_object["x"] == 140 and test_object["y"] == 130, "Dragging should move the object"
        app.scene_release(type("Event", (), {"x": 150, "y": 140})())

        # Verify line and rectangle tools draw actual pixels.
        app.bottom_dock.select(app.sprite_tab)
        app.update_idletasks()
        app.draw_sprite()
        cell = app.cells["cell"]
        origin_x, origin_y = app.cells["x"], app.cells["y"]
        app.pixel_color = "#ff0000"
        app.paint_mode = "linea"
        app.shape_start = app.shape_current = None
        start_event_x, start_event_y = int(origin_x + 2.5 * cell), int(origin_y + 2.5 * cell)
        end_event_x, end_event_y = int(origin_x + 6.5 * cell), int(origin_y + 2.5 * cell)
        start_pixel = int((start_event_x - origin_x) / cell), int((start_event_y - origin_y) / cell)
        end_pixel = int((end_event_x - origin_x) / cell), int((end_event_y - origin_y) / cell)
        app.paint(type("Event", (), {"x": start_event_x, "y": start_event_y})())
        app.paint(type("Event", (), {"x": end_event_x, "y": end_event_y})())
        app.paint_release()
        assert app.frames[app.frame_index][start_pixel[1]][start_pixel[0]] == "#ff0000" and app.frames[app.frame_index][end_pixel[1]][end_pixel[0]] == "#ff0000", "Line tool should paint between its endpoints"

        app.paint_mode = "rectangulo"
        app.shape_start = app.shape_current = None
        rect_start_x, rect_start_y = int(origin_x + 3.5 * cell), int(origin_y + 4.5 * cell)
        rect_end_x, rect_end_y = int(origin_x + 7.5 * cell), int(origin_y + 7.5 * cell)
        rect_start_pixel = int((rect_start_x - origin_x) / cell), int((rect_start_y - origin_y) / cell)
        rect_end_pixel = int((rect_end_x - origin_x) / cell), int((rect_end_y - origin_y) / cell)
        app.paint(type("Event", (), {"x": rect_start_x, "y": rect_start_y})())
        app.paint(type("Event", (), {"x": rect_end_x, "y": rect_end_y})())
        app.paint_release()
        assert app.frames[app.frame_index][rect_start_pixel[1]][rect_start_pixel[0]] == "#ff0000" and app.frames[app.frame_index][rect_end_pixel[1]][rect_end_pixel[0]] == "#ff0000", "Rectangle tool should paint its outline"

        app.add_frame()
        assert len(app.frames) == 2 and app.frame_index == 1, "New frame should be created and selected"

        # Exercise the actual scene preview and particle preview event loops.
        callback_errors = []
        app.report_callback_exception = lambda exc, value, tb: callback_errors.append(f"{exc.__name__}: {value}")
        for job in app.tk.call("after", "info"):
            app.after_cancel(job)
        app.start_scene_preview()
        app.update_idletasks()
        for _ in range(3):
            app.update()
            time.sleep(0.02)
        for child in app.winfo_children():
            if isinstance(child, tk.Toplevel):
                child.destroy()
        app.preview_particles()
        app.update_idletasks()
        for _ in range(3):
            app.update()
            time.sleep(0.02)
        for child in app.winfo_children():
            if isinstance(child, tk.Toplevel):
                child.destroy()
        assert not callback_errors, "Tk callback failed: " + "; ".join(callback_errors)
    finally:
        app.destroy()


if __name__ == "__main__":
    main()
