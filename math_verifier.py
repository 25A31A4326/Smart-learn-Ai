"""
Safe Mathematical Calculation Verification Engine for SmartLearn AI.

Uses Python's AST + Decimal + math module (NO raw eval!) to accurately verify
arithmetic, percentages, averages, ratios, powers, roots, geometry, probability,
and series calculations — showing exact step-by-step verification and precision.
"""

import ast
import math
import operator
import re
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from typing import Dict, List, Optional, Tuple


_BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

_UNARY_OPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

_SAFE_FUNCS = {
    "sqrt": math.sqrt,
    "abs": abs,
    "round": round,
    "pow": pow,
    "floor": math.floor,
    "ceil": math.ceil,
    "log": math.log,
    "log10": math.log10,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "factorial": math.factorial,
    "comb": math.comb,
    "perm": math.perm,
}

_SAFE_CONSTS = {"pi": math.pi, "e": math.e}


def _eval_node(node, steps: List[str]) -> float:
    if isinstance(node, ast.Expression):
        return _eval_node(node.body, steps)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.Name) and node.id in _SAFE_CONSTS:
        val = _SAFE_CONSTS[node.id]
        steps.append(f"Constant `{node.id}` = {val:.6g}")
        return float(val)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
        operand = _eval_node(node.operand, steps)
        return float(_UNARY_OPS[type(node.op)](operand))
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
        left = _eval_node(node.left, steps)
        right = _eval_node(node.right, steps)
        if isinstance(node.op, ast.Div) and right == 0:
            raise ZeroDivisionError("Division by zero is undefined.")
        if isinstance(node.op, ast.Pow) and abs(right) > 1000:
            raise ValueError("Exponent is too large for safe verification.")
        res = float(_BIN_OPS[type(node.op)](left, right))
        sym = {
            ast.Add: "+",
            ast.Sub: "-",
            ast.Mult: "×",
            ast.Div: "÷",
            ast.FloorDiv: "//",
            ast.Mod: "%",
            ast.Pow: "^",
        }[type(node.op)]
        steps.append(f"{left:g} {sym} {right:g} = {res:.10g}")
        return res
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        fn_name = node.func.id
        if fn_name not in _SAFE_FUNCS:
            raise ValueError(f"Unsupported function `{fn_name}`.")
        args = [_eval_node(a, steps) for a in node.args]
        if fn_name in ("factorial", "comb", "perm"):
            int_args = [int(a) for a in args]
            res = float(_SAFE_FUNCS[fn_name](*int_args))
        else:
            res = float(_SAFE_FUNCS[fn_name](*args))
        steps.append(f"{fn_name}({', '.join(f'{a:g}' for a in args)}) = {res:.10g}")
        return res
    raise ValueError("Unsupported mathematical expression syntax.")


def _normalize_expr(expr: str) -> str:
    s = (expr or "").strip()
    s = s.replace("×", "*").replace("÷", "/").replace("^", "**")
    s = s.replace("−", "-")
    # Handle percentages like "18% of 900" -> "(18/100)*900"
    s = re.sub(r"(\d+(?:\.\d+)?)\s*%\s*of\s*(\d+(?:\.\d+)?)", r"(\1/100)*\2", s, flags=re.IGNORECASE)
    # Handle standalone "18%" -> "(18/100)"
    s = re.sub(r"(\d+(?:\.\d+)?)\s*%", r"(\1/100)", s)
    return s


def _round_decimal(val: float, precision: int) -> str:
    try:
        q = Decimal("1") if precision <= 0 else Decimal("1." + ("0" * precision))
        return str(Decimal(str(val)).quantize(q, rounding=ROUND_HALF_UP))
    except (InvalidOperation, ValueError):
        return f"{val:.{max(0, precision)}f}"


def verify_calculation(
    expression: str,
    student_result: Optional[str] = None,
    precision: int = 2,
    formula_label: str = "",
) -> Dict:
    """Verify a mathematical expression safely and compare against student's value if given."""
    norm = _normalize_expr(expression)
    if not norm:
        return {"ok": False, "error": "Please enter a mathematical expression to verify."}

    steps: List[str] = []
    try:
        tree = ast.parse(norm, mode="eval")
        exact = _eval_node(tree, steps)
    except ZeroDivisionError as exc:
        return {"ok": False, "expression": expression, "error": str(exc)}
    except Exception as exc:
        return {"ok": False, "expression": expression, "error": f"Could not parse expression: {exc}"}

    rounded_str = _round_decimal(exact, precision)
    rounding_note = ""
    if abs(exact - float(rounded_str)) > 1e-12:
        rounding_note = f"Exact floating-point result is {exact:.10g}, rounded to {precision} decimal places as {rounded_str}."

    result: Dict = {
        "ok": True,
        "expression": expression,
        "normalized_expression": norm,
        "formula": formula_label or norm,
        "exact_value": round(exact, 10),
        "rounded_value": rounded_str,
        "precision": precision,
        "rounding_note": rounding_note,
        "steps": steps or [f"{norm} = {exact:.10g}"],
    }

    if student_result is not None and str(student_result).strip() != "":
        try:
            s_val = float(str(student_result).strip().replace("%", "").replace(",", ""))
            tol = max(1e-6, 0.5 * (10 ** (-precision)))
            is_match = abs(s_val - exact) <= tol or abs(s_val - float(rounded_str)) <= 1e-9
            result["student_value"] = s_val
            result["is_correct"] = is_match
            if is_match:
                result["feedback"] = f"Verified! Your result ({s_val:g}) matches the exact calculation ({rounded_str})."
            else:
                diff = s_val - exact
                result["difference"] = round(diff, 6)
                result["feedback"] = (
                    f"Calculation mismatch: you entered {s_val:g}, but the verified result is {rounded_str} "
                    f"(difference of {diff:+.6g}). Check operator precedence, percentage conversion, or rounding."
                )
        except ValueError:
            result["is_correct"] = False
            result["feedback"] = f"Could not parse your result '{student_result}' as a number."

    return result
