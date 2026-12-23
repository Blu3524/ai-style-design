import copy
import importlib.util
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("style_log", ROOT / "scripts" / "style_log.py")
sl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sl)

BASE = {
    "title": "A", "medium": "poster",
    "styles": [{"id": "swiss", "role": "skeleton"}, {"id": "art-nouveau", "role": "voice"}],
    "type": {"display": "Federo", "class": "display-custom", "treatment": ["曲线"]},
    "layout": {"composition": "modular-grid", "alignment": "left", "density": "sparse", "focal": "type"},
    "color": {"palette": [{"hex": "#C9D64A", "share": 80, "role": "bg"},
                          {"hex": "#16201C", "share": 20, "role": "text"}]},
    "signature": {"idea": "叶脉生成网格", "tags": ["叶脉"]},
}
OTHER = {
    "title": "B", "medium": "ui",
    "styles": [{"id": "dada", "role": "skeleton"}, {"id": "y2k", "role": "voice"}],
    "type": {"display": "Krona One", "class": "extended"},
    "layout": {"composition": "scattered-collage", "alignment": "mixed", "density": "dense", "focal": "photo"},
    "color": {"palette": [{"hex": "#1E2A44", "share": 70, "role": "bg"},
                          {"hex": "#F3E7CF", "share": 20, "role": "text"},
                          {"hex": "#E4512B", "share": 10, "role": "accent"}]},
    "signature": {"idea": "收据拼成地图", "tags": ["收据"]},
}


def variant(**kw):
    w = copy.deepcopy(BASE)
    w.update(kw)
    return w


class StyleLogTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.log = str(Path(self.dir.name) / "log.json")

    def put(self, w, name="w.json"):
        p = Path(self.dir.name) / name
        p.write_text(json.dumps(w, ensure_ascii=False), encoding="utf-8")
        return str(p)

    def run_cli(self, *args):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = sl.main([*args, "--log", self.log])
        return code, out.getvalue() + err.getvalue()

    def test_identical_is_one_and_symmetric(self):
        w = variant(styles=BASE["styles"] + [{"id": "plakatstil", "role": "accent"}])
        self.assertAlmostEqual(sl.similarity(w, w)[0], 1.0)
        self.assertAlmostEqual(sl.similarity(BASE, OTHER)[0], sl.similarity(OTHER, BASE)[0])

    def test_recolor_only_needs_redo(self):
        self.run_cli("add", self.put(BASE))
        code, out = self.run_cli("check", self.put(variant(title="换色", color=OTHER["color"])))
        self.assertEqual(code, 1, out)
        self.assertIn("重做", out)

    def test_different_work_passes(self):
        self.run_cli("add", self.put(BASE))
        code, out = self.run_cli("check", self.put(OTHER))
        self.assertEqual(code, 0, out)
        self.assertIn("通过", out)

    def test_siblings_are_compared_without_history(self):
        code, _ = self.run_cli("check", self.put(BASE, "a.json"), self.put(variant(title="A2"), "b.json"))
        self.assertEqual(code, 1)

    def test_same_series_is_skipped(self):
        self.run_cli("add", self.put(variant(series="s1")))
        code, _ = self.run_cli("check", self.put(variant(title="续作", series="s1")))
        self.assertEqual(code, 0)

    def test_template_look_flagged_with_empty_log(self):
        w = variant(type={"display": "Lora", "class": "transitional-serif"},
                    color={"palette": [{"hex": "#F4F0E6", "share": 85, "role": "bg"},
                                       {"hex": "#1F1B16", "share": 10, "role": "text"},
                                       {"hex": "#C8643C", "share": 5, "role": "accent"}]})
        code, out = self.run_cli("check", self.put(w))
        self.assertEqual(code, 1)
        self.assertIn("套版外观", out)

    def test_contrast(self):
        self.assertAlmostEqual(sl.contrast("#000000", "#FFFFFF"), 21, places=1)
        w = variant(color={"palette": [{"hex": "#FFFFFF", "share": 90, "role": "bg"},
                                       {"hex": "#FFE800", "share": 10, "role": "text"}]})
        self.assertIn("对比度", self.run_cli("check", self.put(w))[1])

    def test_bad_input_is_explained(self):
        w = variant(layout={**BASE["layout"], "composition": "modular-grids"})
        code, out = self.run_cli("check", self.put(w))
        self.assertEqual(code, 2)
        self.assertIn("modular-grid", out)
        Path(self.dir.name, "x.json").write_text("{", encoding="utf-8")
        self.assertEqual(self.run_cli("check", str(Path(self.dir.name, "x.json")))[0], 2)

    def test_feedback_shows_in_summary(self):
        self.run_cli("add", self.put(BASE))
        self.assertEqual(self.run_cli("feedback", "w001", "--rating", "4", "--drop", "橙色太多")[0], 0)
        self.assertIn("橙色太多", self.run_cli("summary")[1])
        self.assertEqual(self.run_cli("feedback", "w999", "--rating", "4")[0], 2)

    def test_suggest_avoids_used_pairs(self):
        self.run_cli("add", self.put(BASE))
        for seed in range(60):
            code, out = self.run_cli("suggest", "--seed", str(seed))
            self.assertEqual(code, 0)
            self.assertEqual(out.count("骨架"), 3, out)
            self.assertFalse(any("(swiss)  声音 新艺术" in l for l in out.splitlines()))

    def test_learn_style_then_use(self):
        s = {"id": "risograph", "zh": "孔版印刷", "start": 2010, "end": 2026, "strong": ["color"],
             "bridges": ["flat"], "compositions": ["layered-depth"], "notes": "叠印", "sources": ["https://example.com"]}
        self.assertEqual(self.run_cli("learn-style", self.put(s, "s.json"))[0], 0)
        w = variant(styles=[{"id": "risograph", "role": "skeleton"}])
        self.assertEqual(self.run_cli("add", self.put(w))[0], 0)

    def test_regional_styles_are_opt_in(self):
        runs = lambda *x: "".join(self.run_cli("suggest", "--seed", str(i), *x)[1] for i in range(80))
        self.assertNotIn("song-woodblock", runs())
        self.assertIn("song-woodblock", runs("--regional"))

    def test_reference_rules_accumulate(self):
        for rule in ("主角决定栏线", "时间右对齐", "时间右对齐"):
            self.assertEqual(self.run_cli("learn-ref", "--title", "Olivetti", "--rule", rule)[0], 0)
        out = self.run_cli("summary")[1]
        self.assertIn("参考《Olivetti》：主角决定栏线；时间右对齐\n", out)

    def test_old_log_without_references_still_loads(self):
        Path(self.log).write_text('{"version": 1, "works": []}', encoding="utf-8")
        self.assertEqual(self.run_cli("summary")[0], 0)

    def test_init_keeps_existing_log(self):
        self.run_cli("add", self.put(BASE))
        self.run_cli("init")
        self.assertEqual(len(json.loads(Path(self.log).read_text(encoding="utf-8"))["works"]), 1)

    def test_docs_match_vocab(self):
        import re
        vocab = json.loads((ROOT / "references" / "vocab.json").read_text(encoding="utf-8"))
        for name, regional in (("styles.md", False), ("cjk.md", True)):
            text = (ROOT / "references" / name).read_text(encoding="utf-8")
            self.assertEqual(set(re.findall(r"^## .*（([a-z0-9-]+)）", text, re.M)),
                             {s["id"] for s in vocab["styles"] if s.get("regional", False) == regional})
        example = re.search(r"```json\n(.*?)```", (ROOT / "SKILL.md").read_text(encoding="utf-8"), re.S).group(1)
        self.assertEqual(self.run_cli("add", self.put(json.loads(example)))[0], 0)


if __name__ == "__main__":
    unittest.main()
