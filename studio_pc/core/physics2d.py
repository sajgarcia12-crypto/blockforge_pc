"""Solucionador de física 2D con hitboxes AABB personalizadas."""
import math


def _number(value, default):
    try:
        result = float(value)
    except (TypeError, ValueError):
        return default
    return result if math.isfinite(result) else default


def hitbox_rect(obj):
    """Hitbox en coordenadas del mundo; admite offset y dimensiones independientes."""
    x = _number(obj.get("x"), 0.0)
    y = _number(obj.get("y"), 0.0)
    size = max(1.0, _number(obj.get("size"), 48.0))
    if obj.get("hitbox_enabled", False):
        ox = _number(obj.get("hitbox_offset_x"), 0.0)
        oy = _number(obj.get("hitbox_offset_y"), 0.0)
        width = max(1.0, _number(obj.get("hitbox_width"), size))
        height = max(1.0, _number(obj.get("hitbox_height"), size))
    else:
        ox = oy = 0.0
        width = height = size
    return x + ox, y + oy, x + ox + width, y + oy + height


def _rect(obj):
    return hitbox_rect(obj)


def _overlap(a, b):
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]


def step_physics(objects, velocities, grounded, dt, ground_y=600.0):
    """Simula gravedad y resolución por ejes usando hitboxes; retorna pares de contacto."""
    dt = max(0.0, min(_number(dt, 0.0), 0.04))
    ground_y = _number(ground_y, 600.0)
    if not objects or dt == 0:
        return set()
    active = [i for i, obj in enumerate(objects) if obj.get("physics", True)]
    grounded.difference_update(active)
    max_speed = max((max(abs(_number(v, 0.0)) for v in velocities.get(i, (0.0, 0.0))) for i in active), default=0.0)
    min_hitbox = min((max(1.0, _rect(objects[i])[2]-_rect(objects[i])[0], _rect(objects[i])[3]-_rect(objects[i])[1]) for i in active), default=48.0)
    steps = max(1, min(12, int(math.ceil(max_speed * dt / max(8.0, min_hitbox * 0.35)))))
    sub_dt = dt / steps
    contacts = set()
    for _ in range(steps):
        for i in active:
            obj = objects[i]
            velocity = velocities.setdefault(i, [0.0, 0.0])
            if len(velocity) < 2: velocity.extend([0.0] * (2-len(velocity)))
            vx, vy = _number(velocity[0], 0.0), _number(velocity[1], 0.0)
            gravity = _number(obj.get("gravity"), 980.0)
            vy += gravity * sub_dt
            # Movimiento horizontal y resolución de hitboxes.
            obj["x"] = _number(obj.get("x"), 0.0) + vx * sub_dt
            landed = False
            for j, other in enumerate(objects):
                if i == j or not obj.get("collisions", True) or not other.get("collisions", True): continue
                a, b = _rect(obj), _rect(other)
                if _overlap(a, b):
                    if vx > 0: obj["x"] -= a[2] - b[0]
                    elif vx < 0: obj["x"] += b[2] - a[0]
                    vx = 0.0
                    contacts.add(tuple(sorted((i, j))))
            # Movimiento vertical con detección de cruce de plataforma.
            before = _rect(obj)
            prev_y = _number(obj.get("y"), 0.0)
            obj["y"] = prev_y + vy * sub_dt
            for j, other in enumerate(objects):
                if i == j or not obj.get("collisions", True) or not other.get("collisions", True): continue
                b = _rect(other); a = _rect(obj)
                if a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]:
                    if vy >= 0 and before[3] <= b[1] + 0.001:
                        obj["y"] -= a[3] - b[1]
                        vy = 0.0; landed = True
                        contacts.add(tuple(sorted((i, j))))
                    elif vy < 0 and before[1] >= b[3] - 0.001:
                        obj["y"] += b[3] - a[1]
                        vy = 0.0
                        contacts.add(tuple(sorted((i, j))))
            # El suelo del mundo también usa el borde inferior de la hitbox.
            a = _rect(obj)
            if a[3] >= ground_y:
                obj["y"] -= a[3] - ground_y
                if vy >= 0: landed = True
                vy = 0.0
            if landed: grounded.add(i)
            velocity[0], velocity[1] = vx, vy
    return contacts
