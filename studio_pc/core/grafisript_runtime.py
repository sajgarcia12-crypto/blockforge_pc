"""Intérprete de la sintaxis base de El Grafisript. Expresiones evaluadas con AST limitado."""
import ast, operator, re

OPS={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv,ast.Mod:operator.mod,ast.Pow:operator.pow,
 ast.Eq:operator.eq,ast.NotEq:operator.ne,ast.Lt:operator.lt,ast.LtE:operator.le,ast.Gt:operator.gt,ast.GtE:operator.ge,ast.And:lambda a,b:a and b,ast.Or:lambda a,b:a or b}
class GrafisriptError(Exception): pass
def eval_expr(text,variables):
    text=text.strip()
    if text.startswith('"') and text.endswith('"'):
        raw=text[1:-1]
        return re.sub(r'\{([A-Za-z_][\w]*)\}',lambda m:str(variables.get(m.group(1),m.group(0))),raw)
    text=re.sub(r'\b y \b',' and ',text)
    text=re.sub(r'\b o \b',' or ',text)
    text=re.sub(r'\b no \b',' not ',text)
    text=re.sub(r'\{([A-Za-z_][\w]*)\}',r'\1',text)
    try: node=ast.parse(text,mode="eval").body
    except Exception: return text.strip().strip('"').strip("'")
    def ev(n):
        if isinstance(n,ast.Constant): return n.value
        if isinstance(n,ast.Name): return variables.get(n.id,n.id)
        if isinstance(n,ast.BinOp) and type(n.op) in OPS: return OPS[type(n.op)](ev(n.left),ev(n.right))
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.USub,ast.UAdd,ast.Not)): return (-ev(n.operand) if isinstance(n.op,ast.USub) else ev(n.operand) if isinstance(n.op,ast.UAdd) else not ev(n.operand))
        if isinstance(n,ast.Compare):
            left=ev(n.left)
            for op,right in zip(n.ops,n.comparators):
                if type(op) not in OPS or not OPS[type(op)](left,ev(right)): return False
                left=ev(right)
            return True
        if isinstance(n,ast.BoolOp):
            vals=[ev(x) for x in n.values]
            return all(vals) if isinstance(n.op,ast.And) else any(vals) if isinstance(n.op,ast.Or) else False
        if isinstance(n,ast.List): return [ev(x) for x in n.elts]
        raise GrafisriptError("Expresión no permitida: "+ast.dump(n))
    return ev(node)
class Runtime:
    def __init__(self): self.variables={}; self.output=[]
    def run(self,source):
        self.variables={};self.output=[];lines=source.splitlines();self._block(lines,0,len(lines),0);return "\n".join(map(str,self.output))
    def _block(self,lines,start,end,depth):
        if depth>32: raise GrafisriptError("Demasiados niveles de bloques.")
        i=start
        while i<end:
            raw=lines[i];line=raw.strip();ln=i+1
            if not line or line.startswith("#"): i+=1;continue
            if line.startswith("Mostrar "):
                val=eval_expr(line[8:].strip(),self.variables);self.output.append(val);i+=1;continue
            if line.startswith("Crear variable ") and "=" in line:
                name,expr=line[14:].split("=",1);self.variables[name.strip()]=eval_expr(expr.strip(),self.variables);i+=1;continue
            if line.startswith("Cambiar ") and "=" in line:
                name,expr=line[8:].split("=",1);self.variables[name.strip()]=eval_expr(expr.strip(),self.variables);i+=1;continue
            if line.startswith("Sumar ") and " a " in line:
                n,name=line[6:].split(" a ",1);self.variables[name.strip()]=self.variables.get(name.strip(),0)+eval_expr(n,self.variables);i+=1;continue
            if line.startswith("Restar ") and " a " in line:
                n,name=line[6:].split(" a ",1);self.variables[name.strip()]=self.variables.get(name.strip(),0)-eval_expr(n,self.variables);i+=1;continue
            if line.startswith("Si ") and line.endswith(" entonces"):
                stop=self._find(lines,i+1,end,("Fin_si",));elsepos=self._find_else(lines,i+1,stop)
                cond=eval_expr(line[3:-8].strip(),self.variables)
                if cond:self._block(lines,i+1,elsepos,depth+1)
                elif elsepos<stop:self._block(lines,elsepos+1,stop,depth+1)
                i=stop+1;continue
            if line.startswith("Repetir ") and line.endswith(" veces"):
                stop=self._find(lines,i+1,end,("Fin_repetir",));count=int(eval_expr(line[8:-6].strip(),self.variables))
                if count>10000:raise GrafisriptError(f"Línea {ln}: límite de 10000 repeticiones.")
                for _ in range(max(0,count)):self._block(lines,i+1,stop,depth+1)
                i=stop+1;continue
            if line.startswith("Mientras ") and line.endswith(" hacer"):
                stop=self._find(lines,i+1,end,("Fin_mientras",));guard=0
                while eval_expr(line[9:-6].strip(),self.variables):
                    guard+=1
                    if guard>10000:raise GrafisriptError(f"Línea {ln}: límite de seguridad de bucle.")
                    self._block(lines,i+1,stop,depth+1)
                i=stop+1;continue
            if line.startswith("Poner_texto:"):self.output.append(eval_expr(line[12:].strip(),self.variables));i+=1;continue
            if line.startswith(("Fin_si","Si_no","Fin_repetir","Fin_mientras")):return i
            raise GrafisriptError(f"Línea {ln}: instrucción desconocida: {line}")
        return i
    @staticmethod
    def _find_else(lines,start,end):
        stack=[]
        for j in range(start,end):
            t=lines[j].strip()
            if t.startswith("Si ") and t.endswith(" entonces"): stack.append("Si")
            elif t.startswith("Repetir ") and t.endswith(" veces"): stack.append("Repetir")
            elif t.startswith("Mientras ") and t.endswith(" hacer"): stack.append("Mientras")
            elif t in ("Fin_si","Fin_repetir","Fin_mientras") and stack: stack.pop()
            elif t=="Si_no" and not stack: return j
        return end
    @staticmethod
    def _find(lines,start,end,markers):
        close={"Fin_si":"Si","Fin_repetir":"Repetir","Fin_mientras":"Mientras"}
        stack=[]
        for j in range(start,end):
            t=lines[j].strip()
            if t.startswith("Si ") and t.endswith(" entonces"): stack.append("Si")
            elif t.startswith("Repetir ") and t.endswith(" veces"): stack.append("Repetir")
            elif t.startswith("Mientras ") and t.endswith(" hacer"): stack.append("Mientras")
            elif t in close:
                if stack:
                    if stack[-1]==close[t]: stack.pop()
                elif t in markers: return j
        raise GrafisriptError("Bloque sin cierre: "+", ".join(markers))
