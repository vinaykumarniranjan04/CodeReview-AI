
import unittest

from analyzer import analyze_code


class TestCodeAnalyzer(unittest.TestCase):

    # 1. Valid Python code
    def test_valid_code(self):
        code = """
def add(a, b):
    return a + b
"""
        result = analyze_code(code)

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["metrics"]["functions"], 1)

    # 2. Invalid Python syntax
    def test_invalid_syntax(self):
        code = """
def add(a, b)
    return a + b
"""
        result = analyze_code(code)

        self.assertEqual(result["status"], "error")
        self.assertIsNotNone(result["line"])

    # 3. Unused local variable
    def test_unused_variable(self):
        code = """
def calculate():
    total = 100
    result = 50
    print(total)
"""
        result = analyze_code(code)

        self.assertIn("result", result["unused_variables"])
        self.assertNotIn("total", result["unused_variables"])

    # 4. Nested function using outer variable
    def test_nested_function_variable(self):
        code = """
def outer():
    message = "Hello"

    def inner():
        print(message)

    inner()
"""
        result = analyze_code(code)

        self.assertNotIn("message", result["unused_variables"])

    # 5. Mutable default argument
    def test_mutable_default(self):
        code = """
def add_item(items=[]):
    items.append(10)
    return items
"""
        result = analyze_code(code)

        issues = [i["issue"] for i in result["issues"]]

        self.assertIn("Mutable Default Argument", issues)

    # 6. Empty function
    def test_empty_function(self):
        code = """
def calculate():
    pass
"""
        result = analyze_code(code)

        issues = [i["issue"] for i in result["issues"]]

        self.assertIn("Empty Function", issues)

    # 7. Too many parameters
    def test_too_many_parameters(self):
        code = """
def calculate(a, b, c, d, e, f):
    return a + b + c + d + e + f
"""
        result = analyze_code(code)

        issues = [i["issue"] for i in result["issues"]]

        self.assertIn("Too Many Parameters", issues)

    # 8. Division by zero
    def test_division_by_zero(self):
        code = """
def calculate():
    return 10 / 0
"""
        result = analyze_code(code)

        issues = [i["issue"] for i in result["issues"]]

        self.assertIn("Division by Zero", issues)

    # 9. Unsafe eval usage
    def test_unsafe_eval(self):
        code = """
def calculate(value):
    return eval(value)
"""
        result = analyze_code(code)

        issues = [i["issue"] for i in result["issues"]]

        self.assertIn("Unsafe eval() Usage", issues)

    # 10. Nested loop complexity
    def test_nested_loop_complexity(self):
        code = """
for i in range(5):
    for j in range(5):
        print(i, j)
"""
        result = analyze_code(code)

        self.assertEqual(
            result["complexity"]["time"],
            "O(n^2)"
        )

    # 11. List comprehension complexity
    def test_list_comprehension(self):
        code = """
numbers = [x * 2 for x in range(10)]
"""
        result = analyze_code(code)

        self.assertEqual(
            result["complexity"]["space"],
            "O(n)"
        )

    # 12. Code quality score range
    def test_quality_score_range(self):
        code = """
def add(a, b):
    return a + b
"""
        result = analyze_code(code)

        self.assertGreaterEqual(result["quality_score"], 0)
        self.assertLessEqual(result["quality_score"], 100)

    # 13. Source code size limit
    def test_code_size_limit(self):
        code = "x = 1\n" * 20000
        result = analyze_code(code)

        self.assertEqual(result["status"], "error")
        self.assertIn("100 KB", result["message"])

    # 14. AST node count limit
    def test_ast_node_limit(self):
        code = "x = 1\n" * 10000
        result = analyze_code(code)

        self.assertEqual(result["status"], "error")
        self.assertIn("too complex", result["message"])

    # 15. AST nesting depth limit
    def test_ast_depth_limit(self):
        code = "x = " + "[" * 110 + "1" + "]" * 110
        result = analyze_code(code)

        self.assertEqual(result["status"], "error")
        self.assertIn("too deep", result["message"])


if __name__ == "__main__":
    unittest.main()
