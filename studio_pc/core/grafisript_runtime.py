"""Grafisript PC experimental: fundamentals and small 2D-game API."""
import ast, operator, re, math
OPS={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv,ast.Mod:operator.mod,ast.Pow:operator.pow,ast.Eq:operator.eq,ast.NotEq:operator.ne,ast.Lt:operator.lt,ast.LtE:operator.le,ast.Gt:operator.gt,ast.GtE:operator.ge}
class GrafisriptError(Exception): pass
class _Return(Exception):
    def __init__(self,value):self.value=value
def eval_expr(text,variables):
    text=text.strip()
    if text.startswith('"') and text.endswith('"'):
        return re.sub(r'\{([A-Za-z_][\w]*)\}',lambda m:str(variables.get(m.group(1),m.group(0))),text[1:-1])
    text=re.sub(r'\b y \b',' and ',text);text=re.sub(r'\b o \b',' or ',text);text=re.sub(r'\b no \b',' not ',text)
    text=re.sub(r"\bverdadero\b","True",text,flags=re.I);text=re.sub(r"\bfalso\b","False",text,flags=re.I);text=re.sub(r"\bnada\b","None",text,flags=re.I)
    text=re.sub(r'\{([A-Za-z_][\w]*)\}',r'\1',text)
    try:node=ast.parse(text,mode="eval").body
    except SyntaxError:return text.strip().strip('"').strip("'")
    def ev(n):
        if isinstance(n,ast.Constant):return n.value
        if isinstance(n,ast.Name):return variables.get(n.id,n.id)
        if isinstance(n,ast.BinOp) and type(n.op) in OPS:return OPS[type(n.op)](ev(n.left),ev(n.right))
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.USub,ast.UAdd,ast.Not)):return -ev(n.operand) if isinstance(n.op,ast.USub) else ev(n.operand) if isinstance(n.op,ast.UAdd) else not ev(n.operand)
        if isinstance(n,ast.Compare):
            left=ev(n.left)
            for op,right in zip(n.ops,n.comparators):
                r=ev(right)
                if type(op) not in OPS or not OPS[type(op)](left,r):return False
                left=r
            return True
        if isinstance(n,ast.BoolOp):return all(ev(x) for x in n.values) if isinstance(n.op,ast.And) else any(ev(x) for x in n.values)
        if isinstance(n,ast.List):return [ev(x) for x in n.elts]
        if isinstance(n,ast.Dict):return {ev(k):ev(v) for k,v in zip(n.keys,n.values)}
        raise GrafisriptError("Expresión no permitida: "+ast.dump(n))
    return ev(node)
class Runtime:
    def __init__(self,input_provider=None,scene_objects=None,audio_player=None):
        self.input_provider=input_provider or (lambda prompt:"")
        self.audio_player=audio_player
        self.scene_objects=[dict(obj) for obj in (scene_objects or [])]
        self.variables={};self.constants=set();self.output=[];self.objects={};self.functions={};self.scene="Principal"
    def run(self,source,initial_variables=None):
        self.variables=dict(initial_variables or {});self.constants=set();self.output=[]
        self.objects={}
        for i,obj in enumerate(self.scene_objects):
            name=str(obj.get("name") or f"Objeto {i+1}").strip()
            if name in self.objects:raise GrafisriptError(f"Nombre de objeto duplicado en la escena: {name}")
            state=dict(obj);state["name"]=name
            self.objects[name]=state
        self.functions={};self.scene="Principal"
        lines=source.splitlines()
        # Register functions first; function bodies are skipped during top-level pass.
        i=0
        while i<len(lines):
            line=lines[i].strip()
            if line.startswith("Funcion ") and line.endswith(")"):
                nameargs=line[8:-1];name,args=nameargs.split("(",1);name=name.strip();params=[p.strip() for p in args.split(",") if p.strip()]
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
        old=self.variables.copy()
        for p,v in zip(params,args):self.variables[p]=v
        value=None
        try:
            try:
                self._block(body,0,len(body),depth+1)
            except _Return as ret:
                value=ret.value
        finally:
            # Restaurar siempre el ámbito de la función, incluso si falla.
            self.variables=old
        return value
    def _block(self,lines,start,end,depth,skip_functions=False):
        if depth>32:raise GrafisriptError("Límite de profundidad de bloques/llamadas.")
        i=start
        while i<end:
            raw=lines[i];line=raw.strip();ln=i+1
            if not line or line.startswith("#") or line.startswith("//"):i+=1;continue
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
            if line.startswith("Mostrar ") and not line.startswith("Mostrar posición de "):
                self.output.append(self._eval(line[8:],depth));i+=1;continue
            if line.startswith("Crear constante ") and "=" in line:
                name,expr=line[15:].split("=",1);name=name.strip()
                if name in self.variables:raise GrafisriptError(f"Línea {ln}: nombre ya definido: {name}")
                self.variables[name]=self._eval(expr,depth);self.constants.add(name);i+=1;continue
            if line.startswith("Crear variable ") and "=" in line:
                name,expr=line[14:].split("=",1);name=name.strip()
                if name not in self.variables:self.variables[name]=self._eval(expr,depth)
                i+=1;continue
            if line.startswith(("Crear numero ","Crear texto ","Crear booleano ","Crear lista ","Crear diccionario ")) and "=" in line:
                typ,rest=line.split(" ",2)[1:];name,expr=rest.split("=",1);name=name.strip();value=self._eval(expr,depth)
                expected={"numero":(int,float),"texto":(str,),"booleano":(bool,),"lista":(list,),"diccionario":(dict,)}[typ]
                if not isinstance(value,expected) or (typ=="numero" and isinstance(value,bool)):raise GrafisriptError(f"Línea {ln}: valor incompatible para tipo {typ}.")
                if name not in self.variables:self.variables[name]=value
                i+=1;continue
            if line.startswith("Cambiar ") and "=" in line:
                name,expr=line[8:].split("=",1);name=name.strip()
                if name in self.constants:raise GrafisriptError(f"Línea {ln}: no se puede cambiar la constante {name}.")
                if name not in self.variables:self.variables[name]=self._eval(expr,depth)
                i+=1;continue
            if line.startswith("Sumar ") and " a " in line:
                n,name=line[6:].split(" a ",1);name=name.strip()
                if name in self.constants:raise GrafisriptError(f"Línea {ln}: constante inmutable.")
                self.variables[name]=self.variables.get(name,0)+self._eval(n,depth);i+=1;continue
            if line.startswith("Restar ") and " a " in line:
                n,name=line[6:].split(" a ",1);name=name.strip()
                if name in self.constants:raise GrafisriptError(f"Línea {ln}: constante inmutable.")
                self.variables[name]=self.variables.get(name,0)-self._eval(n,depth);i+=1;continue
            if line.startswith("Preguntar ") and " y guardar en " in line:
                prompt,name=line[10:].split(" y guardar en ",1);self.variables[name.strip()]=self.input_provider(str(self._eval(prompt,depth)));i+=1;continue
            if line.startswith("Crear objeto ") or line.startswith("Crear jugador "):
                name=line.split(" ",2)[2].strip()
                if name in self.objects:raise GrafisriptError(f"Línea {ln}: objeto duplicado: {name}")
                self.objects[name]={"x":0.0,"y":0.0,"vx":0.0,"vy":0.0,"sprite":None,"visible":True};i+=1;continue
            if line.startswith("Velocidad de ") and " = " in line:
                target,expr=line[len("Velocidad de "):].split(" = ",1);parts=self._split_args(expr)
                if len(parts)!=2 or target.strip() not in self.objects:raise GrafisriptError(f"Línea {ln}: Velocidad requiere objeto y dos valores.")
                vx,vy=(self._eval(part,depth) for part in parts)
                if any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) for v in (vx,vy)):raise GrafisriptError(f"Línea {ln}: velocidad debe ser numérica y finita.")
                self.objects[target.strip()]["vx"]=vx;self.objects[target.strip()]["vy"]=vy;i+=1;continue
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
            if line.startswith("Cambiar escena a "):self.scene=str(self._eval(line.split("Cambiar escena a ",1)[1],depth));i+=1;continue
            if line.startswith("Si ") and line.endswith(" entonces"):
                stop=self._find(lines,i+1,end,("Fin_si",));elsepos=self._find_else(lines,i+1,stop)
                if self._eval(line[3:-8],depth):self._block(lines,i+1,elsepos,depth+1)
                elif elsepos<stop:self._block(lines,elsepos+1,stop,depth+1)
                i=stop+1;continue
            if line.startswith("Repetir ") and line.endswith(" veces"):
                stop=self._find(lines,i+1,end,("Fin_repetir",));count=int(self._eval(line[8:-6],depth))
                if count>10000:raise GrafisriptError(f"Línea {ln}: máximo 10000 repeticiones.")
                for _ in range(max(0,count)):self._block(lines,i+1,stop,depth+1)
                i=stop+1;continue
            if line.startswith("Mientras ") and line.endswith(" hacer"):
                stop=self._find(lines,i+1,end,("Fin_mientras",));guard=0
                while self._eval(line[9:-6],depth):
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
        parts=[];current="";depth=0;quoted=False
        for ch in text:
            if ch=='"':quoted=not quoted
            elif not quoted and ch in "([{" :depth+=1
            elif not quoted and ch in ")]}" :depth-=1
            if ch=="," and not quoted and depth==0:parts.append(current.strip());current=""
            else:current+=ch
        if current.strip():parts.append(current.strip())
        return parts
    @staticmethod
    def _find_else(lines,start,end):
        stack=[]
        for j in range(start,end):
            t=lines[j].strip()
            if t.startswith("Si ") and t.endswith(" entonces"):stack.append("Si")
            elif t.startswith("Repetir ") and t.endswith(" veces"):stack.append("Repetir")
            elif t.startswith("Mientras ") and t.endswith(" hacer"):stack.append("Mientras")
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
            elif t.startswith("Mientras ") and t.endswith(" hacer"):stack.append("Mientras")
            elif t.startswith("Funcion ") and t.endswith(")"):stack.append("Funcion")
            elif t in close:
                if stack:
                    if stack[-1]==close[t]:stack.pop()
                elif t in markers:return j
        raise GrafisriptError("Bloque sin cierre: "+", ".join(markers))
