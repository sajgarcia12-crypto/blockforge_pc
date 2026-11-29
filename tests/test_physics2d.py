import unittest

from studio_pc.core.physics2d import step_physics


class Physics2DTests(unittest.TestCase):
    def test_dynamic_body_falls_and_lands_on_world_floor(self):
        objects = [{"x": 10, "y": 0, "size": 20}]
        velocities = {0: [0.0, 0.0]}
        grounded = set()
        for _ in range(60):
            step_physics(objects, velocities, grounded, 1 / 60, ground_y=100)
        self.assertAlmostEqual(objects[0]["y"], 80)
        self.assertEqual(velocities[0][1], 0)
        self.assertIn(0, grounded)

    def test_static_body_does_not_move(self):
        objects = [{"x": 0, "y": 0, "physics": False}]
        step_physics(objects, {}, set(), 0.04, ground_y=500)
        self.assertEqual(objects[0]["y"], 0)

    def test_landing_on_platform(self):
        objects = [
            {"name": "Player", "x": 10, "y": 0, "size": 20},
            {"name": "Platform", "x": 0, "y": 80, "size": 100, "physics": False},
        ]
        velocities = {0: [0.0, 300.0]}
        grounded = set()
        for _ in range(30):
            contacts = step_physics(objects, velocities, grounded, 1 / 60, ground_y=500)
        self.assertAlmostEqual(objects[0]["y"], 60)
        self.assertIn(0, grounded)
        self.assertIn((0, 1), contacts)

    def test_horizontal_collision_stops_body(self):
        objects = [
            {"x": 0, "y": 0, "size": 20},
            {"x": 40, "y": 0, "size": 20, "physics": False},
        ]
        velocities = {0: [500.0, 0.0]}
        for _ in range(10):
            step_physics(objects, velocities, set(), 1 / 60, ground_y=500)
        self.assertAlmostEqual(objects[0]["x"], 20)
        self.assertEqual(velocities[0][0], 0)

    def test_invalid_values_are_safely_normalized(self):
        objects = [{"x": float("nan"), "y": 0, "size": -2}]
        step_physics(objects, {0: [float("inf"), 0]}, set(), 0.02)
        self.assertTrue(abs(objects[0]["x"]) < 10000)


if __name__ == "__main__":
    unittest.main()
