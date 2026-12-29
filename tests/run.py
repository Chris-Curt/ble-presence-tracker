"""Run the dependency-free test suite with python3 tests/run.py."""
from pathlib import Path
import runpy
import unittest

suite = unittest.TestSuite()
for file in sorted(Path(__file__).parent.glob("test_*.py")):
    for name, function in runpy.run_path(str(file)).items():
        if name.startswith("test_"):
            suite.addTest(unittest.FunctionTestCase(function))
result = unittest.TextTestRunner(verbosity=2).run(suite)
raise SystemExit(0 if result.wasSuccessful() else 1)
