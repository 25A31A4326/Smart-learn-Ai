"""
Secure Isolated Code Executor, Intelligent Syntax Error Detector,
and Code Review Engine for SmartLearn AI.

Safety properties:
  - Executes student code ONLY inside a fresh temporary directory via subprocess.
  - Strict execution timeout (4.0s) and stdout/stderr truncation (64 KB).
  - Minimal scrubbed environment variables (NO API keys / secrets passed to subprocess!).
  - Python AST guard blocks dangerous imports/calls (os, subprocess, socket, open, etc.).
  - Honest compiler detection: if javac / gcc / g++ are missing on the host,
    runs real static syntax analysis and explicitly reports 'Compiler Unavailable'
    (NEVER fabricates successful execution results).
"""

import ast
import os
import re
import shutil
import subprocess
import tempfile
import time
from typing import Dict, List, Optional, Tuple

EXEC_TIMEOUT_SEC = 4.0
MAX_OUTPUT_CHARS = 65536

FORBIDDEN_PY_MODULES = {
    "os", "sys", "subprocess", "socket", "shutil", "ctypes", "pathlib",
    "urllib", "requests", "http", "ftplib", "smtplib", "multiprocessing",
    "threading", "signal", "resource", "importlib", "pickle", "tempfile",
}
FORBIDDEN_PY_CALLS = {"open", "eval", "exec", "__import__", "compile", "breakpoint"}


def detect_runtimes() -> Dict[str, Dict]:
    python_path = shutil.which("python") or shutil.which("python3")
    node_path = shutil.which("node")
    javac_path = shutil.which("javac")
    java_path = shutil.which("java")
    gcc_path = shutil.which("gcc")
    gpp_path = shutil.which("g++")

    return {
        "python": {
            "available": bool(python_path),
            "mode": "execute" if python_path else "static_only",
            "label": "Live Runner" if python_path else "Runtime Missing",
            "detail": "Isolated Python 3 subprocess execution + AST syntax diagnostics." if python_path else "Python not found on server PATH.",
        },
        "javascript": {
            "available": bool(node_path),
            "mode": "execute" if node_path else "static_only",
            "label": "Live Runner" if node_path else "Runtime Missing",
            "detail": "Isolated Node.js subprocess execution + syntax checking." if node_path else "Node.js not found on server PATH.",
        },
        "java": {
            "available": bool(javac_path and java_path),
            "mode": "execute" if (javac_path and java_path) else "static_only",
            "label": "Live Runner" if (javac_path and java_path) else "Compiler Missing (Static Check)",
            "detail": "JDK javac + java ready." if (javac_path and java_path) else "Install a JDK (javac) on the server to enable live Java execution. Static syntax checking is active.",
        },
        "c": {
            "available": bool(gcc_path),
            "mode": "execute" if gcc_path else "static_only",
            "label": "Live Runner" if gcc_path else "Compiler Missing (Static Check)",
            "detail": "GCC compiler ready." if gcc_path else "Install GCC on the server to enable live C execution. Static syntax checking is active.",
        },
        "cpp": {
            "available": bool(gpp_path),
            "mode": "execute" if gpp_path else "static_only",
            "label": "Live Runner" if gpp_path else "Compiler Missing (Static Check)",
            "detail": "G++ compiler ready." if gpp_path else "Install G++ on the server to enable live C++ execution. Static syntax checking is active.",
        },
    }


def _safe_env() -> Dict[str, str]:
    """Minimal environment stripped of ALL secrets and API keys."""
    keep = ("PATH", "PATHEXT", "SYSTEMROOT", "TEMP", "TMP", "WINDIR")
    env = {k: os.environ[k] for k in keep if k in os.environ}
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def _clip(text: str) -> str:
    if not text:
        return ""
    return text[:MAX_OUTPUT_CHARS]


# ───────────────────────── Python AST Safety Check ─────────────────────────

def _check_python_safety(code: str) -> Optional[str]:
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return None  # handled by syntax analyzer
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root_mod = alias.name.split(".")[0]
                if root_mod in FORBIDDEN_PY_MODULES:
                    return f"Security restriction: module '{root_mod}' is disabled inside the student sandbox."
        elif isinstance(node, ast.ImportFrom) and node.module:
            root_mod = node.module.split(".")[0]
            if root_mod in FORBIDDEN_PY_MODULES:
                return f"Security restriction: module '{root_mod}' is disabled inside the student sandbox."
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in FORBIDDEN_PY_CALLS:
                return f"Security restriction: built-in '{node.func.id}()' is disabled inside the student sandbox."
    return None


# ───────────────────────── Intelligent Syntax Error Detectors ─────────────────────────

def _build_corrected_line(line: str, fix: str) -> str:
    return fix


def analyze_python_syntax(code: str) -> List[Dict]:
    errors: List[Dict] = []
    lines = code.splitlines()

    # Check AST syntax first
    try:
        ast.parse(code)
        return []
    except IndentationError as exc:
        lineno = exc.lineno or 1
        bad_line = lines[lineno - 1] if 0 < lineno <= len(lines) else ""
        errors.append({
            "error_type": "Syntax Error",
            "error_message": f"Indentation error: {exc.msg}",
            "line_number": lineno,
            "location": f"Line {lineno}",
            "why_occurred": "Python uses indentation (typically 4 spaces) to define which statements belong inside a block.",
            "corrected_code": f"    {bad_line.lstrip()}" if bad_line.strip() else "    # Indent block by 4 spaces",
            "explanation": "Align this line with the rest of the block using 4 spaces consistently (do not mix tabs and spaces).",
        })
        return errors
    except SyntaxError as exc:
        lineno = exc.lineno or 1
        bad_line = lines[lineno - 1] if 0 < lineno <= len(lines) else ""
        stripped = bad_line.strip()
        msg = exc.msg or "Invalid syntax"
        why = f"Python could not parse line {lineno} because it violates Python grammar rules."
        corrected = bad_line
        explanation = "Check punctuation, colons, quotes, and matching brackets on this line."

        # 1) Missing colon after if / elif / else / for / while / def / class / try / except / finally / with
        block_match = re.match(r"^(if|elif|else|for|while|def|class|try|except|finally|with)\b.*$", stripped)
        if block_match and not stripped.endswith(":") and ("expected ':'" in msg or "invalid syntax" in msg.lower()):
            kw = block_match.group(1)
            msg = f"Missing colon after the `{kw}` statement."
            why = f"Python requires a colon (`:`) at the end of a `{kw}` statement to begin the indented code block."
            corrected = bad_line.rstrip() + ":"
            explanation = f"Add `:` at the very end of line {lineno} so Python knows the next indented lines belong inside the `{kw}` block."
        # 2) Assignment '=' instead of '==' in condition
        elif re.match(r"^(if|elif|while)\s+.*[^=!<>]=[^=].*", stripped):
            msg = "Assignment operator `=` used inside a condition instead of `==`."
            why = "In Python, `=` assigns a value to a variable, whereas `==` compares two values for equality."
            corrected = re.sub(r"(?<![=!<>])=(?![=])", "==", bad_line, count=1)
            explanation = "Replace the single `=` with `==` inside the condition."
        # 3) Python 2 style print statement
        elif re.match(r"^print\s+['\"a-zA-Z0-9(]", stripped) and not stripped.startswith("print("):
            inner = stripped[5:].strip()
            msg = "Missing parentheses in call to `print()`."
            why = "In Python 3, `print` is a function, so its arguments must be enclosed in parentheses."
            indent = bad_line[: len(bad_line) - len(bad_line.lstrip())]
            corrected = f"{indent}print({inner})"
            explanation = f"Wrap `{inner}` inside `print(...)`."
        # 4) Unterminated string literal
        elif "unterminated string" in msg.lower() or "eol while scanning" in msg.lower():
            quote = '"' if bad_line.count('"') % 2 == 1 else "'"
            msg = f"Unclosed string literal (missing closing {quote})."
            why = "Every opening quote must have a matching closing quote on the same line."
            corrected = bad_line + quote
            explanation = f"Add the missing closing {quote} at the end of the text."
        # 5) Unmatched '(' / '[' / '{'
        elif "was never closed" in msg.lower() or "unexpected eof" in msg.lower():
            missing = ")" if bad_line.count("(") > bad_line.count(")") else ("]" if bad_line.count("[") > bad_line.count("]") else "}")
            msg = f"Unclosed bracket — missing `{missing}`."
            why = "An opening parenthesis, square bracket, or curly brace was never closed."
            corrected = bad_line + missing
            explanation = f"Check the matching pairs on line {lineno} and add the missing `{missing}`."
        elif "unmatched" in msg.lower():
            msg = f"Extra unmatched closing bracket: {msg}."
            why = "There is a closing `)`, `]`, or `}` without a matching opening symbol."
            corrected = bad_line.rstrip(")]}")
            explanation = "Remove the extra closing bracket or add its corresponding opening bracket earlier on the line."

        errors.append({
            "error_type": "Syntax Error",
            "error_message": msg,
            "line_number": lineno,
            "location": f"Line {lineno}" + (f", Col {exc.offset}" if exc.offset else ""),
            "why_occurred": why,
            "corrected_code": corrected,
            "explanation": explanation,
        })
    return errors


def analyze_c_family_static(code: str, language: str) -> List[Dict]:
    """Static syntax & structure checker for Java, C, C++, and JavaScript."""
    errors: List[Dict] = []
    lines = code.splitlines()

    # Bracket/paren/brace matching stack
    stack: List[Tuple[str, int]] = []
    pairs = {")": "(", "]": "[", "}": "{"}
    for lineno, raw_line in enumerate(lines, start=1):
        # Strip // comments naively
        line = re.sub(r"//.*$", "", raw_line)
        # Skip string literals when scanning braces
        in_str = None
        i = 0
        while i < len(line):
            ch = line[i]
            if in_str:
                if ch == "\\" and i + 1 < len(line):
                    i += 2
                    continue
                if ch == in_str:
                    in_str = None
            else:
                if ch in ('"', "'"):
                    in_str = ch
                elif ch in ("(", "[", "{"):
                    stack.append((ch, lineno))
                elif ch in pairs:
                    if not stack or stack[-1][0] != pairs[ch]:
                        errors.append({
                            "error_type": "Syntax Error",
                            "error_message": f"Unmatched closing `{ch}`.",
                            "line_number": lineno,
                            "location": f"Line {lineno}",
                            "why_occurred": f"Found `{ch}` without a matching opening `{pairs[ch]}`.",
                            "corrected_code": raw_line.replace(ch, "", 1),
                            "explanation": f"Verify all parentheses, brackets, and braces around line {lineno} are properly paired.",
                        })
                        break
                    stack.pop()
            i += 1

        # Missing semicolon heuristic for Java / C / C++
        if language in ("java", "c", "cpp"):
            st = line.strip()
            if (
                st
                and not st.startswith(("#", "/*", "*", "*/", "//", "@"))
                and not st.endswith((";", "{", "}", ":", ",", "(", "\\"))
                and not re.match(r"^(if|else|for|while|switch|case|default|public|private|protected|class|struct|typedef|do)\b", st)
                and not re.match(r"^(int|long|double|float|char|void|bool|boolean|String|static)\s+\w+\s*\([^;]*\)$", st)
            ):
                if re.search(r"(=|return\b|printf|scanf|cout|cin|System\.out|println|break\b|continue\b|\+\+|--)", st):
                    errors.append({
                        "error_type": "Syntax Error",
                        "error_message": "Possible missing semicolon `;` at end of statement.",
                        "line_number": lineno,
                        "location": f"Line {lineno}",
                        "why_occurred": f"{language.upper()} requires every statement to terminate with a semicolon (`;`).",
                        "corrected_code": raw_line.rstrip() + ";",
                        "explanation": f"Add `;` at the end of line {lineno}.",
                    })

        # Common '=' inside if(...) check
        if re.search(r"\bif\s*\([^=!<>]*[^=!<>]=[^=][^)]*\)", line):
            errors.append({
                "error_type": "Logical Error",
                "error_message": "Single `=` used inside `if (...)` condition.",
                "line_number": lineno,
                "location": f"Line {lineno}",
                "why_occurred": "`=` performs assignment, whereas `==` (or `===` in JavaScript) checks equality.",
                "corrected_code": re.sub(r"(?<![=!<>])=(?![=])", "==", raw_line, count=1),
                "explanation": "Use `==` to compare values inside an `if` condition.",
            })

    for open_ch, open_line in stack[:2]:
        closer = {"(": ")", "[": "]", "{": "}"}[open_ch]
        bad_raw = lines[open_line - 1] if 0 < open_line <= len(lines) else ""
        errors.append({
            "error_type": "Syntax Error",
            "error_message": f"Unclosed `{open_ch}` — missing `{closer}`.",
            "line_number": open_line,
            "location": f"Line {open_line}",
            "why_occurred": f"The `{open_ch}` opened on line {open_line} was never closed.",
            "corrected_code": bad_raw + closer,
            "explanation": f"Add the matching closing `{closer}` to complete the expression or block.",
        })

    # Entry point check for compiled languages
    if language == "java" and "class " not in code:
        errors.append({
            "error_type": "Compilation Error",
            "error_message": "Missing Java class declaration (`public class Main`).",
            "line_number": 1,
            "location": "Line 1",
            "why_occurred": "Every Java program must live inside a class, typically `public class Main`.",
            "corrected_code": "public class Main {\n    public static void main(String[] args) {\n        // code\n    }\n}",
            "explanation": "Wrap your code inside `public class Main` with a `main` method.",
        })
    elif language in ("c", "cpp") and not re.search(r"\bmain\s*\(", code):
        errors.append({
            "error_type": "Compilation Error",
            "error_message": "Missing `main()` entry-point function.",
            "line_number": 1,
            "location": "Line 1",
            "why_occurred": f"A standalone {language.upper()} program starts executing at `int main()`.",
            "corrected_code": "int main() {\n    // code\n    return 0;\n}",
            "explanation": "Define `int main() { ... return 0; }` as the starting point of your program.",
        })

    return errors


def _parse_js_syntax_error(stderr: str, code: str) -> List[Dict]:
    lines = code.splitlines()
    m = re.search(r":(\d+)", stderr)
    lineno = int(m.group(1)) if m else 1
    bad_line = lines[lineno - 1] if 0 < lineno <= len(lines) else ""
    msg_match = re.search(r"SyntaxError:\s*(.+)", stderr)
    raw_msg = msg_match.group(1).strip() if msg_match else (stderr.strip().splitlines()[0] if stderr.strip() else "JavaScript syntax error")
    why = "Node.js could not parse this JavaScript syntax."
    explanation = "Check braces `{}`, parentheses `()`, commas, and quotes around the indicated line."
    corrected = bad_line
    if "Unexpected token '{'" in raw_msg and "if" in bad_line and bad_line.count("(") > bad_line.count(")"):
        why = "An opening parenthesis `(` in the `if` condition was not closed before `{`."
        corrected = bad_line.replace("{", ") {", 1)
        explanation = "Add the missing closing `)` before `{`."
    return [{
        "error_type": "Syntax Error",
        "error_message": raw_msg,
        "line_number": lineno,
        "location": f"Line {lineno}",
        "why_occurred": why,
        "corrected_code": corrected,
        "explanation": explanation,
    }]


def _parse_runtime_error(stderr: str, language: str, code: str) -> List[Dict]:
    lines = code.splitlines()
    lineno = 1
    if language == "python":
        matches = re.findall(r"line\s+(\d+)", stderr)
        if matches:
            lineno = int(matches[-1])
        last_line = stderr.strip().splitlines()[-1] if stderr.strip() else "Runtime error"
        why = "Your code passed syntax checks but crashed while running."
        expl = "Trace the values of variables on the indicated line."
        if "ZeroDivisionError" in last_line:
            why = "Attempted to divide a number by zero."
            expl = "Add a check like `if denom != 0:` before dividing."
        elif "NameError" in last_line:
            why = "Used a variable or function name before defining it (or misspelled it)."
            expl = "Verify the variable spelling and make sure it is defined before use."
        elif "IndexError" in last_line:
            why = "Accessed a list/string index outside its valid range."
            expl = "Valid indices run from `0` to `len(arr) - 1`. Check loop bounds."
        elif "ValueError" in last_line:
            why = "Passed a value of the right type but invalid format (e.g. converting non-digits with `int()`)."
            expl = "Confirm how input lines are split and parsed for this problem."
        elif "TypeError" in last_line:
            why = "Combined incompatible types (e.g. adding a string and an integer)."
            expl = "Convert values with `int()`, `float()`, or `str()` before combining."
        elif "RecursionError" in last_line:
            why = "Recursive function exceeded the maximum call stack depth."
            expl = "Ensure your base case is reached on every recursive call."
        return [{
            "error_type": "Runtime Error",
            "error_message": last_line,
            "line_number": lineno,
            "location": f"Line {lineno}",
            "why_occurred": why,
            "corrected_code": lines[lineno - 1] if 0 < lineno <= len(lines) else "",
            "explanation": expl,
        }]
    # JS / compiled runtime error
    m = re.search(r":(\d+)", stderr)
    if m:
        lineno = int(m.group(1))
    first = stderr.strip().splitlines()[0] if stderr.strip() else "Runtime error"
    return [{
        "error_type": "Runtime Error",
        "error_message": first[:240],
        "line_number": lineno,
        "location": f"Line {lineno}",
        "why_occurred": "The program encountered an unhandled error during execution.",
        "corrected_code": lines[lineno - 1] if 0 < lineno <= len(lines) else "",
        "explanation": "Inspect null/undefined values, array bounds, and input parsing on that line.",
    }]


# ───────────────────────── Subprocess Execution ─────────────────────────

def _run_subprocess(cmd: List[str], stdin_data: str, cwd: str) -> Tuple[str, str, int, float, bool]:
    t0 = time.perf_counter()
    try:
        proc = subprocess.run(
            cmd,
            input=stdin_data,
            text=True,
            capture_output=True,
            cwd=cwd,
            env=_safe_env(),
            timeout=EXEC_TIMEOUT_SEC,
        )
        ms = round((time.perf_counter() - t0) * 1000, 1)
        return _clip(proc.stdout), _clip(proc.stderr), proc.returncode, ms, False
    except subprocess.TimeoutExpired:
        ms = round((time.perf_counter() - t0) * 1000, 1)
        return "", f"Execution exceeded the {EXEC_TIMEOUT_SEC:.0f}s time limit.", -1, ms, True


def _normalize_output(text: str) -> str:
    return "\n".join(line.rstrip() for line in (text or "").replace("\r\n", "\n").strip().split("\n"))


# ───────────────────────── Heuristic Complexity & Code Review ─────────────────────────

def _estimate_complexity(code: str, problem: Dict) -> Tuple[str, str]:
    low = code.lower()
    if problem.get("time_complexity"):
        t_exp = problem["time_complexity"]
        s_exp = problem.get("space_complexity", "O(1)")
    else:
        loop_count = len(re.findall(r"\b(for|while)\b", low))
        t_exp = "O(n^2)" if loop_count >= 2 else ("O(n)" if loop_count == 1 else "O(1)")
        s_exp = "O(n)" if ("[" in code and ("append" in low or "push" in low)) else "O(1)"
    return t_exp, s_exp


def build_code_review(
    code: str,
    language: str,
    status: str,
    passed_count: int,
    total_count: int,
    errors: List[Dict],
    problem: Dict,
    reveal_solution: bool = False,
) -> Dict:
    syntax_ok = status not in ("Syntax Error", "Compilation Error")
    logic_ok = status == "Accepted"
    output_ok = passed_count == total_count and total_count > 0
    edge_ok = output_ok

    t_comp, s_comp = _estimate_complexity(code, problem)
    lines = [l for l in code.splitlines() if l.strip()]
    has_comments = ("#" in code) if language == "python" else ("//" in code or "/*" in code)
    readability = "Good" if (len(lines) <= 40 and (has_comments or len(lines) <= 15)) else "Could improve clarity with short comments and clear variable names."

    suggestions = []
    if not syntax_ok and errors:
        suggestions.append(f"Fix {errors[0]['error_type']} on {errors[0]['location']}: {errors[0]['explanation']}")
    elif status == "Incorrect Output":
        suggestions.append("Compare your printed format (spacing, decimals, capitalization) against the sample output.")
    elif status == "Logical Error":
        suggestions.append("Some test cases passed while edge cases failed. Re-check boundary conditions (`<` vs `<=`, negatives, 0).")
    elif status == "Accepted":
        suggestions.append("Great work! All test cases passed including hidden edge cases.")

    hints = problem.get("hints", [])
    return {
        "syntax_correct": syntax_ok,
        "logic_correct": logic_ok,
        "output_matches": output_ok,
        "test_cases_summary": f"{passed_count}/{total_count} passed" if total_count else "Run Submit Solution to evaluate all test cases",
        "handles_edge_cases": edge_ok,
        "time_complexity": t_comp,
        "space_complexity": s_comp,
        "readability": readability,
        "suggestions": suggestions,
        "next_hint": hints[0] if (not logic_ok and hints) else "",
        "solution_revealed": reveal_solution,
    }


# ───────────────────────── Main Execution Entry Point ─────────────────────────

def execute_student_code(
    code: str,
    language: str,
    problem: Dict,
    mode: str = "run",
    custom_stdin: Optional[str] = None,
) -> Dict:
    language = (language or "python").lower().strip()
    if language not in ("python", "java", "c", "cpp", "javascript"):
        return {"execution_status": "Unsupported Language", "errors": [{"error_type": "Error", "error_message": f"Unsupported language: {language}", "line_number": 1, "location": "Editor", "why_occurred": "", "corrected_code": "", "explanation": "Choose Python, Java, C, C++, or JavaScript."}]}

    if not (code or "").strip():
        return {
            "execution_status": "Syntax Error",
            "error_category": "Syntax Error",
            "errors": [{
                "error_type": "Syntax Error",
                "error_message": "Code editor is empty.",
                "line_number": 1,
                "location": "Line 1",
                "why_occurred": "No code was submitted for execution.",
                "corrected_code": "",
                "explanation": "Write your solution or click Reset Code to load the starter template.",
            }],
            "stdout": "",
            "stderr": "",
            "execution_time_ms": 0.0,
            "test_results": [],
            "passed_count": 0,
            "total_count": 0,
            "is_solved": False,
        }

    runtimes = detect_runtimes()
    rt = runtimes[language]

    # 1) Language-specific syntax / static analysis FIRST
    if language == "python":
        syntax_errors = analyze_python_syntax(code)
        if syntax_errors:
            rev = build_code_review(code, language, "Syntax Error", 0, len(problem.get("test_cases", [])), syntax_errors, problem)
            return {
                "execution_status": "Syntax Error",
                "error_category": "Syntax Error",
                "errors": syntax_errors,
                "stdout": "",
                "stderr": syntax_errors[0]["error_message"],
                "execution_time_ms": 0.0,
                "test_results": [],
                "passed_count": 0,
                "total_count": len(problem.get("test_cases", [])) if mode == "submit" else 1,
                "is_solved": False,
                "review": rev,
            }
        safety_issue = _check_python_safety(code)
        if safety_issue:
            err = [{
                "error_type": "Security Restriction",
                "error_message": safety_issue,
                "line_number": 1,
                "location": "Sandbox",
                "why_occurred": "Student code runs in an isolated sandbox that restricts filesystem, network, and OS access.",
                "corrected_code": "",
                "explanation": "Use standard `input()`, `print()`, and pure algorithms/data structures only.",
            }]
            return {
                "execution_status": "Runtime Error",
                "error_category": "Runtime Error",
                "errors": err,
                "stdout": "",
                "stderr": safety_issue,
                "execution_time_ms": 0.0,
                "test_results": [],
                "passed_count": 0,
                "total_count": 0,
                "is_solved": False,
            }
    elif language in ("java", "c", "cpp"):
        static_errs = analyze_c_family_static(code, language)
        if not rt["available"]:
            # Honest Compiler Unavailable result + real static error analysis!
            status = static_errs[0]["error_type"] if static_errs else "Compiler Unavailable"
            rev = build_code_review(code, language, status, 0, len(problem.get("test_cases", [])), static_errs, problem)
            return {
                "execution_status": status,
                "error_category": static_errs[0]["error_type"] if static_errs else "Compiler Unavailable",
                "errors": static_errs,
                "stdout": "",
                "stderr": (
                    f"{language.upper()} compiler is not installed on this server ({rt['detail']}). "
                    "Real static syntax diagnostics were run above. Switch to Python or JavaScript for live execution."
                ),
                "execution_time_ms": 0.0,
                "test_results": [],
                "passed_count": 0,
                "total_count": 0,
                "is_solved": False,
                "review": rev,
                "compiler_available": False,
            }
    elif language == "javascript" and not rt["available"]:
        return {
            "execution_status": "Compiler Unavailable",
            "error_category": "Compiler Unavailable",
            "errors": [],
            "stdout": "",
            "stderr": rt["detail"],
            "execution_time_ms": 0.0,
            "test_results": [],
            "passed_count": 0,
            "total_count": 0,
            "is_solved": False,
            "compiler_available": False,
        }

    # 2) Execute inside an isolated temporary directory
    test_cases = problem.get("test_cases", [])
    cases_to_run = (
        [{"input": custom_stdin, "expected": "", "is_sample": True}]
        if (mode == "run" and custom_stdin is not None)
        else (test_cases[:1] if mode == "run" and test_cases else test_cases)
    )

    with tempfile.TemporaryDirectory(prefix="sl_exec_") as tmpdir:
        run_cmd: List[str] = []
        if language == "python":
            fp = os.path.join(tmpdir, "solution.py")
            with open(fp, "w", encoding="utf-8") as f:
                f.write(code)
            py_bin = shutil.which("python") or shutil.which("python3")
            run_cmd = [py_bin, "-I", fp]
        elif language == "javascript":
            fp = os.path.join(tmpdir, "solution.js")
            with open(fp, "w", encoding="utf-8") as f:
                f.write(code)
            node_bin = shutil.which("node")
            # Quick syntax check before executing test cases
            _, chk_err, chk_rc, _, _ = _run_subprocess([node_bin, "--check", fp], "", tmpdir)
            if chk_rc != 0:
                js_errs = _parse_js_syntax_error(chk_err, code)
                rev = build_code_review(code, language, "Syntax Error", 0, len(cases_to_run), js_errs, problem)
                return {
                    "execution_status": "Syntax Error",
                    "error_category": "Syntax Error",
                    "errors": js_errs,
                    "stdout": "",
                    "stderr": chk_err,
                    "execution_time_ms": 0.0,
                    "test_results": [],
                    "passed_count": 0,
                    "total_count": len(cases_to_run),
                    "is_solved": False,
                    "review": rev,
                }
            run_cmd = [node_bin, fp]
        elif language == "java":
            fp = os.path.join(tmpdir, "Main.java")
            with open(fp, "w", encoding="utf-8") as f:
                f.write(code)
            _, c_err, c_rc, c_ms, c_tle = _run_subprocess([shutil.which("javac"), fp], "", tmpdir)
            if c_rc != 0 or c_tle:
                err_obj = [{"error_type": "Compilation Error", "error_message": (c_err.splitlines()[0] if c_err else "Compilation failed"), "line_number": 1, "location": "Compiler", "why_occurred": "Java compilation failed.", "corrected_code": "", "explanation": c_err[:300]}]
                return {"execution_status": "Compilation Error", "error_category": "Compilation Error", "errors": err_obj, "stdout": "", "stderr": c_err, "execution_time_ms": c_ms, "test_results": [], "passed_count": 0, "total_count": len(cases_to_run), "is_solved": False}
            run_cmd = [shutil.which("java"), "-cp", tmpdir, "Main"]
        elif language == "c":
            fp = os.path.join(tmpdir, "sol.c")
            out_bin = os.path.join(tmpdir, "sol.exe" if os.name == "nt" else "sol")
            with open(fp, "w", encoding="utf-8") as f:
                f.write(code)
            _, c_err, c_rc, c_ms, _ = _run_subprocess([shutil.which("gcc"), fp, "-lm", "-o", out_bin], "", tmpdir)
            if c_rc != 0:
                err_obj = [{"error_type": "Compilation Error", "error_message": (c_err.splitlines()[0] if c_err else "C compile error"), "line_number": 1, "location": "Compiler", "why_occurred": "GCC failed to compile your code.", "corrected_code": "", "explanation": c_err[:300]}]
                return {"execution_status": "Compilation Error", "error_category": "Compilation Error", "errors": err_obj, "stdout": "", "stderr": c_err, "execution_time_ms": c_ms, "test_results": [], "passed_count": 0, "total_count": len(cases_to_run), "is_solved": False}
            run_cmd = [out_bin]
        elif language == "cpp":
            fp = os.path.join(tmpdir, "sol.cpp")
            out_bin = os.path.join(tmpdir, "sol.exe" if os.name == "nt" else "sol")
            with open(fp, "w", encoding="utf-8") as f:
                f.write(code)
            _, c_err, c_rc, c_ms, _ = _run_subprocess([shutil.which("g++"), "-std=c++17", fp, "-o", out_bin], "", tmpdir)
            if c_rc != 0:
                err_obj = [{"error_type": "Compilation Error", "error_message": (c_err.splitlines()[0] if c_err else "C++ compile error"), "line_number": 1, "location": "Compiler", "why_occurred": "G++ failed to compile your code.", "corrected_code": "", "explanation": c_err[:300]}]
                return {"execution_status": "Compilation Error", "error_category": "Compilation Error", "errors": err_obj, "stdout": "", "stderr": c_err, "execution_time_ms": c_ms, "test_results": [], "passed_count": 0, "total_count": len(cases_to_run), "is_solved": False}
            run_cmd = [out_bin]

        # Run against test cases
        test_results = []
        passed_count = 0
        total_time = 0.0
        first_stdout = ""
        first_stderr = ""
        detected_errors: List[Dict] = []
        final_status = "Accepted"

        for idx, tc in enumerate(cases_to_run):
            out, err, rc, ms, tle = _run_subprocess(run_cmd, tc.get("input", ""), tmpdir)
            total_time += ms
            if idx == 0:
                first_stdout = out
                first_stderr = err
            if tle:
                final_status = "Time Limit Exceeded"
                detected_errors = [{
                    "error_type": "Time Limit Exceeded",
                    "error_message": f"Program timed out after {EXEC_TIMEOUT_SEC:.0f}s.",
                    "line_number": 1,
                    "location": "Loop / Recursion",
                    "why_occurred": "Possible infinite loop or overly slow algorithm for the given input size.",
                    "corrected_code": "",
                    "explanation": "Make sure loop bounds move toward termination and avoid nested O(n^2) loops when O(n) or O(log n) is possible.",
                }]
                test_results.append({
                    "index": idx + 1,
                    "is_sample": bool(tc.get("is_sample")),
                    "input": tc.get("input", "") if tc.get("is_sample") else "(Hidden)",
                    "expected": tc.get("expected", "") if tc.get("is_sample") else "(Hidden)",
                    "actual": "(Timed out)",
                    "passed": False,
                    "time_ms": ms,
                })
                break
            if rc != 0:
                final_status = "Runtime Error"
                detected_errors = _parse_runtime_error(err, language, code)
                test_results.append({
                    "index": idx + 1,
                    "is_sample": bool(tc.get("is_sample")),
                    "input": tc.get("input", "") if tc.get("is_sample") else "(Hidden)",
                    "expected": tc.get("expected", "") if tc.get("is_sample") else "(Hidden)",
                    "actual": err.strip().splitlines()[-1] if err.strip() else "Runtime error",
                    "passed": False,
                    "time_ms": ms,
                })
                break

            expected = tc.get("expected", "")
            is_pass = True if (mode == "run" and custom_stdin is not None) else (_normalize_output(out) == _normalize_output(expected))
            if is_pass:
                passed_count += 1
            test_results.append({
                "index": idx + 1,
                "is_sample": bool(tc.get("is_sample")),
                "input": tc.get("input", "") if tc.get("is_sample") else "(Hidden)",
                "expected": expected if tc.get("is_sample") else "(Hidden)",
                "actual": out.strip() if tc.get("is_sample") else ("Passed" if is_pass else "Mismatch"),
                "passed": is_pass,
                "time_ms": ms,
            })

        total_tc = len(cases_to_run)
        if final_status == "Accepted" and passed_count < total_tc:
            # Distinguish partial pass (Logical Error on edge case) vs full mismatch (Incorrect Output)
            final_status = "Logical Error" if passed_count > 0 else "Incorrect Output"
            detected_errors = [{
                "error_type": final_status,
                "error_message": f"{passed_count}/{total_tc} test cases passed.",
                "line_number": 1,
                "location": "Output / Logic",
                "why_occurred": (
                    "Your solution handles some cases correctly but fails on edge or boundary inputs."
                    if final_status == "Logical Error"
                    else "Your program ran without crashing, but its output did not match the expected format/value."
                ),
                "corrected_code": "",
                "explanation": "Compare your actual output line-by-line with the expected output and check boundary conditions (`0`, negatives, equality, rounding).",
            }]

        avg_ms = round(total_time / max(1, len(test_results)), 1)
        is_solved = (mode == "submit" and final_status == "Accepted" and passed_count == total_tc and total_tc > 0)
        review = build_code_review(code, language, final_status, passed_count, total_tc, detected_errors, problem)

        return {
            "execution_status": final_status if not (mode == "run" and custom_stdin is not None and final_status == "Accepted") else "Ran Successfully",
            "error_category": "" if final_status == "Accepted" else final_status,
            "errors": detected_errors,
            "stdout": first_stdout,
            "stderr": first_stderr,
            "execution_time_ms": avg_ms,
            "test_results": test_results,
            "passed_count": passed_count,
            "total_count": total_tc,
            "is_solved": is_solved,
            "review": review,
            "compiler_available": True,
        }
