"""Calculator tool: a safe evaluator for arithmetic expressions (numbers, + - * / ** %, parentheses, math functions and constants)."""
import ast, math, operator

FUNCS = {k: getattr(math, k) for k in ('sqrt', 'exp', 'log', 'log10', 'log2', 'sin', 'cos', 'tan', 'asin', 'acos', 'atan', 'atan2', 'sinh',
                                       'cosh', 'tanh', 'degrees', 'radians', 'hypot', 'pow', 'floor', 'ceil', 'fabs')}
FUNCS.update(abs=abs, min=min, max=max, round=round, ln=math.log)
CONSTS = {'pi': math.pi, 'e': math.e}
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.Pow: operator.pow,
       ast.Mod: operator.mod, ast.FloorDiv: operator.floordiv, ast.USub: operator.neg, ast.UAdd: operator.pos}

SPEC = {'type': 'function', 'function': {
    'name': 'calculator',
    'description': 'Evaluate an arithmetic expression and return the number. Supports + - * / ** % and parentheses, the constants pi and e, and '
                   'the functions sqrt, exp, log (natural), ln, log10, log2, sin, cos, tan, asin, acos, atan, atan2, sinh, cosh, tanh, degrees, '
                   'radians, hypot, pow, abs, min, max, round, floor, ceil. Use ^ or ** for powers; scientific notation like 4.1e9 is accepted.',
    'parameters': {'type': 'object', 'properties': {'expression': {'type': 'string', 'description': 'the expression to evaluate'}},
                   'required': ['expression'], 'additionalProperties': False}}}


def _ev(n):
    if isinstance(n, ast.Expression):
        return _ev(n.body)
    if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
        return n.value
    if isinstance(n, ast.BinOp) and type(n.op) in OPS:
        a, b = _ev(n.left), _ev(n.right)
        if isinstance(n.op, ast.Pow) and abs(b) > 1000:
            raise ValueError('exponent too large')
        return OPS[type(n.op)](a, b)
    if isinstance(n, ast.UnaryOp) and type(n.op) in OPS:
        return OPS[type(n.op)](_ev(n.operand))
    if isinstance(n, ast.Name) and n.id in CONSTS:
        return CONSTS[n.id]
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in FUNCS and not n.keywords:
        return FUNCS[n.func.id](*[_ev(a) for a in n.args])
    raise ValueError(f'unsupported element: {ast.dump(n)[:60]}')


def evaluate(expr):
    if not isinstance(expr, str) or len(expr) > 2000:
        return {'error': 'expression must be a string of at most 2000 characters'}
    try:
        v = _ev(ast.parse(expr.replace('^', '**').replace('×', '*').replace('−', '-'), mode='eval'))
        v = float(v)
        if not math.isfinite(v):
            return {'error': 'result is not a finite number'}
        return {'result': v}
    except ZeroDivisionError:
        return {'error': 'division by zero'}
    except Exception as e:
        return {'error': f'{type(e).__name__}: {e}'[:200]}
