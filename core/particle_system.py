"""Simulación ligera y segura de partículas 2D para BlockForge Studio."""
import math
import random

PRESETS = {
    "Humo": {"color": "#aeb8c4", "rate": 12, "life": 1.8, "speed": 34, "spread": 0.8, "size": 4, "gravity": -18, "burst": 0},
    "Fuego": {"color": "#ff7a24", "rate": 24, "life": 0.75, "speed": 62, "spread": 0.65, "size": 3, "gravity": -35, "burst": 0},
    "Chispas": {"color": "#ffe66d", "rate": 18, "life": 0.65, "speed": 145, "spread": 1.4, "size": 2, "gravity": 95, "burst": 0},
    "Lluvia": {"color": "#63b9ff", "rate": 55, "life": 1.4, "speed": 260, "spread": 0.12, "size": 2, "gravity": 35, "burst": 0},
    "Explosión": {"color": "#ff9f43", "rate": 0, "life": 0.85, "speed": 190, "spread": math.tau, "size": 3, "gravity": 65, "burst": 36},
}

def _number(value, default, low, high):
    try:
        number = float(value)
        if not math.isfinite(number):
            return default
        return max(low, min(high, number))
    except (TypeError, ValueError):
        return default

def advance_particles(emitters, particles, clock, dt, rng=None):
    """Avanza partículas con delta acotado y devuelve (reloj, partículas)."""
    rng = rng or random
    dt = _number(dt, 0.0, 0.0, 0.05)
    clock = _number(clock, 0.0, 0.0, 1e9) + dt
    alive = []
    for p in particles:
        p = dict(p)
        p["life"] = _number(p.get("life"), 0, 0, 60) - dt
        if p["life"] <= 0:
            continue
        p["x"] = _number(p.get("x"), 0, -1e6, 1e6) + _number(p.get("vx"), 0, -2000, 2000) * dt
        p["y"] = _number(p.get("y"), 0, -1e6, 1e6) + _number(p.get("vy"), 0, -2000, 2000) * dt
        p["vy"] = _number(p.get("vy"), 0, -2000, 2000) + _number(p.get("gravity"), 0, -2000, 2000) * dt
        alive.append(p)
    for emitter in emitters:
        preset = PRESETS.get(str(emitter.get("preset", "")))
        if not preset or not emitter.get("enabled", True):
            continue
        burst = int(_number(preset["burst"], 0, 0, 100))
        if burst:
            count = burst if not emitter.get("_burst_emitted", False) else 0
            emitter["_burst_emitted"] = True
        else:
            rate = int(_number(preset["rate"], 0, 0, 1000))
            accumulator = _number(emitter.get("_particle_accumulator"), 0, 0, 1000) + rate * dt
            count = int(accumulator)
            emitter["_particle_accumulator"] = accumulator - count
        for _ in range(min(count, 100)):
            angle = -math.pi / 2 + rng.uniform(-preset["spread"], preset["spread"])
            speed = preset["speed"] * rng.uniform(0.65, 1.25)
            alive.append({
                "x": _number(emitter.get("x"), 0, -1e6, 1e6),
                "y": _number(emitter.get("y"), 0, -1e6, 1e6),
                "vx": math.cos(angle) * speed, "vy": math.sin(angle) * speed,
                "gravity": preset["gravity"], "life": preset["life"] * rng.uniform(0.75, 1.25),
                "size": preset["size"], "color": preset["color"],
            })
    return clock, alive[-1200:]
