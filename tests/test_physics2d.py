import unittest

from studio_pc.core.physics2d import step_physics, hitbox_rect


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

    def test_rectangular_size_is_used_by_default_hitbox(self):
        self.assertEqual(hitbox_rect({"x": 3, "y": 5, "size": [40, 20]}), (3, 5, 43, 25))

    def test_rectangular_size_controls_floor_landing(self):
        obj = {"x": 0, "y": 0, "size": [30, 20]}
        velocities = {0: [0.0, 0.0]}
        grounded = set()
        for _ in range(60):
            step_physics([obj], velocities, grounded, 1 / 60, ground_y=100)
        self.assertAlmostEqual(obj["y"], 80)
        self.assertIn(0, grounded)

    def test_custom_hitbox_offsets_and_size(self):
        obj = {"x": 10, "y": 20, "size": 64, "hitbox_enabled": True,
               "hitbox_offset_x": 8, "hitbox_offset_y": 12,
               "hitbox_width": 24, "hitbox_height": 30}
        self.assertEqual(hitbox_rect(obj), (18, 32, 42, 62))

    def test_custom_hitbox_landing_platform(self):
        player = {"x": 10, "y": 0, "size": 64, "hitbox_enabled": True,
                  "hitbox_offset_x": 12, "hitbox_offset_y": 10,
                  "hitbox_width": 24, "hitbox_height": 30}
        platform = {"x": 0, "y": 90, "size": 120, "physics": False}
        objects = [player, platform]
        velocities = {0: [0.0, 300.0]}
        grounded = set()
        for _ in range(30):
            contacts = step_physics(objects, velocities, grounded, 1 / 60, ground_y=500)
        self.assertAlmostEqual(hitbox_rect(player)[3], 90, places=3)
        self.assertIn(0, grounded)
        self.assertIn((0, 1), contacts)

    def test_custom_hitbox_horizontal_wall(self):
        player = {"x": 0, "y": 0, "size": 64, "hitbox_enabled": True,
                  "hitbox_offset_x": 10, "hitbox_offset_y": 8,
                  "hitbox_width": 20, "hitbox_height": 32}
        wall = {"x": 40, "y": 0, "size": 50, "physics": False}
        objects = [player, wall]
        velocities = {0: [500.0, 0.0]}
        for _ in range(12):
            step_physics(objects, velocities, set(), 1 / 60, ground_y=500)
        self.assertAlmostEqual(hitbox_rect(player)[2], 40, places=3)
        self.assertEqual(velocities[0][0], 0)

    def test_custom_hitbox_world_floor(self):
        obj = {"x": 5, "y": 0, "size": 64, "hitbox_enabled": True,
               "hitbox_offset_y": 10, "hitbox_height": 20}
        velocities = {0: [0.0, 0.0]}
        grounded = set()
        for _ in range(60):
            step_physics([obj], velocities, grounded, 1 / 60, ground_y=100)
        self.assertAlmostEqual(hitbox_rect(obj)[3], 100, places=3)
        self.assertIn(0, grounded)

    def test_acceleration_estimate_prevents_gravity_tunneling_from_rest(self):
        objects=[{"x":0,"y":0,"size":8,"gravity":100000,"physics":True},
                 {"x":-100,"y":12,"size":200,"physics":False}]
        velocities={0:[0.0,0.0]};grounded=set()
        for _ in range(8):
            contacts=step_physics(objects,velocities,grounded,0.04,ground_y=1000)
        self.assertLessEqual(objects[0]["y"]+8,12.01)
        self.assertIn(0,grounded)
        self.assertIn((0,1),contacts)

    def test_high_speed_body_does_not_pass_through_thin_platform(self):
        objects = [
            {"x": 20, "y": 0, "size": 16},
            {"x": 0, "y": 90, "size": 200, "physics": False},
        ]
        velocities = {0: [0.0, 1800.0]}
        grounded = set()
        for _ in range(12):
            contacts = step_physics(objects, velocities, grounded, 1 / 60, ground_y=500)
        self.assertAlmostEqual(objects[0]["y"] + 16, 90, places=2)
        self.assertIn(0, grounded)
        self.assertIn((0, 1), contacts)

    def test_custom_hitbox_ceiling_collision(self):
        player = {"x": 10, "y": 80, "size": 64, "hitbox_enabled": True,
                  "hitbox_offset_x": 5, "hitbox_offset_y": 6,
                  "hitbox_width": 20, "hitbox_height": 28}
        ceiling = {"x": 0, "y": 0, "size": 30, "physics": False}
        objects = [player, ceiling]
        velocities = {0: [0.0, -500.0]}
        contacts = set()
        for _ in range(12):
            contacts = step_physics(objects, velocities, set(), 1 / 60, ground_y=500)
            if (0, 1) in contacts:
                break
        self.assertGreaterEqual(hitbox_rect(player)[1], hitbox_rect(ceiling)[3] - 0.001)
        self.assertEqual(velocities[0][1], 0.0)
        self.assertIn((0, 1), contacts)

    def test_gravity_can_be_disabled(self):
        obj={"x":0,"y":10,"size":10,"gravity_enabled":False}
        velocities={0:[0.0,0.0]}
        step_physics([obj],velocities,set(),0.04,ground_y=500)
        self.assertAlmostEqual(obj["y"],10)
        self.assertEqual(velocities[0][1],0)

    def test_restitution_bounces_on_world_floor(self):
        obj={"x":0,"y":75,"size":20,"restitution":0.5}
        velocities={0:[0.0,200.0]}
        step_physics([obj],velocities,set(),0.04,ground_y=100)
        self.assertLessEqual(obj["y"]+obj["size"],100.001)
        self.assertLess(velocities[0][1],0)

    def test_corner_impact_can_start_rolling(self):
        block={"x":10,"y":80,"size":20,"friction":2.0}
        wall={"x":30,"y":80,"size":20,"physics":False}
        objects=[block,wall];velocities={0:[120.0,0.0]};grounded=set()
        step_physics(objects,velocities,grounded,1/60,ground_y=100)
        self.assertNotEqual(block.get("angular_velocity",0.0),0.0)
        self.assertNotEqual(block.get("rotation",0.0),0.0)
        self.assertNotEqual(velocities[0][0],0.0)

    def test_invalid_values_are_safely_normalized(self):
        objects = [{"x": float("nan"), "y": 0, "size": -2}]
        step_physics(objects, {0: [float("inf"), 0]}, set(), 0.02)
        self.assertTrue(abs(objects[0]["x"]) < 10000)


if __name__ == "__main__":
    unittest.main()
