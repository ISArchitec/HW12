from pathlib import Path


def load_tests(loader, tests, pattern):
    root = Path(__file__).resolve().parent
    if pattern in (None, "test*.py"):
        pattern = "*.py"
    for package in sorted(root.glob("*/__init__.py")):
        tests.addTests(loader.discover(str(package.parent), pattern, str(root.parent)))
    return tests
