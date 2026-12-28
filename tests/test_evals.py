import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.resolve()))

from ada_turbo.evals import run_eval_suite


class TestEvals(unittest.TestCase):
    def test_all_builtin_outputs_pass_eval_suite(self):
        result = run_eval_suite()
        self.assertTrue(result["passed"], f"Eval failures: {result['failures']}")
        self.assertEqual(result["checked"], 52)


if __name__ == "__main__":
    unittest.main()
