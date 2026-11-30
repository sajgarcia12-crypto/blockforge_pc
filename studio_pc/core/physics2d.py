"""Física 2D de BlockForge: AABB, gravedad, fricción, rebote y substeps."""
import math


def _number(value, default):
    try:
        result=float(value)
    except (TypeError,ValueError):
        return default
    return result if math.isfinite(result) else default


def _size_xy(value, default=48.0):
    """Accept legacy scalar sizes and current [width, height] sizes."""
    if isinstance(value, (list, tuple)) and len(value) == 2:
        width = _number(value[0], default)
        height = _number(value[1], default)
    else:
        width = height = _number(value, default)
    return max(1.0, width), max(1.0, height)


def hitbox_rect(obj):
    x=_number(obj.get("x"),0.0);y=_number(obj.get("y"),0.0)
    size_x,size_y=_size_xy(obj.get("size"),48.0)
    if obj.get("hitbox_enabled",False):
        ox=_number(obj.get("hitbox_offset_x"),0.0);oy=_number(obj.get("hitbox_offset_y"),0.0)
        width=max(1.0,_number(obj.get("hitbox_width"),size_x));height=max(1.0,_number(obj.get("hitbox_height"),size_y))
    else:ox=oy=0.0;width=size_x;height=size_y
    return x+ox,y+oy,x+ox+width,y+oy+height


def _overlap(a,b):
    return a[0]<b[2] and a[2]>b[0] and a[1]<b[3] and a[3]>b[1]


def _apply_friction(v, coefficient, dt):
    coefficient=max(0.0,_number(coefficient,0.0))
    return v*math.exp(-coefficient*dt)


def step_physics(objects,velocities,grounded,dt,ground_y=600.0):
    """Avanza cuerpos dinámicos con substeps adaptativos y contactos AABB."""
    dt=max(0.0,min(_number(dt,0.0),0.04));ground_y=_number(ground_y,600.0)
    if not objects or dt<=0:return set()
    active=[i for i,o in enumerate(objects) if o.get("physics",True)]
    grounded.difference_update(active)
    # Estimate displacement including acceleration/gravity, not only the
    # current velocity. This reduces tunneling for bodies starting at rest.
    max_displacement=0.0
    min_extent=min((max(1.0,min(hitbox_rect(objects[i])[2]-hitbox_rect(objects[i])[0],hitbox_rect(objects[i])[3]-hitbox_rect(objects[i])[1])) for i in active),default=48.0)
    for i in active:
        obj=objects[i];vel=velocities.get(i,(0.0,0.0))
        vx=_number(vel[0] if len(vel)>0 else 0.0,0.0);vy=_number(vel[1] if len(vel)>1 else 0.0,0.0)
        ax=_number(obj.get("ax",0.0),0.0);ay=_number(obj.get("ay",0.0),0.0)
        if obj.get("gravity_enabled",True):ay+=max(0.0,_number(obj.get("gravity",980.0),980.0))
        displacement=max(math.hypot(vx,vy)*dt+0.5*math.hypot(ax,ay)*dt*dt,
                        abs(vx)*dt+0.5*abs(ax)*dt*dt,
                        abs(vy)*dt+0.5*abs(ay)*dt*dt)
        max_displacement=max(max_displacement,displacement)
    steps=max(1,min(128,int(math.ceil(max_displacement/max(2.0,min_extent*0.20)))))
    h=dt/steps;contacts=set()
    for _ in range(steps):
        for i in active:
            obj=objects[i];vel=velocities.setdefault(i,[0.0,0.0])
            if len(vel)<2:vel.extend([0.0]*(2-len(vel)))
            vx=_number(vel[0],0.0);vy=_number(vel[1],0.0)
            gravity=max(0.0,_number(obj.get("gravity",980.0),980.0)) if obj.get("gravity_enabled",True) else 0.0
            terminal=max(0.0,_number(obj.get("terminal_velocity",2400.0),2400.0))
            vy=min(terminal,vy+gravity*h)
            obj["x"]=_number(obj.get("x"),0.0)+vx*h
            omega=_number(obj.get("angular_velocity",0.0),0.0)
            # Resuelve lado a lado para conservar precisión con hitbox desplazada.
            for j,other in enumerate(objects):
                if i==j or not obj.get("collisions",True) or not other.get("collisions",True):continue
                a=hitbox_rect(obj);b=hitbox_rect(other)
                if _overlap(a,b):
                    if vx>0:obj["x"]-=a[2]-b[0]
                    elif vx<0:obj["x"]+=b[2]-a[0]
                    restitution=max(0.0,min(1.0,_number(obj.get("restitution",0.0),0.0)))
                    if abs(vx)>20:
                        omega+=(-1 if vx>0 else 1)*abs(vx)/max(1.0,min(_size_xy(obj.get("size"),48.0)))*0.9
                    vx=-vx*restitution if abs(vx)>30 and restitution>0 else 0.0
                    contacts.add(tuple(sorted((i,j))))
            before=hitbox_rect(obj);old_y=_number(obj.get("y"),0.0);obj["y"]=old_y+vy*h;landed=False
            for j,other in enumerate(objects):
                if i==j or not obj.get("collisions",True) or not other.get("collisions",True):continue
                b=hitbox_rect(other);a=hitbox_rect(obj)
                if a[0]<b[2] and a[2]>b[0] and a[1]<b[3] and a[3]>b[1]:
                    rest=max(0.0,min(1.0,_number(obj.get("restitution",0.0),0.0)))
                    if vy>=0 and before[3]<=b[1]+0.001:
                        obj["y"]-=a[3]-b[1];vy=-vy*rest if vy>40 and rest>0 else 0.0;landed=vy==0
                        contacts.add(tuple(sorted((i,j))))
                    elif vy<0 and before[1]>=b[3]-0.001:
                        obj["y"]+=b[3]-a[1];vy=-vy*rest if abs(vy)>40 and rest>0 else 0.0
                        contacts.add(tuple(sorted((i,j))))
            a=hitbox_rect(obj)
            if a[3]>=ground_y:
                obj["y"]-=a[3]-ground_y
                rest=max(0.0,min(1.0,_number(obj.get("restitution",0.0),0.0)))
                if vy>40 and rest>0:vy=-vy*rest
                else:vy=0.0;landed=True
            if landed:
                grounded.add(i)
                rect=hitbox_rect(obj);radius=max(1.0,min(rect[2]-rect[0],rect[3]-rect[1])/2.0)
                rolling_target=omega*radius
                rolling_gain=max(0.0,min(1.0,_number(obj.get("rolling_strength",0.7),0.7)))
                vx=vx*(1.0-rolling_gain)+rolling_target*rolling_gain
                omega=_apply_friction(omega,obj.get("rolling_friction",1.8),h)
                vx=_apply_friction(vx,obj.get("ground_friction",obj.get("friction",2.0)),h)
            else:
                vx=_apply_friction(vx,obj.get("air_drag",0.0),h)
                omega=_apply_friction(omega,obj.get("angular_drag",0.15),h)
            obj["rotation"]=_number(obj.get("rotation",0.0),0.0)+omega*h
            obj["angular_velocity"]=omega
            if abs(vx)<0.05:vx=0.0
            if abs(vy)<0.05:vy=0.0
            vel[0],vel[1]=vx,vy
    return contacts
