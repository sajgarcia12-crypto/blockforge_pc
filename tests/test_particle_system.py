import unittest
from studio_pc.core.particle_system import PRESETS, advance_particles

class ParticleSystemTests(unittest.TestCase):
    def test_presets_exist(self):
        self.assertEqual(set(PRESETS), {"Humo","Fuego","Chispas","Lluvia","Explosión"})

    def test_emitter_generates_particles_over_time(self):
        emitter={"preset":"Fuego","x":10,"y":20}
        _, particles=advance_particles([emitter],[],0,0.05)
        self.assertGreater(len(particles),0)
        self.assertEqual(particles[0]["x"],10)

    def test_rate_accumulates_small_frames(self):
        emitter={"preset":"Fuego","x":0,"y":0}
        particles=[];clock=0
        for _ in range(30):
            clock,particles=advance_particles([emitter],particles,clock,1/30)
        self.assertGreaterEqual(len(particles),20)

    def test_particles_move_and_expire(self):
        particle={"x":0,"y":0,"vx":10,"vy":0,"gravity":0,"life":0.1,"size":2,"color":"#fff"}
        _, moved=advance_particles([], [particle],0,0.05)
        self.assertAlmostEqual(moved[0]["x"],0.5)
        _, expired=advance_particles([],moved,0,0.05)
        self.assertEqual(expired,[])

    def test_explosion_emits_only_once(self):
        emitter={"preset":"Explosión","x":0,"y":0}
        _, first=advance_particles([emitter],[],0,0.016)
        _, second=advance_particles([emitter],first,0.016,0.016)
        self.assertEqual(len(first),36)
        self.assertEqual(len(second),36)

    def test_disabled_unknown_and_invalid_delta(self):
        emitters=[{"preset":"???","enabled":True},{"preset":"Fuego","enabled":False}]
        _, particles=advance_particles(emitters,[],0,5)
        self.assertEqual(particles,[])

if __name__=="__main__":
    unittest.main()
