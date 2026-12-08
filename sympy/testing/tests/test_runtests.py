from __future__ import annotations

import ast
import os
import traceback
from doctest import ELLIPSIS, NORMALIZE_WHITESPACE

from sympy.testing.runtests import PyTestReporter, SymPyOutputChecker, SymPyTests, convert_to_native_paths


def test_convert_to_native_paths():
    expected = os.path.normcase(os.path.join("sympy", "solvers"))
    paths = [
        "sympy/solvers",
        r"sympy\solvers",
        "./sympy/solvers",
        r".\sympy\solvers",
    ]
    assert set(convert_to_native_paths(paths)) == {expected}


def test_sympy_output_checker_ellipsis():
    checker = SymPyOutputChecker()

    # An ellipsis can hide several floating-point coefficients.
    got = 'Force(0.814, 1.06, 0.162, 0.0633, 0.433, -8.149, -0.374, 0.886)'
    want = 'Force(0.814, ..., -8.149, -0.374, 0.886)'
    assert checker.check_output(want, got, ELLIPSIS)

    # Without ELLIPSIS the output must not match, and an incorrect
    # visible number must not be hidden by the wildcard.
    assert not checker.check_output(want, got, 0)
    assert not checker.check_output(
        'Force(0.814, ..., -8.149, -0.374, 0.999)', got, ELLIPSIS)

    # The standard doctest matcher also normalizes whitespace.
    assert checker.check_output(
        'Force(0.814, ...,\n -8.149, -0.374, 0.886)',
        got, ELLIPSIS | NORMALIZE_WHITESPACE)

    # Approximate float matching without an ellipsis is unchanged.
    assert checker.check_output('0.60000', '0.6000001', 0)
    assert checker.check_output('1.0, 2.0', '1.000001, 2.0', ELLIPSIS)

    # Approximate floats can be surrounded by brackets.
    for left, right in ('()', '[]', '{}'):
        want = f'{left}1.0, 2.0{right}'
        assert checker.check_output(
            want, f'{left}1.000001, 2.000001{right}', ELLIPSIS)
        assert not checker.check_output(
            want, f'{left}1.000001, 2.001{right}', ELLIPSIS)

    # Other single-character separators are accepted as well.
    for sep in '=:/':
        assert checker.check_output(
            f'1.0{sep}2.0', f'1.000001{sep}2.000001', ELLIPSIS)

    # With an ellipsis, visible floats must match exactly.
    assert not checker.check_output(
        'f(1.0, ..., 2.0)', 'f(1.000001, x, 2.0)', ELLIPSIS)


def test_enhance_asserts_linenos():
    tests = SymPyTests(PyTestReporter())

    source = (
        "def f():\n"
        "    x = 1\n"
        "    y = 2\n"
        "    assert (\n"
        "        x ==\n"
        "        y\n"
        "    )\n"
        "    z = 3\n"
        "    return z\n"
    )
    tree = tests._enhance_asserts(source)
    func_def = tree.body[0]
    assign_stmt = func_def.body[2]
    assert_stmt = func_def.body[3]

    assert isinstance(assign_stmt, ast.Assign)
    assert isinstance(assert_stmt, ast.Assert)
    assert assign_stmt.lineno == 4
    assert assign_stmt.end_lineno == 7
    assert assert_stmt.lineno == 4
    assert assert_stmt.end_lineno == 7

    ns: dict[str, object] = {}
    exec(compile(tree, "<test_enhance_asserts>", "exec"), ns)
    try:
        ns["f"]()
    except AssertionError as exc:
        tb = traceback.extract_tb(exc.__traceback__)
        assert tb[-1].lineno == 4
        assert "1" in str(exc)
        assert "==" in str(exc)
        assert "2" in str(exc)
    else:
        raise AssertionError("Expected AssertionError")

    operand_err_source = (
        "def g():\n"
        "    a = 1\n"
        "    assert 1 // 0 == a\n"
        "    return a\n"
    )
    err_tree = tests._enhance_asserts(operand_err_source)
    err_ns: dict[str, object] = {}
    exec(compile(err_tree, "<test_enhance_asserts_err>", "exec"), err_ns)
    try:
        err_ns["g"]()
    except ZeroDivisionError as exc:
        tb = traceback.extract_tb(exc.__traceback__)
        assert tb[-1].lineno == 3
    else:
        raise AssertionError("Expected ZeroDivisionError")
