"""
Comprehensive Import & Symbol Verification Script for ROSY Codebase.
Checks:
1. Dynamic importing of all project modules in backend/ and tests/.
2. Static AST analysis of all `import` and `from ... import ...` statements across all .py files.
3. Verification that every imported symbol actually exists in the target module.
4. Detection of any circular, missing, or mistyped imports.
"""
import ast
import importlib
import os
import sys
import traceback
from pathlib import Path

# Add project root to sys.path
REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

def check_all_imports():
    print(f"[*] ROSY Codebase Import Verification running from: {REPO_ROOT}")
    
    # Collect all python files
    py_files = []
    for folder in ["backend", "tests"]:
        folder_path = REPO_ROOT / folder
        if folder_path.exists():
            for root, _, files in os.walk(folder_path):
                for f in files:
                    if f.endswith(".py"):
                        py_files.append(Path(root) / f)

    # Include root .py files if any
    for f in REPO_ROOT.glob("*.py"):
        py_files.append(f)

    print(f"[*] Found {len(py_files)} Python files to analyze.")

    dynamic_import_errors = []
    symbol_errors = []
    syntax_errors = []

    # 1. Dynamic Import Check
    print("\n--- 1. Dynamic Import Check ---")
    for file_path in py_files:
        rel_path = file_path.relative_to(REPO_ROOT)
        # Avoid running pytest files directly as modules if they depend on pytest runner
        # But we still test importing them
        parts = list(rel_path.parts)
        if parts[-1].endswith(".py"):
            parts[-1] = parts[-1][:-3]
        mod_name = ".".join(parts)

        try:
            importlib.import_module(mod_name)
            print(f"  [OK] import {mod_name}")
        except Exception as e:
            err_msg = f"{mod_name} ({rel_path}): {type(e).__name__} - {e}"
            print(f"  [FAIL] {err_msg}")
            dynamic_import_errors.append((mod_name, str(rel_path), str(e), traceback.format_exc()))

    # 2. Static AST Import & Symbol Existence Check
    print("\n--- 2. Static AST Import & Symbol Resolution Check ---")
    for file_path in py_files:
        rel_path = file_path.relative_to(REPO_ROOT)
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()
            tree = ast.parse(content, filename=str(file_path))
        except SyntaxError as se:
            syntax_errors.append((str(rel_path), f"Line {se.lineno}: {se.msg}"))
            continue

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    try:
                        importlib.import_module(alias.name)
                    except ModuleNotFoundError:
                        # Allow optional third-party packages if handled
                        symbol_errors.append((str(rel_path), node.lineno, f"Module '{alias.name}' not found"))
                    except Exception as e:
                        # Other import issues
                        pass

            elif isinstance(node, ast.ImportFrom):
                if node.level == 0 and node.module:
                    # Check internal or external module
                    mod_name = node.module
                    try:
                        mod = importlib.import_module(mod_name)
                        for alias in node.names:
                            if alias.name != "*":
                                if not hasattr(mod, alias.name):
                                    symbol_errors.append((
                                        str(rel_path),
                                        node.lineno,
                                        f"Symbol '{alias.name}' does not exist in module '{mod_name}'"
                                    ))
                    except ModuleNotFoundError as mnf:
                        # Only flag if it's within our repository
                        if mod_name.startswith("backend") or mod_name.startswith("tests"):
                            symbol_errors.append((
                                str(rel_path),
                                node.lineno,
                                f"Module '{mod_name}' not found: {mnf}"
                            ))
                    except Exception:
                        pass

    # Summary
    print("\n==================================================")
    print("                VERIFICATION SUMMARY              ")
    print("==================================================")
    total_issues = len(dynamic_import_errors) + len(symbol_errors) + len(syntax_errors)

    if syntax_errors:
        print(f"\n[!] Syntax Errors ({len(syntax_errors)}):")
        for f, err in syntax_errors:
            print(f"    - {f}: {err}")

    if dynamic_import_errors:
        print(f"\n[!] Dynamic Import Failures ({len(dynamic_import_errors)}):")
        for mod, f, err, _ in dynamic_import_errors:
            print(f"    - {mod} in {f}: {err}")

    if symbol_errors:
        print(f"\n[!] Symbol Resolution Failures ({len(symbol_errors)}):")
        for f, line, err in symbol_errors:
            print(f"    - {f} (line {line}): {err}")

    if total_issues == 0:
        print(f"\n[SUCCESS] 0 Import Errors! All {len(py_files)} files cleanly imported & verified.")
        return 0
    else:
        print(f"\n[FAILURE] Found {total_issues} total import/symbol issue(s).")
        return 1

if __name__ == "__main__":
    sys.exit(check_all_imports())
