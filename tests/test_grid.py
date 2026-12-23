import importlib.util
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("grid", ROOT / "scripts" / "grid.py")
grid = importlib.util.module_from_spec(spec)
spec.loader.exec_module(grid)


class GridTest(unittest.TestCase):
    def test_matches_reference_a0(self):
        """参考图标注：A0，36 pt 基线与间距，页边距 47.197 pt。"""
        w, h, unit = grid.parse_size("A0")
        g = grid.compute(w, h, 4, 4, 36)
        self.assertEqual((unit, g["lines_total"], g["lines_per_row"]), ("pt", 91, 22))
        self.assertAlmostEqual(g["margin"], 47.197, places=3)

    def test_grid_fills_page_exactly(self):
        for size in ("A3", "B1", "Letter", "1080x1350px", "1440x900px", "390x844px"):
            for cols in (4, 6, 12):
                for rows in (4, 6, 8):
                    for gutter in (1, 2):
                        w, h, _ = grid.parse_size(size)
                        g = grid.compute(w, h, cols, rows, 9, gutter)
                        self.assertAlmostEqual(g["x"][-1] + g["column"] + g["margin"], w)
                        self.assertAlmostEqual(g["y"][-1] + g["row"] + g["margin"], h)
                        self.assertGreaterEqual(g["margin"], 9 - 1e-9)

    def test_landscape_swaps(self):
        self.assertGreater(*grid.parse_size("A4", landscape=True)[:2])

    def test_bad_input(self):
        for args in (["A9", "--baseline", "10"], ["100x100px", "--baseline", "60"], ["A4", "--baseline", "0"]):
            with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
                self.assertEqual(grid.main(args), 2)


if __name__ == "__main__":
    unittest.main()
