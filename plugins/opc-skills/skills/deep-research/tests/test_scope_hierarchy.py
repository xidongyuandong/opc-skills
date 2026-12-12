from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "validate_scope_hierarchy", ROOT / "scripts" / "validate_scope_hierarchy.py"
)
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)


class ScopeHierarchyTest(unittest.TestCase):
    def test_positive_and_pilot_only_negative(self):
        result = module.self_test()
        self.assertEqual(result["verdict"], "pass", result)


if __name__ == "__main__":
    unittest.main()
