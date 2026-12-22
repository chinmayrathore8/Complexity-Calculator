import ast
import re
import time
from dataclasses import dataclass, field

from app.schemas import (
    SUPPORTED_LANGUAGES,
    DetectedPattern,
    DeterministicAnalysisResponse,
)

# Complexity rank ordering for taking the dominant term
_RANK_ORDER: list[str] = [
    "O(1)",
    "O(log n)",
    "O(n)",
    "O(n log n)",
    "O(n²)",
    "O(n² log n)",
    "O(n³)",
    "O(n⁴)",
    "O(2ⁿ)",
    "O(n!)",
]


def _poly_label(degree: int, has_log: bool = False) -> str:
    if degree <= 0:
        return "O(log n)" if has_log else "O(1)"
    if degree == 1:
        return "O(n log n)" if has_log else "O(n)"
    superscripts = {2: "²", 3: "³", 4: "⁴", 5: "⁵", 6: "⁶"}
    sup = superscripts.get(degree, f"^{degree}")
    return f"O(n{sup} log n)" if has_log else f"O(n{sup})"


def _complexity_rank(label: str) -> int:
    if label in _RANK_ORDER:
        return _RANK_ORDER.index(label)
    if "n!" in label:
        return 100
    if "2ⁿ" in label:
        return 90
    return 50


def _max_complexity(a: str, b: str) -> str:
    return a if _complexity_rank(a) >= _complexity_rank(b) else b


@dataclass
class _AnalysisState:
    max_linear_depth: int = 0
    max_log_depth: int = 0
    has_sort: bool = False
    sort_depth: int = 0
    has_linear_recursion: bool = False
    has_branching_recursion: bool = False
    has_log_recursion: bool = False
    has_alloc_in_loop: bool = False
    has_dynamic_alloc: bool = False
    has_hash_structure: bool = False
    has_recursion: bool = False
    patterns: list[DetectedPattern] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def add_pattern(self, name: str, detail: str, impact: str) -> None:
        if not any(p.name == name and p.detail == detail for p in self.patterns):
            self.patterns.append(DetectedPattern(name=name, detail=detail, impact=impact))


def _is_log_update_ast(node: ast.AST) -> bool:
    """Detect loop variable updates like i //= 2, i *= 2, i >>= 1, i <<= 1, i /= 2."""
    for child in ast.walk(node):
        if isinstance(child, ast.AugAssign) and isinstance(
            child.op, (ast.FloorDiv, ast.Div, ast.Mult, ast.RShift, ast.LShift)
        ):
            if isinstance(child.value, ast.Constant) and isinstance(child.value.value, (int, float)):
                if child.value.value >= 2 or (isinstance(child.op, (ast.RShift, ast.LShift)) and child.value.value >= 1):
                    return True
        if isinstance(child, ast.Assign) and isinstance(child.value, ast.BinOp):
            if isinstance(child.value.op, (ast.FloorDiv, ast.Div, ast.Mult, ast.RShift, ast.LShift)):
                return True
    return False


def _is_binary_search_while(node: ast.While) -> bool:
    """Heuristic for binary search style loops: while lo <= hi: mid = (lo + hi) // 2."""
    test_src = ast.unparse(node.test) if hasattr(ast, "unparse") else ""
    if any(k in test_src.lower() for k in ("low", "left", "lo", "start")) and any(
        k in test_src.lower() for k in ("high", "right", "hi", "end")
    ):
        for child in ast.walk(node):
            if isinstance(child, ast.BinOp) and isinstance(child.op, (ast.FloorDiv, ast.RShift)):
                return True
    return False


def _analyze_python_ast(code: str) -> tuple[_AnalysisState, bool, str | None]:
    state = _AnalysisState()
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        line_info = f" on line {exc.lineno}" if exc.lineno else ""
        return state, False, f"Syntax error{line_info}: {exc.msg}"

    class Visitor(ast.NodeVisitor):
        def __init__(self) -> None:
            self.linear_depth = 0
            self.log_depth = 0
            self.current_fn: str | None = None
            self.fn_self_calls: dict[str, list[ast.Call]] = {}

        def _record_depth(self) -> None:
            if self.linear_depth > state.max_linear_depth:
                state.max_linear_depth = self.linear_depth
            if self.log_depth > state.max_log_depth:
                state.max_log_depth = self.log_depth

        def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
            prev = self.current_fn
            self.current_fn = node.name
            self.fn_self_calls[node.name] = []
            self.generic_visit(node)

            calls = self.fn_self_calls.get(node.name, [])
            if calls:
                state.has_recursion = True
                if len(calls) >= 2:
                    # Check if arguments are halved (divide & conquer like merge sort)
                    fn_src = ast.unparse(node) if hasattr(ast, "unparse") else ""
                    if "// 2" in fn_src or ">> 1" in fn_src or "/ 2" in fn_src:
                        state.has_log_recursion = True
                        state.add_pattern(
                            "Divide & Conquer Recursion",
                            f"Function `{node.name}` makes {len(calls)} recursive calls with input halving.",
                            "O(n log n) typical",
                        )
                    else:
                        state.has_branching_recursion = True
                        state.add_pattern(
                            "Branching Recursion",
                            f"Function `{node.name}` calls itself {len(calls)} times.",
                            "O(2ⁿ)",
                        )
                else:
                    call_src = ast.unparse(calls[0]) if hasattr(ast, "unparse") else ""
                    if "// 2" in call_src or ">> 1" in call_src or "/ 2" in call_src:
                        state.has_log_recursion = True
                        state.add_pattern(
                            "Logarithmic Recursion",
                            f"Function `{node.name}` recurses on a halved input.",
                            "O(log n)",
                        )
                    else:
                        state.has_linear_recursion = True
                        state.add_pattern(
                            "Recursion",
                            f"Function `{node.name}` calls itself recursively.",
                            "O(n) stack depth",
                        )
            self.current_fn = prev

        visit_AsyncFunctionDef = visit_FunctionDef

        def visit_For(self, node: ast.For) -> None:
            self.linear_depth += 1
            self._record_depth()
            if self.linear_depth == 1:
                state.add_pattern("For Loop", f"Loop starting on line {node.lineno}.", "O(n)")
            else:
                state.add_pattern(
                    "Nested Loop",
                    f"Loop nested at depth {self.linear_depth} on line {node.lineno}.",
                    _poly_label(self.linear_depth),
                )
            self.generic_visit(node)
            self.linear_depth -= 1

        visit_AsyncFor = visit_For

        def visit_While(self, node: ast.While) -> None:
            is_log = _is_log_update_ast(node) or _is_binary_search_while(node)
            if is_log:
                self.log_depth += 1
                self._record_depth()
                state.add_pattern(
                    "Logarithmic Loop",
                    f"While loop on line {node.lineno} reduces/scales the search space geometrically.",
                    "O(log n)",
                )
                self.generic_visit(node)
                self.log_depth -= 1
            else:
                self.linear_depth += 1
                self._record_depth()
                state.add_pattern("While Loop", f"Loop starting on line {node.lineno}.", "O(n)")
                self.generic_visit(node)
                self.linear_depth -= 1

        def visit_ListComp(self, node: ast.ListComp) -> None:
            depth = len(node.generators)
            state.has_dynamic_alloc = True
            self.linear_depth += depth
            self._record_depth()
            state.add_pattern(
                "List Comprehension",
                f"Comprehension with {depth} generator(s) on line {node.lineno}.",
                _poly_label(depth),
            )
            self.generic_visit(node)
            self.linear_depth -= depth

        def visit_DictComp(self, node: ast.DictComp) -> None:
            state.has_hash_structure = True
            state.has_dynamic_alloc = True
            depth = len(node.generators)
            self.linear_depth += depth
            self._record_depth()
            state.add_pattern(
                "Dict Comprehension",
                f"Dictionary comprehension on line {node.lineno}.",
                _poly_label(depth),
            )
            self.generic_visit(node)
            self.linear_depth -= depth

        def visit_SetComp(self, node: ast.SetComp) -> None:
            state.has_hash_structure = True
            state.has_dynamic_alloc = True
            depth = len(node.generators)
            self.linear_depth += depth
            self._record_depth()
            state.add_pattern(
                "Set Comprehension",
                f"Set comprehension on line {node.lineno}.",
                _poly_label(depth),
            )
            self.generic_visit(node)
            self.linear_depth -= depth

        def visit_Call(self, node: ast.Call) -> None:
            fn_name = ""
            if isinstance(node.func, ast.Name):
                fn_name = node.func.id
            elif isinstance(node.func, ast.Attribute):
                fn_name = node.func.attr

            if fn_name in ("sorted", "sort"):
                state.has_sort = True
                state.sort_depth = max(state.sort_depth, self.linear_depth)
                state.add_pattern(
                    "Sorting",
                    f"`{fn_name}()` call on line {node.lineno}.",
                    "O(n log n)",
                )
            elif fn_name in ("dict", "set", "defaultdict", "Counter"):
                state.has_hash_structure = True
                state.has_dynamic_alloc = True
            elif fn_name in ("append", "extend", "insert") and (self.linear_depth > 0 or self.log_depth > 0):
                state.has_alloc_in_loop = True
                state.has_dynamic_alloc = True
            elif fn_name in ("sum", "min", "max", "reversed") and self.linear_depth == 0:
                if state.max_linear_depth < 1:
                    state.max_linear_depth = 1
                state.add_pattern(
                    "Built-in Linear Scan",
                    f"`{fn_name}()` scans the iterable on line {node.lineno}.",
                    "O(n)",
                )

            if self.current_fn and isinstance(node.func, ast.Name) and node.func.id == self.current_fn:
                self.fn_self_calls[self.current_fn].append(node)

            self.generic_visit(node)

        def visit_Dict(self, node: ast.Dict) -> None:
            if node.keys:
                state.has_hash_structure = True
                state.has_dynamic_alloc = True
            self.generic_visit(node)

        def visit_Set(self, node: ast.Set) -> None:
            state.has_hash_structure = True
            state.has_dynamic_alloc = True
            self.generic_visit(node)

    Visitor().visit(tree)
    return state, True, None


def _strip_c_style_comments_and_strings(code: str) -> str:
    """Remove // comments, /* */ comments, and string literals for safer regex scanning."""
    code = re.sub(r"/\*[\s\S]*?\*/", " ", code)
    code = re.sub(r"//.*", " ", code)
    code = re.sub(r'"(?:\\.|[^"\\])*"', '""', code)
    code = re.sub(r"'(?:\\.|[^'\\])*'", "''", code)
    return code


def _analyze_brace_language(code: str, language: str) -> _AnalysisState:
    state = _AnalysisState()
    cleaned = _strip_c_style_comments_and_strings(code)
    lines = cleaned.splitlines()

    # Track loop nesting depth using brace depth stack
    brace_depth = 0
    loop_depths: list[tuple[int, bool]] = []  # (brace_depth_at_entry, is_log)
    pending_loop: tuple[bool, int] | None = None

    # Sorting detection per language
    sort_patterns = {
        "javascript": r"\.sort\s*\(",
        "typescript": r"\.sort\s*\(",
        "cpp": r"\bstd::sort\s*\(|\bsort\s*\(|\bstd::stable_sort\s*\(",
        "c": r"\bqsort\s*\(",
        "go": r"\bsort\.(?:Ints|Strings|Float64s|Slice|SliceStable|Sort)\s*\(",
        "rust": r"\.sort(?:_unstable|_by|_by_key)?\s*\(",
    }
    sort_re = re.compile(sort_patterns.get(language, r"\.sort\s*\("))

    # Hash / dynamic allocation detection
    hash_re = re.compile(
        r"\b(?:new\s+(?:Map|Set)|unordered_map|unordered_set|std::map|std::set|HashMap|HashSet|BTreeMap|make\s*\(\s*map)\b"
    )
    alloc_re = re.compile(
        r"\b(?:push|push_back|emplace_back|append|malloc|calloc|new\s+\w+\[|vec!|make\s*\(\[\])\b"
    )

    if hash_re.search(cleaned):
        state.has_hash_structure = True
        state.has_dynamic_alloc = True

    for line_no, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not stripped:
            continue

        # Detect loop header
        is_for = bool(re.search(r"\bfor\s*(?:\(|[a-zA-Z_])", stripped))
        is_while = bool(re.search(r"\bwhile\s*(?:\(|[a-zA-Z_])", stripped))
        is_loop = is_for or is_while or bool(re.search(r"\bloop\s*\{", stripped))

        if is_loop:
            is_log = bool(
                re.search(r"(?:\*=|/=|>>=|<<=)\s*\d|/\s*2\b|>>\s*1\b", stripped)
            )
            if "{" in stripped:
                loop_depths.append((brace_depth, is_log))
                lin_d = sum(1 for _, lg in loop_depths if not lg)
                log_d = sum(1 for _, lg in loop_depths if lg)
                state.max_linear_depth = max(state.max_linear_depth, lin_d)
                state.max_log_depth = max(state.max_log_depth, log_d)
                if is_log:
                    state.add_pattern(
                        "Logarithmic Loop",
                        f"Loop on line {line_no} updates its variable geometrically.",
                        "O(log n)",
                    )
                elif lin_d == 1:
                    state.add_pattern("Loop", f"Loop detected on line {line_no}.", "O(n)")
                else:
                    state.add_pattern(
                        "Nested Loop",
                        f"Loop nested at depth {lin_d} on line {line_no}.",
                        _poly_label(lin_d),
                    )
            else:
                pending_loop = (is_log, line_no)

        elif pending_loop is not None and "{" in stripped:
            is_log, p_line = pending_loop
            pending_loop = None
            loop_depths.append((brace_depth, is_log))
            lin_d = sum(1 for _, lg in loop_depths if not lg)
            log_d = sum(1 for _, lg in loop_depths if lg)
            state.max_linear_depth = max(state.max_linear_depth, lin_d)
            state.max_log_depth = max(state.max_log_depth, log_d)
            if is_log:
                state.add_pattern(
                    "Logarithmic Loop",
                    f"Loop on line {p_line} updates its variable geometrically.",
                    "O(log n)",
                )
            elif lin_d > 1:
                state.add_pattern(
                    "Nested Loop",
                    f"Loop nested at depth {lin_d} on line {p_line}.",
                    _poly_label(lin_d),
                )

        if sort_re.search(stripped):
            lin_d = sum(1 for _, lg in loop_depths if not lg)
            state.has_sort = True
            state.sort_depth = max(state.sort_depth, lin_d)
            state.add_pattern("Sorting", f"Sort call detected on line {line_no}.", "O(n log n)")

        if alloc_re.search(stripped) and loop_depths:
            state.has_alloc_in_loop = True
            state.has_dynamic_alloc = True

        # Update brace depth
        brace_depth += stripped.count("{") - stripped.count("}")
        if brace_depth < 0:
            brace_depth = 0
        while loop_depths and brace_depth <= loop_depths[-1][0]:
            loop_depths.pop()

    # Basic recursion detection for brace languages
    fn_name_patterns = {
        "javascript": r"\bfunction\s+(\w+)\s*\(",
        "typescript": r"\bfunction\s+(\w+)\s*\(",
        "go": r"\bfunc\s+(?:\([^)]*\)\s*)?(\w+)\s*\(",
        "rust": r"\bfn\s+(\w+)\s*(?:<[^>]*>)?\s*\(",
        "cpp": r"\b(?:int|void|bool|double|float|long|auto|string|size_t)\s+(\w+)\s*\(",
        "c": r"\b(?:int|void|bool|double|float|long|char\s*\*?|size_t)\s+(\w+)\s*\(",
    }
    fn_pat = fn_name_patterns.get(language, r"\bfunction\s+(\w+)\s*\(")
    for match in re.finditer(fn_pat, cleaned):
        name = match.group(1)
        if name in ("if", "for", "while", "switch", "main"):
            continue
        occurrences = len(re.findall(rf"\b{re.escape(name)}\s*\(", cleaned))
        if occurrences >= 2:
            state.has_recursion = True
            call_count = occurrences - 1
            if call_count >= 2:
                if re.search(r"/\s*2\b|>>\s*1\b", cleaned):
                    state.has_log_recursion = True
                    state.add_pattern(
                        "Divide & Conquer Recursion",
                        f"Function `{name}` appears to recurse {call_count} times with input halving.",
                        "O(n log n) typical",
                    )
                else:
                    state.has_branching_recursion = True
                    state.add_pattern(
                        "Branching Recursion",
                        f"Function `{name}` appears to call itself {call_count} times.",
                        "O(2ⁿ)",
                    )
            else:
                state.has_linear_recursion = True
                state.add_pattern(
                    "Recursion",
                    f"Function `{name}` appears to call itself recursively.",
                    "O(n) stack depth",
                )

    return state


def _compute_result(
    state: _AnalysisState,
    language: str,
    auto_detected: bool,
    syntax_error: str | None,
    started_at: float,
) -> DeterministicAnalysisResponse:
    label = SUPPORTED_LANGUAGES.get(language, language.title())
    elapsed_ms = round((time.perf_counter() - started_at) * 1000, 2)

    if syntax_error:
        return DeterministicAnalysisResponse(
            language=language,
            language_label=label,
            auto_detected=auto_detected,
            time_complexity="Unable to determine",
            space_complexity="Unable to determine",
            confidence="low",
            explanation=syntax_error,
            detected_patterns=[],
            warnings=[syntax_error],
            analysis_time_ms=elapsed_ms,
        )

    # Combine loop, sort, and recursion signals into a dominant time complexity
    time_c = _poly_label(state.max_linear_depth, has_log=state.max_log_depth > 0)

    if state.has_sort:
        sort_c = _poly_label(state.sort_depth + 1, has_log=True)
        time_c = _max_complexity(time_c, sort_c)

    if state.has_branching_recursion:
        time_c = _max_complexity(time_c, "O(2ⁿ)")
    elif state.has_log_recursion:
        if state.max_linear_depth >= 1:
            time_c = _max_complexity(time_c, "O(n log n)")
        else:
            time_c = _max_complexity(time_c, "O(log n)")
    elif state.has_linear_recursion:
        time_c = _max_complexity(time_c, "O(n)")

    # Estimate space complexity
    if state.has_alloc_in_loop or state.has_hash_structure or state.has_dynamic_alloc:
        space_c = "O(n)"
    elif state.has_recursion:
        space_c = "O(log n)" if state.has_log_recursion and not state.has_linear_recursion else "O(n)"
    else:
        space_c = "O(1)"

    # Confidence heuristic
    if language == "python":
        confidence = "high" if not state.warnings else "medium"
    else:
        confidence = "medium" if state.patterns else "low"

    if state.patterns:
        summary_parts = [f"{p.name} ({p.impact})" for p in state.patterns[:4]]
        explanation = (
            f"Estimated {time_c} time and {space_c} space based on static analysis of "
            + ", ".join(summary_parts)
            + "."
        )
    else:
        explanation = (
            "No loops, sorting calls, or recursive patterns were detected, "
            "so the snippet appears to run in constant O(1) time and O(1) space."
        )

    if language != "python":
        state.warnings.append(
            f"Heuristic static analysis was used for {label}. For nuanced edge cases, try 'Analyze with AI'."
        )

    return DeterministicAnalysisResponse(
        language=language,
        language_label=label,
        auto_detected=auto_detected,
        time_complexity=time_c,
        space_complexity=space_c,
        confidence=confidence,  # type: ignore[arg-type]
        explanation=explanation,
        detected_patterns=state.patterns,
        warnings=state.warnings,
        analysis_time_ms=elapsed_ms,
    )


def analyze_code(code: str, language: str, auto_detected: bool) -> DeterministicAnalysisResponse:
    started_at = time.perf_counter()
    if language == "python":
        state, _ok, syntax_error = _analyze_python_ast(code)
        return _compute_result(state, language, auto_detected, syntax_error, started_at)

    state = _analyze_brace_language(code, language)
    return _compute_result(state, language, auto_detected, None, started_at)
