"""Pequeño solucionador de física 2D AABB para el modo de prueba."""
import math


def _number(value, default):
    try:
        result = float(value)
    except (TypeError, ValueError):
        return default
    return result if math.isfinite(result) else default


def _rect(obj):
    x = _number(obj.get("x"), 0.0)
    y = _number(obj.get("y"), 0.0)
    size = max(1.0, _number(obj.get("size"), 48.0))
    return x, y, x + size, y + size


def step_physics(objects, velocities, grounded, dt, ground_y=600.0):
    """Avanza cuerpos dinámicos y devuelve pares de contacto.

    `velocities` es un dict {índice: [vx, vy]}; `grounded` es un set
    de índices. Los objetos con physics=False actúan como cuerpos estáticos.
    """
    dt = max(0.0, min(_number(dt, 0.0), 0.04))
    ground_y = _number(ground_y, 600.0)
    if not objects or dt == 0:
        return set()

    active = [i for i, obj in enumerate(objects) if obj.get("physics", True)]
    grounded.difference_update(active)
    max_speed = max(
        (max(abs(_number(v, 0.0)) for v in velocities.get(i, (0.0, 0.0))) for i in active),
        default=0.0,
    )
    max_size = min((max(1.0, _rect(objects[i])[2] - _rect(objects[i])[0]) for i in active), default=48.0)
    steps = max(1, min(8, int(math.ceil(max_speed * dt / max(8.0, max_size * 0.5)))))
    sub_dt = dt / steps
    contacts = set()

    for _ in range(steps):
        for i in active:
            obj = objects[i]
            velocity = velocities.setdefault(i, [0.0, 0.0])
            if len(velocity) < 2:
                velocity.extend([0.0] * (2 - len(velocity)))
            vx = _number(velocity[0], 0.0)
            vy = _number(velocity[1], 0.0)
            gravity = _number(obj.get("gravity"), 980.0)
            vy += gravity * sub_dt

            x, y, right, bottom = _rect(obj)
            obj["x"] = x + vx * sub_dt
            for j, other in enumerate(objects):
                if i == j or not obj.get("collisions", True) or not other.get("collisions", True):
                    continue
                ox, oy, oright, obottom = _rect(other)
                nx, ny, nright, nbottom = _rect(obj)
                if ny < obottom and nbottom > oy and nx < oright and nright > ox:
                    if vx > 0:
                        obj["x"] = ox - (nright - nx)
                    elif vx < 0:
                        obj["x"] = oright
                    vx = 0.0
                    contacts.add(tuple(sorted((i, j))))
            previous_y = _rect(obj)[1]
            previous_bottom = _rect(obj)[3]
            obj["y"] = previous_y + vy * sub_dt
            landed = False
            for j, other in enumerate(objects):
                if i == j or not obj.get("collisions", True) or not other.get("collisions", True):
                    continue
                ox, oy, oright, obottom = _rect(other)
                nx, ny, nright, nbottom = _rect(obj)
                if nx < oright and nright > ox and ny < obottom and nbottom > oy:
                    if vy >= 0 and previous_bottom <= oy + 0.001:
                        obj["y"] = oy - (nbottom - ny)
                        landed = True
                        vy = 0.0
                        contacts.add(tuple(sorted((i, j))))
                    elif vy < 0 and previous_y >= obottom - 0.001:
                        obj["y"] = obottom
                        vy = 0.0
                        contacts.add(tuple(sorted((i, j))))
            _, y, _, bottom = _rect(obj)
            if bottom >= ground_y:
                obj["y"] = ground_y - (bottom - y)
                if vy >= 0:
                    landed = True
                vy = 0.0
            if landed:
                grounded.add(i)
            velocity[0], velocity[1] = vx, vy
    return contacts
