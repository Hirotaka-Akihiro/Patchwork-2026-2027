"""
compile_gate.py
Pillar evidence for the "AST structural integrity gate" (M3): a stdlib-only
accept/reject gate based on ast.parse.

It extracts the source of a ground-truth function, generates a deterministic
set of seeded mutations (unbalanced paren, bad indent, deleted colon,
truncated def line, ...), and verifies that ast.parse rejects every
malformed variant while accepting the original. Emits a JSON-serializable
summary: {total, malformed_rejected, original_accepted, elapsed_ms}.

Usage:
    python compile_gate.py <file.py> <function_name>
    python compile_gate.py            # defaults: requests/src/requests/exceptions.py __reduce__
"""
import ast
import json
import sys
import textwrap
import time

DEFAULT_FILE = "requests/src/requests/exceptions.py"
DEFAULT_FUNC = "__reduce__"


def extract_function_source(path, func_name):
    """Return the source text of the top-level (or nested) function whose
    name is func_name, using ast.getsource on the parsed module."""
    with open(path, "r", encoding="utf-8") as f:
        source = f.read()
    tree = ast.parse(source)
    lines = source.splitlines(keepends=True)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == func_name:
            # ast.getsource() is 3.13+; slice by line numbers for portability.
            # Dedent so the method parses standalone (it is indented in-file).
            return textwrap.dedent("".join(lines[node.lineno - 1: node.end_lineno]))
    raise SystemExit(f"function {func_name!r} not found in {path}")


def make_mutations(original):
    """Deterministic seeded mutations. Returns list of (label, mutated_text).
    Every mutation is designed to break Python syntax for any function whose
    def line contains '(' and ':' (true of every real def)."""
    lines = original.split("\n")
    out = []
    def_line = lines[0]
    rest = "\n".join(lines[1:])

    # 1. Unbalanced paren: append a stray opening paren to the def line
    out.append(("unbalanced_paren", def_line + " (" + "\n" + rest))

    # 2. Deleted colon: strip the first colon from the def line
    if ":" in def_line:
        out.append(("deleted_colon", def_line.replace(":", "", 1) + "\n" + rest))

    # 3. Truncated def line: cut the def line in half
    out.append(("truncated_def", def_line[: max(1, len(def_line) // 2)] + "\n" + rest))

    # 4. Keyword corruption: def -> defx
    out.append(("corrupted_keyword", original.replace("def ", "defx ", 1)))

    # 5. Unbalanced quote: append an unterminated string to the last line
    out.append(("unterminated_string", original.rstrip("\n") + ' "unterminated'))

    # 6. Dangling operator: append a bare '=' to the last line
    out.append(("dangling_operator", original.rstrip("\n") + " ="))

    # 7. Mismatched bracket: replace first '(' with '['
    if "(" in original:
        out.append(("mismatched_bracket", original.replace("(", "[", 1)))

    # 8. Removed open paren: drop the first '(' from the def line
    if "(" in def_line:
        out.append(("removed_open_paren", def_line.replace("(", "", 1) + "\n" + rest))

    # 9. Bad indent: re-indent the first body line to a single space so the
    #    block's indentation is inconsistent -> IndentationError
    if len(lines) > 1:
        first_body = lines[1]
        out.append(("bad_indent", def_line + "\n " + first_body.lstrip() + "\n" + "\n".join(lines[2:])))

    # 10. Stray else: insert a bare 'else' at column 0 right after the def line
    out.append(("stray_else", def_line + "\nelse\n" + rest))

    return out


def run_gate(path=DEFAULT_FILE, func_name=DEFAULT_FUNC):
    original = extract_function_source(path, func_name)
    t0 = time.perf_counter()

    original_accepted = True
    try:
        ast.parse(original)
    except SyntaxError:
        original_accepted = False

    mutations = make_mutations(original)
    malformed_rejected = 0
    for label, text in mutations:
        try:
            ast.parse(text)
        except SyntaxError:
            malformed_rejected += 1

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return {
        "target": f"{path}::{func_name}",
        "total": len(mutations) + 1,
        "malformed_rejected": malformed_rejected,
        "original_accepted": original_accepted,
        "elapsed_ms": round(elapsed_ms, 3),
        "mutations": [label for label, _ in mutations],
    }


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_FILE
    func = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_FUNC
    print(json.dumps(run_gate(path, func), indent=2))
