"""Grafisript PC experimental: fundamentals and small 2D-game API."""
import ast, operator, re, math, os, copy
OPS={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv,ast.Mod:operator.mod,ast.Pow:operator.pow,ast.Eq:operator.eq,ast.NotEq:operator.ne,ast.Lt:operator.lt,ast.LtE:operator.le,ast.Gt:operator.gt,ast.GtE:operator.ge}
class GrafisriptError(Exception): pass
class _Return(Exception):
    def __init__(self,value):self.value=value

def _size_xy(value, default=32.0):
    """Normaliza tamaños antiguos escalares y tamaños actuales [ancho, alto]."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        width = height = float(value)
    elif isinstance(value, (list, tuple)) and len(value) == 2:
        width, height = value
        if any(isinstance(v, bool) or not isinstance(v, (int, float)) for v in (width, height)):
            raise GrafisriptError("El tamaño del objeto debe contener dos números.")
        width, height = float(width), float(height)
    else:
        width = height = float(default)
    if not all(math.isfinite(v) and 0 < v <= 8192 for v in (width, height)):
        raise GrafisriptError("El tamaño del objeto está fuera de rango.")
    return width, height
def _list_item_text(value):
    """Grafisript lists use text entries in both the Python and C++ runtimes."""
    if isinstance(value,bool):return "Verdadero" if value else "Falso"
    if isinstance(value,(list,tuple)):return ", ".join(_list_item_text(item) for item in value)
    if isinstance(value,dict):return ", ".join(f"{_list_item_text(k)}: {_list_item_text(v)}" for k,v in value.items())
    return str(value)

def _finite_tree(value):
    if isinstance(value,float):return math.isfinite(value)
    if isinstance(value,(list,tuple)):return all(_finite_tree(v) for v in value)
    if isinstance(value,dict):return all(_finite_tree(k) and _finite_tree(v) for k,v in value.items())
    return True

def eval_expr(text,variables):
    text=text.strip()
    if text.startswith('"') and text.endswith('"'):
        def replace_var(match):
            key=match.group(1)
            if key not in variables:raise GrafisriptError(f"Variable no definida en texto: {key}")
            return str(variables[key])
        return re.sub(r'\{([A-Za-z_][\w]*)\}',replace_var,text[1:-1])
    text=re.sub(r'\b y \b',' and ',text);text=re.sub(r'\b o \b',' or ',text);text=re.sub(r'\b no \b',' not ',text)
    text=re.sub(r"\bverdadero\b","True",text,flags=re.I);text=re.sub(r"\bfalso\b","False",text,flags=re.I);text=re.sub(r"\bnada\b","None",text,flags=re.I)
    text=re.sub(r'\{([A-Za-z_][\w]*)\}',r'\1',text)
    if re.fullmatch(r"#[0-9A-Fa-f]{6}",text):return text
    try:node=ast.parse(text,mode="eval").body
    except SyntaxError as exc:
        raise GrafisriptError(f"Expresión inválida: {text}") from exc
    def ev(n):
        if isinstance(n,ast.Constant):
            if isinstance(n.value,float) and not math.isfinite(n.value):raise GrafisriptError("Número no finito no permitido.")
            return n.value
        if isinstance(n,ast.Name):
            if n.id not in variables:raise GrafisriptError(f"Variable no definida: {n.id}")
            return variables[n.id]
        if isinstance(n,ast.BinOp) and type(n.op) in OPS:
            try:value=OPS[type(n.op)](ev(n.left),ev(n.right))
            except Exception as exc:raise GrafisriptError(f"Operación aritmética inválida: {exc}") from exc
            if isinstance(value,float) and not math.isfinite(value):raise GrafisriptError("La operación produjo un número no finito.")
            return value
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.USub,ast.UAdd,ast.Not)):return -ev(n.operand) if isinstance(n.op,ast.USub) else ev(n.operand) if isinstance(n.op,ast.UAdd) else not ev(n.operand)
        if isinstance(n,ast.Compare):
            left=ev(n.left)
            for op,right in zip(n.ops,n.comparators):
                r=ev(right)
                try:
                    if type(op) not in OPS or not OPS[type(op)](left,r):return False
                except Exception as exc:raise GrafisriptError(f"Comparación incompatible: {exc}") from exc
                left=r
            return True
        if isinstance(n,ast.BoolOp):return all(ev(x) for x in n.values) if isinstance(n.op,ast.And) else any(ev(x) for x in n.values)
        if isinstance(n,ast.List):return [_list_item_text(ev(x)) for x in n.elts]
        if isinstance(n,ast.Dict):return {ev(k):ev(v) for k,v in zip(n.keys,n.values)}
        raise GrafisriptError("Expresión no permitida: "+ast.dump(n))
    return ev(node)
class Runtime:
    def __init__(self,input_provider=None,scene_objects=None,audio_player=None,instruction_budget=100000,initial_scene="Principal"):
        self.input_provider=input_provider or (lambda prompt:"")
        self.audio_player=audio_player
        self.scene_objects=[dict(obj) for obj in (scene_objects or [])]
        self.project_root=os.getcwd();self.gravity=980.0;self.camera_target=None
        self.instruction_budget=max(100,int(instruction_budget));self._instruction_count=0
        self.initial_scene=str(initial_scene or "Principal")
        self.variables={};self.constants=set();self.variable_types={};self.output=[];self.objects={};self.functions={};self.scene=self.initial_scene;self.transition_request=None
    def run(self,source,initial_variables=None):
        self._instruction_count=0
        self.variables=dict(initial_variables or {});self.constants=set();self.variable_types={};self.output=[]
        for key,value in self.variables.items():
            if not _finite_tree(value):raise GrafisriptError(f"Variable inicial {key} contiene números no finitos.")
        self.objects={}
        for i,obj in enumerate(self.scene_objects):
            name=str(obj.get("name") or f"Objeto {i+1}").strip()
            if name in self.objects:raise GrafisriptError(f"Nombre de objeto duplicado en la escena: {name}")
            state=dict(obj);state["name"]=name
            state.setdefault("x",0.0);state.setdefault("y",0.0);state.setdefault("vx",0.0);state.setdefault("vy",0.0)
            state.setdefault("ax",0.0);state.setdefault("ay",0.0);state.setdefault("size",[32.0,32.0]);state.setdefault("color","#50A0F0")
            state.setdefault("visible",True);state.setdefault("physics",False);state.setdefault("collisions",True);state.setdefault("friction",0.0)
            state.setdefault("groups",[])
            if not isinstance(state["groups"],list):raise GrafisriptError(f"Los grupos del objeto {name} deben ser una lista.")
            for prop in ("x","y","vx","vy","ax","ay","friction","gravity","rotation","angular_velocity"):
                value=state.get(prop,0.0)
                if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(float(value)):
                    raise GrafisriptError(f"Propiedad {prop} inválida en objeto {name}: se requiere número finito.")
                state[prop]=float(value)
            _size_xy(state["size"])
            if not isinstance(state["visible"],bool) or not isinstance(state["physics"],bool) or not isinstance(state["collisions"],bool):
                raise GrafisriptError(f"Propiedades visibles/física/colisiones inválidas en {name}.")
            if any(not isinstance(group,str) for group in state["groups"]):
                raise GrafisriptError(f"Los grupos de {name} deben ser texto.")
            self.objects[name]=state
        self.functions={};self.scene=self.initial_scene;self.transition_request=None;self.gravity=980.0;self.camera_target=None
        lines=source.splitlines()
        # Register functions first; function bodies are skipped during top-level pass.
        i=0
        while i<len(lines):
            line=lines[i].strip()
            if line.startswith("Funcion ") and line.endswith(")"):
                nameargs=line[8:-1]
                if "(" not in nameargs:raise GrafisriptError(f"Línea {i+1}: definición de función inválida.")
                name,args=nameargs.split("(",1);name=name.strip();params=[p.strip() for p in args.split(",") if p.strip()]
                if not re.fullmatch(r"[A-Za-z_]\w*",name) or len(params)!=len(set(params)) or any(not re.fullmatch(r"[A-Za-z_]\w*",p) for p in params):raise GrafisriptError(f"Línea {i+1}: nombre o parámetros inválidos en función.")
                if name in self.functions:raise GrafisriptError(f"Línea {i+1}: función duplicada: {name}")
                end=self._find(lines,i+1,len(lines),("Fin_funcion",))
                self.functions[name]=(params,lines[i+1:end]);i=end+1
            else:i+=1
        try:self._block(lines,0,len(lines),0,skip_functions=True)
        except _Return:raise GrafisriptError("Retornar solo se permite dentro de una función.")
        return "\n".join(map(str,self.output))
    def _eval(self,text,depth):
        call=re.fullmatch(r"([A-Za-z_]\w*)\((.*)\)",text.strip())
        if call and call.group(1) in self.functions:
            args=[self._eval(x,depth) for x in self._split_args(call.group(2))]
            return self._call(call.group(1),args,depth)
        return eval_expr(text,self.variables)
    def _call(self,name,args,depth):
        if depth>32:raise GrafisriptError("Límite de llamadas de funciones.")
        if name not in self.functions:raise GrafisriptError("Función desconocida: "+name)
        params,body=self.functions[name]
        if len(args)!=len(params):raise GrafisriptError(f"{name}: se esperaban {len(params)} argumentos.")
        original=copy.deepcopy(self.variables)
        original_types=self.variable_types.copy()
        original_constants=self.constants.copy()
        for p,v in zip(params,args):self.variables[p]=v
        value=None
        try:
            try:
                self._block(body,0,len(body),depth+1)
            except _Return as ret:
                value=ret.value
        except Exception:
            self.variables=original
            self.variable_types=original_types
            self.constants=original_constants
            raise
        else:
            # Las variables globales existentes conservan sus cambios; los
            # parámetros y nombres locales no escapan del ámbito de función.
            for key in list(self.variables):
                if key not in original:self.variables.pop(key,None)
            for key in list(self.variable_types):
                if key not in original_types:self.variable_types.pop(key,None)
            # Constants declared inside a function are local and never escape.
            for key in list(self.constants):
                if key not in original_constants:
                    self.constants.discard(key)
                    if key not in original:self.variables.pop(key,None)
            for p in params:
                if p in original:self.variables[p]=original[p]
                else:self.variables.pop(p,None)
                if p in original_types:self.variable_types[p]=original_types[p]
                else:self.variable_types.pop(p,None)
        return value

    def _coerce_input(self,name,raw,line):
        typ=self.variable_types.get(name)
        if typ is None:return raw
        if typ=="texto":return str(raw)
        if typ=="numero":
            try:value=float(str(raw).strip())
            except (TypeError,ValueError) as exc:raise GrafisriptError(f"Línea {line}: entrada para {name} debe ser numérica.") from exc
            if not math.isfinite(value):raise GrafisriptError(f"Línea {line}: entrada numérica no finita.")
            return value
        if typ=="booleano":
            normalized=str(raw).strip().lower()
            if normalized in ("verdadero","true","1","si","sí"):return True
            if normalized in ("falso","false","0","no"):return False
            raise GrafisriptError(f"Línea {line}: entrada para {name} debe ser Verdadero o Falso.")
        if typ in ("lista","diccionario"):
            try:value=ast.literal_eval(str(raw))
            except (ValueError,SyntaxError) as exc:raise GrafisriptError(f"Línea {line}: entrada para {name} no es un literal válido.") from exc
            self._validate_assignment(name,value,line)
            return [_list_item_text(item) for item in value] if typ=="lista" else value
        return raw

    def _validate_assignment(self,name,value,line):
        if not _finite_tree(value):raise GrafisriptError(f"Línea {line}: el valor contiene números no finitos.")
        typ=self.variable_types.get(name)
        if not typ:return
        expected={"numero":(int,float),"texto":(str,),"booleano":(bool,),"lista":(list,),"diccionario":(dict,)}[typ]
        if not isinstance(value,expected) or (typ=="numero" and isinstance(value,bool)):
            raise GrafisriptError(f"Línea {line}: {name} conserva el tipo {typ}; valor incompatible.")
        if typ=="numero" and not math.isfinite(float(value)):
            raise GrafisriptError(f"Línea {line}: {name} requiere un número finito.")

    def has_function(self,name):
        return name in self.functions

    def call_function(self,name,*args):
        self._instruction_count=0
        if name not in self.functions:
            raise GrafisriptError("Función desconocida: "+name)
        return self._call(name,list(args),0)
    def _block(self,lines,start,end,depth,skip_functions=False):
        if depth>32:raise GrafisriptError("Límite de profundidad de bloques/llamadas.")
        i=start
        while i<end:
            raw=lines[i];line=raw.strip();ln=i+1
            if not line or line.startswith("#") or line.startswith("//"):i+=1;continue
            self._instruction_count+=1
            if self._instruction_count>self.instruction_budget:
                raise GrafisriptError(f"Línea {ln}: se superó el límite de {self.instruction_budget} instrucciones por ejecución.")
            if line.startswith("Funcion ") and line.endswith(")"):
                stop=self._find(lines,i+1,end,("Fin_funcion",));i=stop+1;continue
            if line.startswith("Reproducir sonido "):
                if not self.audio_player:raise GrafisriptError(f"Línea {ln}: reproductor de audio no disponible.")
                path=self._eval(line[len("Reproducir sonido "):],depth)
                try:self.audio_player(str(path))
                except Exception as exc:raise GrafisriptError(f"Línea {ln}: no se pudo reproducir: {exc}")
                i+=1;continue
            if line=="Detener sonido":
                if self.audio_player:self.audio_player(None)
                i+=1;continue
            if line.startswith("Poner_texto:"):
                text=line[len("Poner_texto:"):].strip()
                if text.startswith("(") and text.endswith(")"):text=text[1:-1].strip()
                self.output.append(self._eval(text,depth));i+=1;continue
            if line.startswith("Mostrar grupo "):
                group=str(self._eval(line[len("Mostrar grupo "):],depth))
                members=[name for name,obj in self.objects.items() if group in obj.get("groups",[])]
                self.output.append(", ".join(members));i+=1;continue
            if line.startswith("Mostrar ") and not line.startswith("Mostrar posición de "):
                self.output.append(self._eval(line[8:],depth));i+=1;continue
            if line.startswith("Crear constante ") and "=" in line:
                name,expr=line[15:].split("=",1);name=name.strip()
                if name in self.variables:raise GrafisriptError(f"Línea {ln}: nombre ya definido: {name}")
                value=self._eval(expr,depth)
                if isinstance(value,list):value=[_list_item_text(item) for item in value]
                self.variables[name]=value;self.constants.add(name);i+=1;continue
            if line.startswith("Crear variable ") and "=" in line:
                name,expr=line[14:].split("=",1);name=name.strip()
                if name not in self.variables:self.variables[name]=self._eval(expr,depth)
                i+=1;continue
            if line.startswith(("Crear numero ","Crear texto ","Crear booleano ","Crear lista ","Crear diccionario ")) and "=" in line:
                typ,rest=line.split(" ",2)[1:];name,expr=rest.split("=",1);name=name.strip();value=self._eval(expr,depth)
                expected={"numero":(int,float),"texto":(str,),"booleano":(bool,),"lista":(list,),"diccionario":(dict,)}[typ]
                if not isinstance(value,expected) or (typ=="numero" and isinstance(value,bool)):raise GrafisriptError(f"Línea {ln}: valor incompatible para tipo {typ}.")
                if name in self.variables:raise GrafisriptError(f"Línea {ln}: variable ya declarada: {name}")
                if typ=="numero" and not math.isfinite(float(value)):raise GrafisriptError(f"Línea {ln}: número debe ser finito.")
                if typ=="lista":value=[_list_item_text(item) for item in value]
                self.variables[name]=value;self.variable_types[name]=typ
                i+=1;continue
            if line.startswith("Cambiar ") and "=" in line:
                name,expr=line[8:].split("=",1);name=name.strip()
                if name in self.constants:raise GrafisriptError(f"Línea {ln}: no se puede cambiar la constante {name}.")
                value=self._eval(expr,depth)
                self._validate_assignment(name,value,ln)
                self.variables[name]=value
                i+=1;continue
            if line.startswith("Sumar ") and " a " in line:
                n,name=line[6:].split(" a ",1);name=name.strip()
                if name in self.constants:raise GrafisriptError(f"Línea {ln}: constante inmutable.")
                if name not in self.variables:raise GrafisriptError(f"Línea {ln}: variable no definida: {name}")
                value=self.variables[name]+self._eval(n,depth);self._validate_assignment(name,value,ln);self.variables[name]=value;i+=1;continue
            if line.startswith("Restar ") and " a " in line:
                n,name=line[6:].split(" a ",1);name=name.strip()
                if name in self.constants:raise GrafisriptError(f"Línea {ln}: constante inmutable.")
                if name not in self.variables:raise GrafisriptError(f"Línea {ln}: variable no definida: {name}")
                value=self.variables[name]-self._eval(n,depth);self._validate_assignment(name,value,ln);self.variables[name]=value;i+=1;continue
            if line.startswith("Preguntar ") and " y guardar en " in line:
                prompt,name=line[10:].split(" y guardar en ",1);name=name.strip()
                if name in self.constants:raise GrafisriptError(f"Línea {ln}: no se puede cambiar la constante {name}.")
                raw=self.input_provider(str(self._eval(prompt,depth)))
                self.variables[name]=self._coerce_input(name,raw,ln)
                i+=1;continue
            # API 2D en español, alineada con el runtime C++.
            if line.startswith("Crear escena "):
                self.scene=str(self._eval(line[len("Crear escena "):],depth));i+=1;continue
            if line.startswith("Posicion "):
                target,expr=line[len("Posicion "):].split("=",1);parts=self._split_args(expr)
                if len(parts)!=2 or target.strip() not in self.objects:raise GrafisriptError(f"Línea {ln}: Posicion requiere objeto y X, Y.")
                x,y=(float(self._eval(p,depth)) for p in parts)
                if not all(math.isfinite(v) for v in (x,y)):raise GrafisriptError(f"Línea {ln}: Posicion requiere coordenadas finitas.")
                self.objects[target.strip()]["x"],self.objects[target.strip()]["y"]=x,y;i+=1;continue
            if line.startswith("Tamaño "):
                target,expr=line[len("Tamaño "):].split("=",1);parts=self._split_args(expr)
                if len(parts)!=2 or target.strip() not in self.objects:raise GrafisriptError(f"Línea {ln}: Tamaño requiere objeto y ancho, alto.")
                w,h=(float(self._eval(p,depth)) for p in parts)
                if not all(math.isfinite(v) for v in (w,h)) or min(w,h)<=0 or max(w,h)>8192:raise GrafisriptError(f"Línea {ln}: tamaño fuera de rango.")
                self.objects[target.strip()]["size"]=[w,h];i+=1;continue
            if line.startswith("Color "):
                target,expr=line[len("Color "):].split("=",1);value=str(self._eval(expr,depth)).strip()
                if target.strip() not in self.objects or not re.fullmatch(r"#[0-9A-Fa-f]{6}",value):raise GrafisriptError(f"Línea {ln}: objeto o color #RRGGBB inválido.")
                self.objects[target.strip()]["color"]=value;i+=1;continue
            if line.startswith("Visible "):
                target,expr=line[len("Visible "):].split("=",1);value=self._eval(expr,depth)
                if target.strip() not in self.objects or not isinstance(value,bool):raise GrafisriptError(f"Línea {ln}: Visible requiere objeto y Verdadero/Falso.")
                self.objects[target.strip()]["visible"]=value;i+=1;continue
            if line.startswith("Sprite "):
                target,expr=line[len("Sprite "):].split("=",1)
                if target.strip() not in self.objects:raise GrafisriptError(f"Línea {ln}: objeto inexistente.")
                self.objects[target.strip()]["sprite"]=str(self._eval(expr,depth));i+=1;continue
            if line.startswith("Fisica "):
                target,expr=line[len("Fisica "):].split("=",1);value=self._eval(expr,depth)
                if target.strip() not in self.objects or not isinstance(value,bool):raise GrafisriptError(f"Línea {ln}: Fisica requiere objeto y Verdadero/Falso.")
                self.objects[target.strip()]["physics"]=value;i+=1;continue
            if line.startswith("Solido "):
                target,expr=line[len("Solido "):].split("=",1);value=self._eval(expr,depth)
                if target.strip() not in self.objects or not isinstance(value,bool):raise GrafisriptError(f"Línea {ln}: Solido requiere objeto y Verdadero/Falso.")
                self.objects[target.strip()]["collisions"]=value;i+=1;continue
            if line.startswith("Gravedad ="):
                value=float(self._eval(line.split("=",1)[1],depth))
                if not math.isfinite(value) or not 0<=value<=5000:raise GrafisriptError(f"Línea {ln}: gravedad fuera de rango.")
                self.gravity=value;i+=1;continue
            if line.startswith("Aceleracion "):
                target,expr=line[len("Aceleracion "):].split("=",1);parts=self._split_args(expr)
                if len(parts)!=2 or target.strip() not in self.objects:raise GrafisriptError(f"Línea {ln}: Aceleracion requiere objeto y X, Y.")
                ax,ay=(float(self._eval(p,depth)) for p in parts)
                if not all(math.isfinite(v) for v in (ax,ay)):raise GrafisriptError(f"Línea {ln}: aceleración debe ser finita.")
                self.objects[target.strip()]["ax"],self.objects[target.strip()]["ay"]=ax,ay
                self.objects[target.strip()]["physics"]=True;i+=1;continue
            if line.startswith("Friccion "):
                target,expr=line[len("Friccion "):].split("=",1);value=float(self._eval(expr,depth))
                if target.strip() not in self.objects or not math.isfinite(value) or not 0<=value<=10000:raise GrafisriptError(f"Línea {ln}: fricción u objeto inválido.")
                self.objects[target.strip()]["friction"]=value;i+=1;continue
            if line.startswith("Velocidad ") and " = " in line:
                target,expr=line[len("Velocidad "):].split(" = ",1);target=target.strip();target=target[3:].strip() if target.startswith("de ") else target;parts=self._split_args(expr)
                if len(parts)!=2 or target not in self.objects:raise GrafisriptError(f"Línea {ln}: Velocidad requiere objeto y X, Y.")
                vx,vy=(float(self._eval(p,depth)) for p in parts)
                if not math.isfinite(vx) or not math.isfinite(vy):raise GrafisriptError(f"Línea {ln}: velocidad debe contener números finitos.")
                self.objects[target]["vx"],self.objects[target]["vy"]=vx,vy
                self.objects[target]["physics"]=True;i+=1;continue
            if line.startswith("Actualizar fisica ="):
                dt=float(self._eval(line.split("=",1)[1],depth))
                if not math.isfinite(dt) or not 0<=dt<=10:raise GrafisriptError(f"Línea {ln}: intervalo de física fuera de rango.")
                remaining=dt
                while remaining>0:
                    step=min(remaining,1/60)
                    for obj in self.objects.values():
                        obj["on_ground"]=False
                        if not obj.get("physics") or not obj.get("visible"):continue
                        obj["vx"]+=obj.get("ax",0)*step;obj["vy"]+=(obj.get("ay",0)+getattr(self,"gravity",980.0))*step
                        drop=obj.get("friction",0)*step
                        if drop:obj["vx"]=0.0 if abs(obj["vx"])<=drop else obj["vx"]-math.copysign(drop,obj["vx"])
                        old_x,old_y=obj["x"],obj["y"]
                        obj["x"]+=obj["vx"]*step
                        size=obj.get("size",[32.0,32.0]);ow,oh=_size_xy(size)
                        if obj.get("collisions",True):
                            for other in self.objects.values():
                                if other is obj or not other.get("visible",True) or not other.get("collisions",True):continue
                                ox,oy=other.get("x",0),other.get("y",0);size=other.get("size",[32.0,32.0]);sw,sh=_size_xy(size)
                                overlap_y=obj["y"]<oy+sh and obj["y"]+oh>oy
                                if overlap_y and obj["vx"]>0 and old_x+ow<=ox and obj["x"]+ow>ox:obj["x"]=ox-ow;obj["vx"]=0
                                elif overlap_y and obj["vx"]<0 and old_x>=ox+sw and obj["x"]<ox+sw:obj["x"]=ox+sw;obj["vx"]=0
                        obj["y"]+=obj["vy"]*step
                        if obj.get("collisions",True):
                            for other in self.objects.values():
                                if other is obj or not other.get("visible",True) or not other.get("collisions",True):continue
                                ox,oy=other.get("x",0),other.get("y",0);sw,sh=_size_xy(other.get("size",[32.0,32.0]))
                                overlap_x=obj["x"]<ox+sw and obj["x"]+ow>ox
                                if overlap_x and obj["vy"]>0 and old_y+oh<=oy and obj["y"]+oh>=oy:obj["y"]=oy-oh;obj["vy"]=0;obj["on_ground"]=True
                                elif overlap_x and obj["vy"]<0 and old_y>=oy+sh and obj["y"]<=oy+sh:obj["y"]=oy+sh;obj["vy"]=0
                    remaining-=step
                i+=1;continue
            if line.startswith("Mover ") and " = " in line:
                target,direction=line[len("Mover "):].split("=",1);target=target.strip();direction=direction.strip()
                if target not in self.objects or direction not in ("Izquierda","Derecha","Quieto"):raise GrafisriptError(f"Línea {ln}: Mover acepta Izquierda, Derecha o Quieto.")
                self.objects[target]["vx"]={"Izquierda":-250.0,"Derecha":250.0,"Quieto":0.0}[direction]
                self.objects[target]["physics"]=True;i+=1;continue
            if line.startswith("Saltar "):
                target,sep,force=line[len("Saltar "):].partition("=");target=target.strip()
                if target not in self.objects:raise GrafisriptError(f"Línea {ln}: objeto inexistente.")
                impulse=float(self._eval(force,depth)) if sep else 420.0
                if not math.isfinite(impulse) or not 0<impulse<=5000:raise GrafisriptError(f"Línea {ln}: fuerza de salto fuera de rango.")
                obj=self.objects[target]
                obj["physics"]=True
                if obj.get("on_ground",False):obj["vy"]=-impulse;obj["on_ground"]=False
                i+=1;continue
            if line.startswith("Camara seguir "):
                target=line[len("Camara seguir "):].strip()
                if target not in self.objects:raise GrafisriptError(f"Línea {ln}: objeto de cámara inexistente.")
                self.camera_target=target;i+=1;continue
            if line.startswith("Usar modulo "):
                module=line[len("Usar modulo "):].strip()
                if module not in ("Matematicas","Archivos","Datos"):raise GrafisriptError(f"Línea {ln}: módulo no disponible: {module}")
                i+=1;continue
            if line.startswith("Crear lista ") and "=" in line:
                name,expr=line[len("Crear lista "):].split("=",1);value=self._eval(expr,depth)
                if not isinstance(value,list):raise GrafisriptError(f"Línea {ln}: se esperaba una lista.")
                self.variables[name.strip()]=[_list_item_text(item) for item in value];i+=1;continue
            if line.startswith("Añadir ") and " al grupo " in line:
                target,group=line[len("Añadir "):].split(" al grupo ",1);target=target.strip();group=str(self._eval(group,depth))
                if target not in self.objects:raise GrafisriptError(f"Línea {ln}: objeto inexistente: {target}")
                if not group:raise GrafisriptError(f"Línea {ln}: el grupo necesita un nombre.")
                groups=self.objects[target].setdefault("groups",[])
                if group not in groups:groups.append(group)
                i+=1;continue
            if line.startswith("Quitar ") and " del grupo " in line:
                target,group=line[len("Quitar "):].split(" del grupo ",1);target=target.strip();group=str(self._eval(group,depth))
                if target not in self.objects:raise GrafisriptError(f"Línea {ln}: objeto inexistente: {target}")
                groups=self.objects[target].setdefault("groups",[])
                if group in groups:groups.remove(group)
                i+=1;continue
            if line.startswith("Añadir ") and " a " in line:
                value,target=line[len("Añadir "):].split(" a ",1);target=target.strip()
                if target in self.constants:raise GrafisriptError(f"Línea {ln}: constante inmutable: {target}")
                if target not in self.variables or not isinstance(self.variables[target],list):raise GrafisriptError(f"Línea {ln}: destino no es una lista.")
                self.variables[target].append(_list_item_text(self._eval(value,depth)));i+=1;continue
            if line.startswith("Quitar ") and " de " in line:
                value,target=line[len("Quitar "):].split(" de ",1);target=target.strip()
                if target in self.constants:raise GrafisriptError(f"Línea {ln}: constante inmutable: {target}")
                if target not in self.variables or not isinstance(self.variables[target],list):raise GrafisriptError(f"Línea {ln}: destino no es una lista.")
                item=_list_item_text(self._eval(value,depth))
                if item in self.variables[target]:self.variables[target].remove(item)
                i+=1;continue
            if line.startswith("Crear carpeta "):
                import pathlib
                root=pathlib.Path(getattr(self,"project_root",".")).resolve();dest=(root/str(self._eval(line[len("Crear carpeta "):],depth))).resolve()
                if root not in dest.parents:raise GrafisriptError(f"Línea {ln}: ruta fuera del proyecto.")
                dest.mkdir(parents=True,exist_ok=True);i+=1;continue
            if line.startswith("Guardar "):
                import pathlib
                name,sep,filename=line[len("Guardar "):].partition(" en ")
                if not sep or name.strip() not in self.variables:raise GrafisriptError(f"Línea {ln}: usa Guardar Variable en archivo.")
                root=pathlib.Path(getattr(self,"project_root",".")).resolve();dest=(root/str(self._eval(filename,depth))).resolve()
                if root not in dest.parents:raise GrafisriptError(f"Línea {ln}: ruta fuera del proyecto.")
                dest.parent.mkdir(parents=True,exist_ok=True);dest.write_text(str(self.variables[name.strip()]),encoding="utf-8");i+=1;continue
            if line.startswith("Leer "):
                import pathlib
                filename,sep,name=line[len("Leer "):].partition(" y guardar en ")
                if not sep:raise GrafisriptError(f"Línea {ln}: usa Leer archivo y guardar en Variable.")
                root=pathlib.Path(getattr(self,"project_root",".")).resolve();dest=(root/str(self._eval(filename,depth))).resolve()
                if root not in dest.parents or not dest.is_file():raise GrafisriptError(f"Línea {ln}: archivo inválido o fuera del proyecto.")
                self.variables[name.strip()]=dest.read_text(encoding="utf-8");i+=1;continue
            if line.startswith("Crear objeto ") or line.startswith("Crear jugador "):
                name=line.split(" ",2)[2].strip()
                if name in self.objects:raise GrafisriptError(f"Línea {ln}: objeto duplicado: {name}")
                self.objects[name]={"name":name,"x":0.0,"y":0.0,"vx":0.0,"vy":0.0,"ax":0.0,"ay":0.0,"sprite":None,"visible":True,"size":[32.0,32.0],"color":"#50A0F0","physics":False,"collisions":True,"friction":0.0,"on_ground":False,"groups":[]};i+=1;continue
            if line.startswith("Velocidad de ") and " = " in line:
                target,expr=line[len("Velocidad de "):].split(" = ",1);parts=self._split_args(expr)
                if len(parts)!=2 or target.strip() not in self.objects:raise GrafisriptError(f"Línea {ln}: Velocidad requiere objeto y dos valores.")
                vx,vy=(self._eval(part,depth) for part in parts)
                if any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) for v in (vx,vy)):raise GrafisriptError(f"Línea {ln}: velocidad debe ser numérica y finita.")
                self.objects[target.strip()]["vx"]=vx;self.objects[target.strip()]["vy"]=vy
                self.objects[target.strip()]["physics"]=True;i+=1;continue
            if line.startswith("Mover ") and " a " in line:
                name,coords=line[6:].split(" a ",1);parts=[p.strip() for p in coords.split(",")]
                if len(parts)!=2 or name.strip() not in self.objects:raise GrafisriptError(f"Línea {ln}: Mover requiere objeto existente y X, Y.")
                x=self._eval(parts[0],depth);y=self._eval(parts[1],depth)
                if any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) for v in (x,y)):
                    raise GrafisriptError(f"Línea {ln}: las coordenadas X e Y deben ser números finitos.")
                self.objects[name.strip()]["x"]=x;self.objects[name.strip()]["y"]=y;i+=1;continue
            if line.startswith("Cambiar sprite de ") and " a " in line:
                name,sprite=line.split("Cambiar sprite de ",1)[1].split(" a ",1)
                if name.strip() not in self.objects:raise GrafisriptError(f"Línea {ln}: objeto inexistente.")
                self.objects[name.strip()]["sprite"]=self._eval(sprite,depth);i+=1;continue
            if line.startswith("Mostrar posición de "):
                name=line.split("Mostrar posición de ",1)[1].strip()
                if name not in self.objects:raise GrafisriptError(f"Línea {ln}: objeto inexistente.")
                obj=self.objects[name];self.output.append(f"{name}: ({obj['x']}, {obj['y']})");i+=1;continue
            if line.startswith("Transicion a "):
                target=str(self._eval(line[len("Transicion a "):],depth)).strip()
                if not target:raise GrafisriptError(f"Línea {ln}: destino de transición vacío.")
                self.transition_request={"scene":target,"fade_seconds":0.35}
                i+=1;continue
            if line.startswith("Cambiar escena a "):self.scene=str(self._eval(line.split("Cambiar escena a ",1)[1],depth));i+=1;continue
            if line.startswith("Si ") and line.endswith(" entonces"):
                stop=self._find(lines,i+1,end,("Fin_si",));elsepos=self._find_else(lines,i+1,stop)
                if self._eval(line[3:-8],depth):self._block(lines,i+1,elsepos,depth+1)
                elif elsepos<stop:self._block(lines,elsepos+1,stop,depth+1)
                i=stop+1;continue
            if line.startswith("Repetir ") and line.endswith(" veces"):
                stop=self._find(lines,i+1,end,("Fin_repetir",));raw_count=self._eval(line[8:-6],depth)
                if isinstance(raw_count,bool) or not isinstance(raw_count,(int,float)) or not math.isfinite(float(raw_count)) or int(raw_count)!=raw_count or raw_count<0 or raw_count>10000:raise GrafisriptError(f"Línea {ln}: repeticiones debe ser un entero entre 0 y 10000.")
                count=int(raw_count)
                for _ in range(count):self._block(lines,i+1,stop,depth+1)
                i=stop+1;continue
            if line.startswith("Mientras "):
                condition=line[len("Mientras "):]
                if condition.endswith(" hacer"):condition=condition[:-6].rstrip()
                stop=self._find(lines,i+1,end,("Fin_mientras",));guard=0
                while self._eval(condition,depth):
                    guard+=1
                    if guard>10000:raise GrafisriptError(f"Línea {ln}: límite de seguridad de bucle.")
                    self._block(lines,i+1,stop,depth+1)
                i=stop+1;continue
            call=re.match(r"([A-Za-z_][\w]*)\((.*)\)$",line)
            if call:
                name=call.group(1);args=[self._eval(x,depth) for x in self._split_args(call.group(2))]
                self._call(name,args,depth);i+=1;continue
            if line.startswith("Retornar"):raise _Return(self._eval(line[8:].strip(),depth) if line[8:].strip() else None)
            raise GrafisriptError(f"Línea {ln}: comando no reconocido: {line}")
        return i
    @staticmethod
    def _split_args(text):
        parts=[];current="";stack=[];quoted=False;escaped=False
        pairs={")":"(","]":"[","}":"{"}
        for ch in text:
            if quoted:
                if escaped:escaped=False
                elif ch=="\\":escaped=True
                elif ch=='"':quoted=False
            else:
                if ch=='"':quoted=True
                elif ch in "([{":stack.append(ch)
                elif ch in ")]}":
                    if not stack or stack[-1]!=pairs[ch]:
                        raise GrafisriptError("Paréntesis o delimitadores desbalanceados en argumentos.")
                    stack.pop()
            if ch=="," and not quoted and not stack:
                parts.append(current.strip());current=""
            else:current+=ch
        if quoted or stack:
            raise GrafisriptError("Texto entre comillas o delimitadores sin cerrar.")
        if current.strip():parts.append(current.strip())
        elif text.strip() and text.rstrip().endswith(","):
            raise GrafisriptError("Argumento vacío al final.")
        return parts
    @staticmethod
    def _find_else(lines,start,end):
        stack=[]
        for j in range(start,end):
            t=lines[j].strip()
            if t.startswith("Si ") and t.endswith(" entonces"):stack.append("Si")
            elif t.startswith("Repetir ") and t.endswith(" veces"):stack.append("Repetir")
            elif t.startswith("Mientras "):stack.append("Mientras")
            elif t in ("Fin_si","Fin_repetir","Fin_mientras") and stack:stack.pop()
            elif t=="Si_no" and not stack:return j
        return end
    @staticmethod
    def _find(lines,start,end,markers):
        close={"Fin_si":"Si","Fin_repetir":"Repetir","Fin_mientras":"Mientras","Fin_funcion":"Funcion"}
        stack=[]
        for j in range(start,end):
            t=lines[j].strip()
            if t.startswith("Si ") and t.endswith(" entonces"):stack.append("Si")
            elif t.startswith("Repetir ") and t.endswith(" veces"):stack.append("Repetir")
            elif t.startswith("Mientras "):stack.append("Mientras")
            elif t.startswith("Funcion ") and t.endswith(")"):stack.append("Funcion")
            elif t in close:
                if stack:
                    if stack[-1]==close[t]:stack.pop()
                elif t in markers:return j
        raise GrafisriptError("Bloque sin cierre: "+", ".join(markers))
