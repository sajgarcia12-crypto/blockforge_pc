"""Bridge between attached Grafisript programs and the live PC game scene."""
from pathlib import Path
from copy import deepcopy
import math

from .grafisript_runtime import Runtime, GrafisriptError


import re

def ensure_object_script(obj, scripts):
    """Create and persist a distinct Grafisript binding for an object if needed."""
    attached = obj.get("attached_script")
    if attached and attached in scripts:
        return attached
    base = "Objeto_" + re.sub(r"[^A-Za-z0-9_-]+", "_", str(obj.get("name", "Objeto"))).strip("_")
    base = base or "Objeto"
    name = base
    suffix = 2
    while name in scripts:
        name = base + "_" + str(suffix)
        suffix += 1
    scripts[name] = "# Script propio de " + str(obj.get("name", "Objeto")) + "\n# Escribe aquí el comportamiento. Actualizar(delta) se ejecuta cada frame.\n"
    obj["attached_script"] = name
    obj["script_enabled"] = True
    return name
class ScriptSceneHost:
    """Runs attached scripts once, then their Actualizar callback on every frame."""

    SYNC_PROPERTIES = (
        "x", "y", "vx", "vy", "ax", "ay", "sprite", "visible", "physics",
        "collisions", "gravity", "friction", "size", "color", "rotation",
        "angular_velocity", "gravity_enabled", "terminal_velocity", "restitution",
        "hitbox_enabled", "hitbox_offset_x", "hitbox_offset_y", "hitbox_width",
        "hitbox_height", "move_speed", "move_acceleration", "move_braking",
        "groups", "animation", "attached_script", "script_enabled", "is_player", "on_ground",
    )

    def __init__(self, scene_objects, scripts, audio_player=None, project_root=None, scene_name="Principal"):
        self.scene_objects = scene_objects
        self.scripts = scripts
        self.scene_name = str(scene_name or "Principal")
        self.audio_player = audio_player
        self.project_root = str(Path(project_root or Path.cwd()).resolve())
        self.runtimes = {}
        self.errors = []
        self.recovery_events = []

    @staticmethod
    def _repair_hint(error):
        message=str(error)
        if "Variable no definida" in message:
            return "Revisa el nombre o declara la variable antes de usarla."
        if "conserva el tipo" in message or "valor incompatible" in message:
            return "Asigna un valor del tipo declarado para esa variable."
        if "repeticiones debe ser un entero" in message:
            return "Usa un entero de 0 a 10000 en Repetir."
        if "Operación aritmética inválida" in message:
            return "Revisa división por cero, operadores y valores de entrada."
        if "no reconocido" in message:
            return "Comprueba la escritura del comando y consulta los comandos disponibles."
        if "no existe en el proyecto" in message:
            return "Vuelve a enlazar el script existente o crea el script que falta."
        return "Corrige el error indicado; el código no se reescribe automáticamente para evitar cambiar su intención."

    @property
    def recovery_summary(self):
        return f"{len(self.recovery_events)} incidente(s) recuperado(s); scripts defectuosos aislados y escena protegida."

    @property
    def requested_transition(self):
        for runtime in self.runtimes.values():
            request=getattr(runtime,"transition_request",None)
            if request:
                runtime.transition_request=None
                return dict(request)
        return None

    @property
    def requested_scene(self):
        for runtime in self.runtimes.values():
            if runtime.scene != self.scene_name:
                return runtime.scene
        return None

    def _sync_scene_to_runtime(self, runtime):
        for obj in self.scene_objects:
            name = str(obj.get("name", ""))
            state = runtime.objects.get(name)
            if state is None:
                runtime.objects[name] = dict(obj)
                continue
            for prop in self.SYNC_PROPERTIES:
                if prop in obj:
                    state[prop] = obj[prop]

    def _resolve_sprite_path(self, value):
        if value in (None, ""):
            return value
        path = Path(str(value))
        if path.is_absolute():
            return str(path)
        candidates = (
            Path(self.project_root) / "Recursos" / "Sprites" / path,
            Path(self.project_root) / path,
            Path(self.project_root) / "Recursos" / "Otros" / path,
        )
        for candidate in candidates:
            if candidate.is_file():
                return str(candidate.resolve())
        return str(path)

    def _sync_runtime_to_scene(self, runtime):
        by_name = {str(obj.get("name", "")): obj for obj in self.scene_objects}
        for name, state in runtime.objects.items():
            obj = by_name.get(name)
            if obj is None:
                obj = {
                    "name": name, "x": 0.0, "y": 0.0, "size": [32.0, 32.0],
                    "color": "#50A0F0", "visible": True, "physics": False,
                    "collisions": True,
                }
                self.scene_objects.append(obj)
                by_name[name] = obj
            for prop in self.SYNC_PROPERTIES:
                if prop in state:
                    value=state[prop]
                    if prop=="sprite":value=self._resolve_sprite_path(value)
                    obj[prop]=value
            if "gravity" not in state and obj.get("physics", False):
                obj["gravity"] = runtime.gravity

    @staticmethod
    def _invoke(runtime, function_name, delta=None):
        params = runtime.functions[function_name][0]
        if function_name == "Al_iniciar":
            if params:
                raise GrafisriptError("Al_iniciar no acepta parámetros.")
            return runtime.call_function(function_name)
        if len(params) == 0:
            return runtime.call_function(function_name)
        if len(params) == 1:
            return runtime.call_function(function_name, delta)
        raise GrafisriptError(f"{function_name} acepta cero parámetros o solo delta.")

    def start(self):
        """Initialize each distinct attached script exactly once."""
        attached = [
            obj.get("attached_script")
            for obj in self.scene_objects
            if obj.get("script_enabled", True) and obj.get("attached_script")
        ]
        names = dict.fromkeys(name for name in attached if name in self.scripts)
        missing = dict.fromkeys(name for name in attached if name not in self.scripts)
        for script_name in missing:
            for obj in self.scene_objects:
                if obj.get("attached_script") == script_name:
                    obj["script_enabled"] = False
            message = f"Script {script_name}: no existe en el proyecto."
            self.errors.append(message + " | Auto-recuperación: vínculo desactivado para evitar un error repetido.")
            self.recovery_events.append({"script":script_name,"error":"referencia ausente","action":"desactivar enlace","hint":self._repair_hint("no existe en el proyecto")})
        for script_name in names:
            scene_before = deepcopy(self.scene_objects)
            try:
                runtime = Runtime(
                    scene_objects=self.scene_objects,
                    audio_player=self.audio_player,
                    initial_scene=self.scene_name,
                )
                runtime.project_root = self.project_root
                runtime.run(self.scripts[script_name])
                if runtime.has_function("Actualizar") and len(runtime.functions["Actualizar"][0]) > 1:
                    raise GrafisriptError("Actualizar acepta cero parámetros o solo delta.")
                self.runtimes[script_name] = runtime
                if runtime.has_function("Al_iniciar"):
                    self._invoke(runtime, "Al_iniciar")
                self._sync_runtime_to_scene(runtime)
            except Exception as exc:
                self.runtimes.pop(script_name, None)
                self.scene_objects[:] = scene_before
                for obj in self.scene_objects:
                    if obj.get("attached_script") == script_name:
                        obj["script_enabled"] = False
                hint = self._repair_hint(exc)
                self.errors.append(f"Script {script_name}: {exc} | Auto-recuperación: se revirtió la escena y se desactivó el script fallido. Sugerencia: {hint}")
                self.recovery_events.append({"script":script_name,"error":str(exc),"action":"rollback scene + quarantine script","hint":hint})
        return list(self.errors)
    def update(self, delta, inputs=None, now=None):
        """Run frame callbacks and apply their object changes to the live scene."""
        inputs = dict(inputs or {})
        try:frame_delta=float(delta)
        except (TypeError,ValueError):frame_delta=0.0
        if not math.isfinite(frame_delta) or frame_delta<0:
            message="Delta inválido del motor; se sustituyó por 0 para proteger los scripts."
            self.errors.append(message)
            self.recovery_events.append({"script":"<motor>","error":str(delta),"action":"clamp delta to zero","hint":"El motor debe entregar Delta finito y no negativo."})
            frame_delta=0.0
        elif frame_delta>0.25:
            message="Delta de frame demasiado grande; se limitó a 0.25 s para evitar saltos."
            self.errors.append(message)
            self.recovery_events.append({"script":"<motor>","error":str(frame_delta),"action":"clamp delta to 0.25","hint":"Usa un paso de frame normal y subdivide la física si hace falta."})
            frame_delta=0.25
        safe_inputs={}
        for key,value in inputs.items():
            if isinstance(value,float) and not math.isfinite(value):
                self.errors.append(f"Entrada {key} no finita descartada.")
                self.recovery_events.append({"script":"<motor>","error":f"input {key}={value}","action":"discard invalid input","hint":"Comprueba el sensor o valor de entrada."})
            else:safe_inputs[key]=value
        inputs=safe_inputs
        safe_now=now
        if now is not None:
            try:safe_now=float(now)
            except (TypeError,ValueError):safe_now=None
            if safe_now is not None and not math.isfinite(safe_now):
                self.errors.append("Tiempo no finito descartado por el motor.")
                self.recovery_events.append({"script":"<motor>","error":str(now),"action":"discard time value","hint":"El reloj del motor debe entregar un tiempo finito."})
                safe_now=None
        for script_name, runtime in list(self.runtimes.items()):
            scene_before = deepcopy(self.scene_objects)
            runtime_before = deepcopy(runtime.variables)
            try:
                self._sync_scene_to_runtime(runtime)
                runtime.variables.update(inputs)
                runtime.variables["Delta"] = frame_delta
                if safe_now is not None:
                    runtime.variables["Tiempo"] = safe_now
                else:
                    runtime.variables.pop("Tiempo", None)
                if runtime.has_function("Actualizar"):
                    self._invoke(runtime, "Actualizar", frame_delta)
                self._sync_runtime_to_scene(runtime)
            except Exception as exc:
                self.scene_objects[:] = scene_before
                runtime.variables = runtime_before
                hint = self._repair_hint(exc)
                self.errors.append(f"Script {script_name}: {exc} | Auto-recuperación: se revirtió el último frame, se restauraron variables y se desactivó el script. Sugerencia: {hint}")
                self.recovery_events.append({"script":script_name,"error":str(exc),"action":"rollback frame + restore variables + quarantine script","hint":hint})
                self.runtimes.pop(script_name, None)
                for obj in self.scene_objects:
                    if obj.get("attached_script") == script_name:
                        obj["script_enabled"] = False
        return list(self.errors)
