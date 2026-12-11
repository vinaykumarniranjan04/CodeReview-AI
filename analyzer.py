
import ast


# ==========================================
# ANALYSIS SAFETY LIMITS
# ==========================================

MAX_CODE_SIZE = 100 * 1024       # 100 KB
MAX_AST_NODES = 20000
MAX_AST_DEPTH = 100


# ==========================================
# 1. CODE STRUCTURE ANALYZER
# ==========================================

class CodeAnalyzer(ast.NodeVisitor):

    def __init__(self):
        self.assigned = set()
        self.used = set()

        self.functions = 0
        self.classes = 0
        self.loops = 0
        self.conditions = 0

        self.long_lines = 0
        self.long_parameter_functions = 0

    def visit_Name(self, node):

        if isinstance(node.ctx, ast.Store):
            self.assigned.add(node.id)

        elif isinstance(node.ctx, ast.Load):
            self.used.add(node.id)

        self.generic_visit(node)

    def visit_FunctionDef(self, node):
        self.functions += 1

        if len(node.args.args) > 5:
            self.long_parameter_functions += 1

        self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node):
        self.functions += 1

        if len(node.args.args) > 5:
            self.long_parameter_functions += 1

        self.generic_visit(node)

    def visit_ClassDef(self, node):
        self.classes += 1
        self.generic_visit(node)

    def visit_For(self, node):
        self.loops += 1
        self.generic_visit(node)

    def visit_AsyncFor(self, node):
        self.loops += 1
        self.generic_visit(node)

    def visit_While(self, node):
        self.loops += 1
        self.generic_visit(node)

    def visit_If(self, node):
        self.conditions += 1
        self.generic_visit(node)


# ==========================================
# 2. TIME AND SPACE COMPLEXITY ANALYZER
# ==========================================

class ComplexityAnalyzer(ast.NodeVisitor):

    def __init__(self):
        self.loop_depth = 0
        self.max_loop_depth = 0
        self.has_while = False
        self.has_comprehension = False
        self.recursive_functions = set()

    def visit_FunctionDef(self, node):
        self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node):
        self.generic_visit(node)

    def visit_For(self, node):
        self.loop_depth += 1
        self.max_loop_depth = max(
            self.max_loop_depth, self.loop_depth
        )

        self.generic_visit(node)
        self.loop_depth -= 1

    def visit_AsyncFor(self, node):
        self.loop_depth += 1
        self.max_loop_depth = max(
            self.max_loop_depth, self.loop_depth
        )

        self.generic_visit(node)
        self.loop_depth -= 1

    def visit_While(self, node):
        self.has_while = True
        self.generic_visit(node)

    def visit_ListComp(self, node):
        self.has_comprehension = True
        self.generic_visit(node)

    def visit_SetComp(self, node):
        self.has_comprehension = True
        self.generic_visit(node)

    def visit_DictComp(self, node):
        self.has_comprehension = True
        self.generic_visit(node)


def estimate_complexity(tree):

    analyzer = ComplexityAnalyzer()
    analyzer.visit(tree)

    # Detect direct recursion
    for node in ast.walk(tree):

        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):

            for child in ast.walk(node):

                if isinstance(child, ast.Call):

                    if (
                        isinstance(child.func, ast.Name)
                        and child.func.id == node.name
                    ):
                        analyzer.recursive_functions.add(node.name)

    if analyzer.has_while or analyzer.recursive_functions:

        time_complexity = "Unknown"
        time_reason = (
            "While loops or recursion need deeper analysis."
        )

    elif analyzer.max_loop_depth >= 2:

        time_complexity = "O(n^2)"
        time_reason = "Nested loops were detected."

    elif analyzer.max_loop_depth == 1:

        time_complexity = "O(n)"
        time_reason = "A single loop was detected."

    else:

        time_complexity = "O(1)"
        time_reason = "No input-dependent loops were detected."

    if analyzer.has_comprehension:

        space_complexity = "O(n)"
        space_reason = "A collection comprehension was detected."

    else:

        space_complexity = "O(1)"
        space_reason = (
            "No obvious input-sized extra collection was detected."
        )

    return {
        "time": time_complexity,
        "time_reason": time_reason,
        "space": space_complexity,
        "space_reason": space_reason
    }


# ==========================================
# 3. BUG AND ISSUE DETECTOR
# ==========================================

class IssueDetector(ast.NodeVisitor):

    def __init__(self, code):

        self.issues = []
        self.code_lines = code.splitlines()

        self.scopes = []
        self.all_scopes = []

        global_scope = self.create_scope(
            "global scope",
            "global",
            None
        )

        self.scopes.append(global_scope)

    def create_scope(self, name, scope_type, parent):

        scope = {
            "name": name,
            "type": scope_type,
            "parent": parent,
            "assigned": {},
            "loads": [],
            "used": set(),
            "excluded": set()
        }

        self.all_scopes.append(scope)

        return scope

    def add_issue(self, issue, severity, line, description):

        self.issues.append({
            "issue": issue,
            "severity": severity,
            "line": line,
            "description": description
        })

    def current_scope(self):
        return self.scopes[-1]

    # ======================================
    # VARIABLE TRACKING
    # ======================================

    def visit_Name(self, node):

        scope = self.current_scope()

        if isinstance(node.ctx, ast.Store):

            scope["assigned"][node.id] = node.lineno

        elif isinstance(node.ctx, ast.Load):

            scope["loads"].append(node.id)

    def resolve_variable_usage(self):

        for scope in self.all_scopes:

            for variable in scope["loads"]:

                current = scope

                while current is not None:

                    if variable in current["assigned"]:

                        current["used"].add(variable)
                        break

                    current = current["parent"]

    # ======================================
    # FUNCTION CHECKS
    # ======================================

    def check_function(self, node):

        meaningful_body = [
            item for item in node.body
            if not isinstance(item, ast.Pass)
        ]

        if not meaningful_body:

            self.add_issue(
                "Empty Function",
                "Medium",
                node.lineno,
                f"Function '{node.name}' has no implementation."
            )

        if len(node.args.args) > 5:

            self.add_issue(
                "Too Many Parameters",
                "Medium",
                node.lineno,
                f"Function '{node.name}' has more than 5 parameters."
            )

        defaults = node.args.defaults + [
            default for default in node.args.kw_defaults
            if default is not None
        ]

        for default in defaults:

            if isinstance(default, (ast.List, ast.Dict, ast.Set)):

                self.add_issue(
                    "Mutable Default Argument",
                    "Medium",
                    node.lineno,
                    f"Function '{node.name}' uses a mutable default argument."
                )

        # Basic unreachable code detection
        terminated = False

        for statement in node.body:

            if terminated:

                self.add_issue(
                    "Unreachable Code",
                    "Medium",
                    statement.lineno,
                    "This statement appears after a return or raise statement."
                )

            if isinstance(statement, (ast.Return, ast.Raise)):
                terminated = True

    # ======================================
    # FUNCTION SCOPE
    # ======================================

    def visit_FunctionDef(self, node):

        self.check_function(node)

        self.current_scope()["assigned"][node.name] = node.lineno

        # Decorators and defaults execute outside function scope
        for decorator in node.decorator_list:
            self.visit(decorator)

        for default in node.args.defaults:
            self.visit(default)

        for default in node.args.kw_defaults:
            if default is not None:
                self.visit(default)

        parent_scope = self.current_scope()

        if parent_scope["type"] == "class":
            parent_scope = parent_scope["parent"]

        function_scope = self.create_scope(
            f"function '{node.name}'",
            "function",
            parent_scope
        )

        self.scopes.append(function_scope)

        arguments = (
            node.args.posonlyargs
            + node.args.args
            + node.args.kwonlyargs
        )

        if node.args.vararg:
            arguments.append(node.args.vararg)

        if node.args.kwarg:
            arguments.append(node.args.kwarg)

        for argument in arguments:

            function_scope["assigned"][argument.arg] = argument.lineno

            # Do not report unused parameters
            function_scope["excluded"].add(argument.arg)

        for statement in node.body:
            self.visit(statement)

        self.scopes.pop()

    def visit_AsyncFunctionDef(self, node):
        self.visit_FunctionDef(node)

    # ======================================
    # CLASS SCOPE
    # ======================================

    def visit_ClassDef(self, node):

        self.current_scope()["assigned"][node.name] = node.lineno

        for decorator in node.decorator_list:
            self.visit(decorator)

        for base in node.bases:
            self.visit(base)

        class_scope = self.create_scope(
            f"class '{node.name}'",
            "class",
            self.current_scope()
        )

        self.scopes.append(class_scope)

        for statement in node.body:
            self.visit(statement)

        self.scopes.pop()

    # ======================================
    # BUG DETECTION
    # ======================================

    def visit_Call(self, node):

        if isinstance(node.func, ast.Name) and node.func.id == "eval":

            self.add_issue(
                "Unsafe eval() Usage",
                "High",
                node.lineno,
                "eval() can execute expressions from strings. "
                "Avoid using it with untrusted input."
            )

        if isinstance(node.func, ast.Name) and node.func.id == "exec":

            self.add_issue(
                "Unsafe exec() Usage",
                "High",
                node.lineno,
                "exec() can execute arbitrary Python code. "
                "Avoid using it with untrusted input."
            )

        if isinstance(node.func, ast.Name) and node.func.id == "print":

            self.add_issue(
                "Print Statement Detected",
                "Low",
                node.lineno,
                "Consider using the logging module "
                "instead of print() in production applications."
            )

        self.generic_visit(node)

    def visit_Compare(self, node):

        for operator, comparator in zip(
            node.ops, node.comparators
        ):

            if isinstance(operator, (ast.Is, ast.IsNot)):

                if (
                    isinstance(comparator, ast.Constant)
                    and comparator.value is not None
                ):

                    self.add_issue(
                        "Possible Incorrect Comparison",
                        "Medium",
                        node.lineno,
                        "Use == or != for value comparison instead of 'is' or 'is not'."
                    )

        self.generic_visit(node)

    def visit_ExceptHandler(self, node):

        if node.type is None:

            self.add_issue(
                "Bare Except",
                "Medium",
                node.lineno,
                "Specify an exception type instead of using bare except."
            )

        self.generic_visit(node)

    def visit_BinOp(self, node):

        if isinstance(node.op, (ast.Div, ast.FloorDiv, ast.Mod)):

            if (
                isinstance(node.right, ast.Constant)
                and isinstance(node.right.value, (int, float))
                and not isinstance(node.right.value, bool)
                and node.right.value == 0
            ):

                self.add_issue(
                    "Division by Zero",
                    "High",
                    node.lineno,
                    "This operation uses zero as the divisor "
                    "and will raise a ZeroDivisionError."
                )

        self.generic_visit(node)

    # ======================================
    # LONG LINE DETECTION
    # ======================================

    def detect_long_lines(self):

        for number, line in enumerate(self.code_lines, start=1):

            if len(line) > 100:

                self.add_issue(
                    "Long Line",
                    "Low",
                    number,
                    "This line contains more than 100 characters."
                )

    # ======================================
    # UNUSED VARIABLE DETECTION
    # ======================================

    def detect_unused_variables(self):

        self.resolve_variable_usage()

        unused_variables = []

        for scope in self.all_scopes:

            if scope["type"] == "class":
                continue

            unused = (
                set(scope["assigned"])
                - scope["used"]
                - scope["excluded"]
            )

            for variable in sorted(unused):

                line = scope["assigned"][variable]

                unused_variables.append(variable)

                self.add_issue(
                    "Unused Variable",
                    "Low",
                    line,
                    f"Variable '{variable}' in {scope['name']} "
                    "is assigned but never used."
                )

        return sorted(set(unused_variables))


# ==========================================
# 4. DUPLICATE CODE DETECTOR
# ==========================================

class DuplicateCodeDetector(ast.NodeVisitor):

    def __init__(self):
        self.functions = {}

    def visit_FunctionDef(self, node):

        code_structure = ast.dump(
            ast.Module(body=node.body, type_ignores=[]),
            include_attributes=False
        )

        self.functions.setdefault(code_structure, []).append({
            "name": node.name,
            "line": node.lineno
        })

        self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node):
        self.visit_FunctionDef(node)

    def get_duplicates(self):

        duplicates = []

        for functions in self.functions.values():

            if len(functions) > 1:

                duplicates.append({
                    "issue": "Duplicate Code",
                    "severity": "Medium",
                    "functions": functions,
                    "description": (
                        "These functions contain identical code structures. "
                        "Consider reusing a common function."
                    )
                })

        return duplicates


# ==========================================
# 5. AST SAFETY VALIDATION
# ==========================================

def validate_ast_limits(tree):

    node_count = 0
    stack = [(tree, 1)]

    while stack:

        node, depth = stack.pop()

        node_count += 1

        if node_count > MAX_AST_NODES:

            return False, (
                "Code structure is too complex to analyze."
            )

        if depth > MAX_AST_DEPTH:

            return False, (
                "Code nesting is too deep to analyze."
            )

        for child in ast.iter_child_nodes(node):
            stack.append((child, depth + 1))

    return True, None


# ==========================================
# 6. MAIN ANALYSIS FUNCTION
# ==========================================

def analyze_code(code):

    try:

        # Validate input type
        if not isinstance(code, str):

            return {
                "status": "error",
                "message": "Invalid code input."
            }

        # Reject empty input
        if not code.strip():

            return {
                "status": "error",
                "message": "Please enter Python code."
            }

        # Check source code size
        code_size = len(
            code.encode("utf-8", errors="replace")
        )

        if code_size > MAX_CODE_SIZE:

            return {
                "status": "error",
                "message": (
                    "Code exceeds the maximum analysis size of 100 KB."
                )
            }

        # Parse Python source into AST
        tree = ast.parse(code)

        # Validate AST complexity before analysis
        valid, error_message = validate_ast_limits(tree)

        if not valid:

            return {
                "status": "error",
                "message": error_message
            }

        # ==================================
        # RUN ISSUE DETECTION
        # ==================================

        issue_detector = IssueDetector(code)

        issue_detector.visit(tree)

        issue_detector.detect_long_lines()

        unused = issue_detector.detect_unused_variables()

        # ==================================
        # DUPLICATE CODE DETECTION
        # ==================================

        duplicate_detector = DuplicateCodeDetector()
        duplicate_detector.visit(tree)

        duplicate_groups = duplicate_detector.get_duplicates()

        for group in duplicate_groups:

            functions = group["functions"]

            function_names = [
                function["name"] for function in functions
            ]

            line_numbers = [
                function["line"] for function in functions
            ]

            issue_detector.add_issue(
                "Duplicate Code",
                "Medium",
                line_numbers[1],
                f"Functions {', '.join(function_names)} contain "
                f"identical code structures. "
                f"Function lines: {', '.join(map(str, line_numbers))}. "
                "Consider reusing a common function."
            )

        # ==================================
        # CODE STRUCTURE ANALYSIS
        # ==================================

        analyzer = CodeAnalyzer()
        analyzer.visit(tree)

        # ==================================
        # COMPLEXITY ANALYSIS
        # ==================================

        complexity = estimate_complexity(tree)

        long_lines = sum(
            1 for line in code.splitlines()
            if len(line) > 100
        )

        # ==================================
        # QUALITY SCORE
        # ==================================

        score = 100

        for issue in issue_detector.issues:

            if issue["severity"] == "High":
                score -= 15

            elif issue["severity"] == "Medium":
                score -= 5

            elif issue["severity"] == "Low":
                score -= 2

        score = max(0, min(100, score))

        if score >= 85:
            quality = "Excellent"

        elif score >= 70:
            quality = "Good"

        elif score >= 50:
            quality = "Needs Improvement"

        else:
            quality = "Poor"

        # ==================================
        # RETURN ANALYSIS REPORT
        # ==================================

        return {

            "status": "success",

            "message": "Code analyzed successfully!",

            "quality_score": score,
            "quality": quality,

            "unused_variables": sorted(unused),

            "metrics": {

                "functions": analyzer.functions,
                "classes": analyzer.classes,
                "loops": analyzer.loops,
                "conditions": analyzer.conditions,

                "total_lines": len(code.splitlines()),

                "long_lines": long_lines,

                "long_parameter_functions":
                    analyzer.long_parameter_functions
            },

            "complexity": complexity,

            "issues": issue_detector.issues
        }

    except SyntaxError as error:

        return {

            "status": "error",

            "message": error.msg,

            "line": error.lineno
        }

    except RecursionError:

        return {

            "status": "error",

            "message": (
                "Code is too deeply nested to analyze safely."
            )
        }

    except MemoryError:

        return {

            "status": "error",

            "message": (
                "Not enough memory to analyze this code."
            )
        }
