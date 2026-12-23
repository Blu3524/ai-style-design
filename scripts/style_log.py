#!/usr/bin/env python3
"""作品记录与查重。只用 Python 标准库。

用法（--log 默认 ./design-log.json）：
  style_log.py init
  style_log.py summary
  style_log.py suggest [-n 3] [--seed 7] [--regional]
  style_log.py check A.json [B.json C.json]
  style_log.py add A.json
  style_log.py feedback ID --rating 1-5 [--keep 文字] [--drop 文字]
  style_log.py learn-style STYLE.json
  style_log.py learn-ref --title 名称 --rule 可复用的规则 [--url 链接] [--unseen]
  style_log.py vocab
退出码：0 通过，1 需要重做，2 输入有误。
"""
import argparse
import datetime
import difflib
import json
import math
import random
import re
import sys
from collections import Counter
from pathlib import Path

VOCAB_PATH = Path(__file__).resolve().parent.parent / "references" / "vocab.json"
WEIGHTS = {"styles": 0.25, "type": 0.20, "layout": 0.25, "color": 0.20, "signature": 0.10}
REDO, TWEAK = 0.60, 0.45
RECENT = 3  # 连续几件作品用同一构图就提醒
OVERUSED = {"inter", "poppins", "montserrat", "roboto", "space grotesk", "playfair display",
            "bebas neue", "fraunces", "instrument serif", "dm serif display"}
SERIFS = {"old-style-serif", "transitional-serif", "didone"}


class InputError(Exception):
    pass


# ---------- 读写 ----------
def read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise InputError(f"找不到文件：{path}")
    except json.JSONDecodeError as e:
        raise InputError(f"{path} 不是有效的 JSON：第 {e.lineno} 行，{e.msg}")


def load_log(path, must_exist=False):
    if not Path(path).exists():
        if must_exist:
            raise InputError(f"还没有作品记录：{path}。先运行 init，或让用户提供以前的记录。")
        return {"version": 1, "works": [], "learned_styles": [], "references": []}
    log = read_json(path)
    if not isinstance(log, dict) or not isinstance(log.get("works"), list):
        raise InputError(f"{path} 不是作品记录文件")
    log.setdefault("learned_styles", [])
    log.setdefault("references", [])
    return log


def save_log(path, log):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(log, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(p)


def load_vocab(log):
    v = read_json(VOCAB_PATH)
    v["styles"] = {s["id"]: s for s in v["styles"] + log["learned_styles"]}
    return v


# ---------- 校验 ----------
def need(value, allowed, field, errors):
    if value not in allowed:
        near = difflib.get_close_matches(str(value), list(allowed), n=2)
        tip = f"，是否想用 {' / '.join(near)}" if near else ""
        errors.append(f"{field} 的值 {value!r} 不在词表里{tip}")


def validate(w, v, name="作品"):
    e = []
    if not isinstance(w, dict):
        raise InputError(f"{name}：最外层应为对象")
    for k in ("title", "medium", "styles", "type", "layout", "color", "signature"):
        if not w.get(k):
            e.append(f"缺少 {k}")
    if e:
        raise InputError(f"{name}：" + "；".join(e))
    for s in w["styles"]:
        need(s.get("id"), v["styles"], "styles.id", e)
        need(s.get("role"), v["roles"], "styles.role", e)
    roles = Counter(s.get("role") for s in w["styles"])
    if roles["skeleton"] != 1:
        e.append("styles 里要有且只有一个 skeleton（骨架）")
    if len(w["styles"]) > 3:
        e.append("styles 最多三种，再多就没有主次")
    t, l = w["type"], w["layout"]
    if not t.get("display"):
        e.append("缺少 type.display")
    need(t.get("class"), v["type_classes"], "type.class", e)
    need(l.get("composition"), v["compositions"], "layout.composition", e)
    need(l.get("alignment"), v["alignments"], "layout.alignment", e)
    need(l.get("density"), v["densities"], "layout.density", e)
    need(l.get("focal"), v["focals"], "layout.focal", e)
    pal = w["color"].get("palette") or []
    if len(pal) < 2:
        e.append("color.palette 至少两种颜色")
    for c in pal:
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", str(c.get("hex", ""))):
            e.append(f"颜色 {c.get('hex')!r} 应写成 #RRGGBB")
        if not isinstance(c.get("share"), (int, float)) or c["share"] <= 0:
            e.append(f"颜色 {c.get('hex')!r} 缺少面积占比 share")
    if not any(c.get("role") == "bg" for c in pal) or not any(c.get("role") == "text" for c in pal):
        e.append("color.palette 要标出 role 为 bg 和 text 的颜色")
    if not w["signature"].get("idea") or not w["signature"].get("tags"):
        e.append("signature 要有 idea 和 tags")
    if e:
        raise InputError(f"{name}：" + "；".join(e))


# ---------- 颜色 ----------
def lin(hexs):
    out = []
    for i in (1, 3, 5):
        c = int(hexs[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return out


def oklab(hexs):
    r, g, b = lin(hexs)
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    return (0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
            1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
            0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s)


def lch(hexs):
    L, a, b = oklab(hexs)
    return L, math.hypot(a, b), math.degrees(math.atan2(b, a)) % 360


def contrast(h1, h2):
    y = [0.2126 * r + 0.7152 * g + 0.0722 * b for r, g, b in (lin(h1), lin(h2))]
    return (max(y) + 0.05) / (min(y) + 0.05)


def palette_similarity(p, q):
    """按面积搬运颜色的平均距离（贪心近似），距离越小越像。"""
    def norm(x):
        total = sum(c["share"] for c in x)
        return [[oklab(c["hex"]), c["share"] / total] for c in x]
    a, b = norm(p), norm(q)
    pairs = sorted((math.dist(x[0], y[0]), i, j) for i, x in enumerate(a) for j, y in enumerate(b))
    cost = 0.0
    for d, i, j in pairs:
        m = min(a[i][1], b[j][1])
        cost += m * d
        a[i][1] -= m
        b[j][1] -= m
    return max(0.0, 1 - cost / 0.35)


# ---------- 相似度 ----------
def jaccard(a, b):
    a, b = set(a), set(b)
    return len(a & b) / len(a | b) if a | b else 0.0


def low(x):
    return str(x or "").strip().lower()


def similarity(a, b):
    ra, rb = ({s["role"]: s["id"] for s in w["styles"]} for w in (a, b))
    part = {"skeleton": 0.45, "voice": 0.35, "accent": 0.20}
    exact = sum(p for r, p in part.items() if ra.get(r) and ra.get(r) == rb.get(r))
    styles = max(exact, 0.6 * jaccard(ra.values(), rb.values()))
    ta, tb = a["type"], b["type"]
    typ = (0.5 * (low(ta["display"]) == low(tb["display"])) + 0.3 * (ta["class"] == tb["class"])
           + 0.2 * jaccard(map(low, ta.get("treatment", [])), map(low, tb.get("treatment", []))))
    la, lb = a["layout"], b["layout"]
    lay = (0.55 * (la["composition"] == lb["composition"]) + 0.15 * (la["alignment"] == lb["alignment"])
           + 0.10 * (la["density"] == lb["density"]) + 0.20 * (la["focal"] == lb["focal"]))
    parts = {"styles": styles, "type": typ, "layout": lay,
             "color": palette_similarity(a["color"]["palette"], b["color"]["palette"]),
             "signature": jaccard(map(low, a["signature"]["tags"]), map(low, b["signature"]["tags"]))}
    return sum(WEIGHTS[k] * x for k, x in parts.items()), parts


NAMES = {"styles": "风格组合", "type": "字体", "layout": "版式", "color": "配色", "signature": "记忆点"}


def template_looks(w):
    """常见的 AI 套版外观。记录为空时，这是唯一的参照。来自经验判断，不是统计结论。"""
    pal = w["color"]["palette"]
    bgL, bgC, bgH = lch(next(c for c in pal if c.get("role") == "bg")["hex"])
    vivid = [lch(c["hex"]) for c in pal if c.get("role") != "bg" and lch(c["hex"])[1] > 0.09]
    display, cls, out = low(w["type"]["display"]), w["type"]["class"], []
    if bgL > 0.9 and 0.008 < bgC < 0.06 and 50 < bgH < 110 and cls in SERIFS and any(20 < h < 60 for _, _, h in vivid):
        out.append("米色底、衬线大标题、陶土色点缀")
    if bgL < 0.27 and bgC < 0.05 and len(vivid) == 1:
        out.append("近黑底配单一荧光或亮色点缀")
    if bgL > 0.95 and any(270 < h < 315 for _, _, h in vivid) and cls in {"geometric-sans", "grotesque"}:
        out.append("白底、紫色主色、中性无衬线")
    soft = [f"标题字体 {w['type']['display']} 使用过于普遍，请确认有非用不可的理由"] if display in OVERUSED else []
    lay = w["layout"]
    if bgL > 0.95 and not vivid and cls in {"grotesque", "geometric-sans"} and lay["density"] == "sparse" and lay["focal"] == "type":
        soft.append("白底、黑色无衬线、大量留白：容易成为瑞士风格的空壳，请确认比例、尺寸或图形来自内容")
    return out, soft


def check_one(w, log, others):
    series = w.get("series")
    pool = [x for x in log["works"] if not (series and x.get("series") == series)]
    scored = sorted(((*similarity(w, x), x["title"]) for x in pool + others), key=lambda r: -r[0])
    looks, notes = template_looks(w)
    score, parts, title = scored[0] if scored else (0.0, None, None)
    verdict = "redo" if score >= REDO or looks else "tweak" if score >= TWEAK else "pass"
    recent = [x["layout"]["composition"] for x in pool[-RECENT:]]
    if len(recent) == RECENT and set(recent) == {w["layout"]["composition"]}:
        notes.append(f"最近 {RECENT} 件都用了同一构图，建议换一种")
    pal = w["color"]["palette"]
    bg = next(c for c in pal if c.get("role") == "bg")["hex"]
    for c in pal:
        if c.get("role") == "text":
            r = contrast(c["hex"], bg)
            if r < 4.5:
                notes.append(f"文字 {c['hex']} 与底色 {bg} 对比度 {r:.1f}，低于正文所需的 4.5；只能用于大字（至少 3）")
                if r < 3 and verdict == "pass":
                    verdict = "tweak"
    refs = Counter(low(r.get("title")) for r in w.get("refs", []))
    if any(n > 1 for n in refs.values()):
        notes.append("同一件参考被借用了不止一处，请分散来源")
    return {"title": w["title"], "verdict": verdict, "score": round(score, 2), "closest": title,
            "parts": parts, "template_looks": looks, "notes": notes}


# ---------- 命令 ----------
def cmd_init(a):
    if Path(a.log).exists():
        load_log(a.log)
        print(f"记录已存在，未改动：{a.log}")
    else:
        save_log(a.log, load_log(a.log))
        print(f"已新建作品记录：{a.log}")


def cmd_summary(a):
    log = load_log(a.log)
    works = log["works"]
    print(f"作品 {len(works)} 件，自学风格 {len(log['learned_styles'])} 种，用户参考 {len(log['references'])} 件")
    for x in log["references"]:
        print(f"  参考《{x['title']}》：" + "；".join(x["rules"]))
    if not works:
        print("记录为空：查重只能对照套版外观，请更多依赖实际看过的参考作品。")
        return
    for label, get in (("骨架风格", lambda w: [s["id"] for s in w["styles"] if s["role"] == "skeleton"]),
                       ("构图", lambda w: [w["layout"]["composition"]]),
                       ("标题字体", lambda w: [w["type"]["display"]])):
        top = Counter(x for w in works for x in get(w)).most_common(5)
        print(f"{label}：" + "，".join(f"{k}×{n}" for k, n in top))
    print("最近三件：")
    for w in works[-3:]:
        print(f"  [{w['id']}] {w['title']}：{w['signature']['idea']}")
    for key, label in (("keep", "用户喜欢"), ("drop", "用户不要")):
        items = [f"{t}（{w['title']}）" for w in works for t in w.get("feedback", {}).get(key, [])]
        if items:
            print(f"{label}：" + "；".join(items))


def cmd_suggest(a):
    log = load_log(a.log)
    v = load_vocab(log)
    rng = random.Random(a.seed)
    used = Counter(s["id"] for w in log["works"] for s in w["styles"])
    comps = Counter(w["layout"]["composition"] for w in log["works"])
    pairs = {frozenset(s["id"] for s in w["styles"] if s["role"] != "accent") for w in log["works"]}
    disliked = Counter(s["id"] for w in log["works"] if w.get("feedback", {}).get("rating", 5) <= 2 for s in w["styles"])
    st = [s for s in v["styles"].values() if a.regional or not s.get("regional")]
    mid = lambda s: (s["start"] + s["end"]) / 2
    picks, seen_s, seen_c = [], set(), set()

    def draw(pool):
        return rng.choices(pool, [1 / (1 + 2 * used[s["id"]] + 2 * disliked[s["id"]]) for s in pool])[0]
    for _ in range(400):
        if len(picks) == a.n:
            break
        sk = draw([s for s in st if "layout" in s["strong"]])
        vo = draw([s for s in st if "type" in s["strong"]])
        ac = draw([s for s in st if {"color", "ornament"} & set(s["strong"])])
        ids = {sk["id"], vo["id"], ac["id"]}
        bridge = sorted(set(sk["bridges"]) & set(vo["bridges"]))
        if len(ids) < 3 or ids & seen_s or not bridge or abs(mid(sk) - mid(vo)) < 15:
            continue
        if frozenset((sk["id"], vo["id"])) in pairs:
            continue
        free = [c for c in sk["compositions"] if c not in seen_c]
        if not free:
            continue
        fewest = min(comps[c] for c in free)
        comp = rng.choice([c for c in free if comps[c] == fewest])
        seen_s |= ids
        seen_c.add(comp)
        picks.append((sk, vo, ac, bridge, comp))
    for i, (sk, vo, ac, bridge, comp) in enumerate(picks, 1):
        print(f"{i}. 骨架 {sk['zh']} ({sk['id']})  声音 {vo['zh']} ({vo['id']})  点缀 {ac['zh']} ({ac['id']})")
        print(f"   共同点 {', '.join(bridge)}；构图 {v['compositions'][comp]} ({comp})")
    if len(picks) < a.n:
        print(f"只找到 {len(picks)} 组没用过的搭配")
    print("这些只是起点：与任务内容无关的搭配要换掉。")


def cmd_check(a):
    log = load_log(a.log)
    v = load_vocab(log)
    works = [read_json(f) for f in a.files]
    for f, w in zip(a.files, works):
        validate(w, v, f)
    res = [check_one(w, log, works[:i] + works[i + 1:]) for i, w in enumerate(works)]
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        label = {"redo": "重做", "tweak": "微调", "pass": "通过"}
        for r in res:
            near = f"，最接近《{r['closest']}》" if r["closest"] else "，没有可比作品"
            print(f"[{label[r['verdict']]}] {r['title']}  相似度 {r['score']:.2f}{near}")
            if r["parts"] and r["score"] >= TWEAK:
                print("   " + "  ".join(f"{NAMES[k]} {x:.2f}" for k, x in r["parts"].items()))
            for t in r["template_looks"]:
                print(f"   套版外观：{t}")
            for n in r["notes"]:
                print(f"   提醒：{n}")
    return 1 if any(r["verdict"] == "redo" for r in res) else 0


def cmd_add(a):
    log = load_log(a.log)
    w = read_json(a.file)
    validate(w, load_vocab(log), a.file)
    today = datetime.date.today().isoformat()
    w.setdefault("date", today)
    ids = {x["id"] for x in log["works"]}
    if w.get("id") in ids:
        raise InputError(f"编号 {w['id']} 已在记录中")
    n = len(log["works"]) + 1
    while f"w{n:03d}" in ids:
        n += 1
    w.setdefault("id", f"w{n:03d}")
    log["works"].append(w)
    save_log(a.log, log)
    print(f"已记录 [{w['id']}] {w['title']}，共 {len(log['works'])} 件")


def cmd_feedback(a):
    log = load_log(a.log, must_exist=True)
    w = next((x for x in log["works"] if x["id"] == a.id), None)
    if not w:
        raise InputError(f"没有编号为 {a.id} 的作品")
    fb = w.setdefault("feedback", {"keep": [], "drop": []})
    if a.rating:
        fb["rating"] = a.rating
    fb.setdefault("keep", []).extend(a.keep)
    fb.setdefault("drop", []).extend(a.drop)
    save_log(a.log, log)
    print(f"已更新 [{w['id']}] {w['title']} 的反馈")


def cmd_learn(a):
    log = load_log(a.log)
    v = load_vocab(log)
    s, e = read_json(a.file), []
    for k in ("id", "zh", "start", "end", "strong", "bridges", "compositions", "notes", "sources"):
        if not s.get(k):
            e.append(f"缺少 {k}")
    for c in s.get("compositions", []):
        need(c, v["compositions"], "compositions", e)
    for x in s.get("strong", []):
        need(x, ("type", "layout", "color", "ornament"), "strong", e)
    if s.get("id") in v["styles"]:
        e.append(f"风格 {s['id']} 已存在")
    if e:
        raise InputError("；".join(e))
    log["learned_styles"].append(s)
    save_log(a.log, log)
    print(f"已学会新风格 {s['zh']} ({s['id']})")


def cmd_ref(a):
    log = load_log(a.log)
    x = next((x for x in log["references"] if low(x["title"]) == low(a.title)), None)
    if x is None:
        x = {"title": a.title, "url": a.url, "seen": not a.unseen, "rules": []}
        log["references"].append(x)
    x["url"] = a.url or x["url"]
    x["rules"] += [t for t in a.rule if t not in x["rules"]]
    save_log(a.log, log)
    print(f"已记下参考《{x['title']}》，共 {len(x['rules'])} 条规则")


def cmd_vocab(a):
    v = load_vocab(load_log(a.log))
    print("风格：" + "，".join(f"{s['id']} {s['zh']}" for s in v["styles"].values()))
    for k, label in (("compositions", "构图"), ("type_classes", "字体类别"), ("roles", "角色")):
        print(f"{label}：" + "，".join(f"{i} {z}" for i, z in v[k].items()))
    for k, label in (("alignments", "对齐"), ("densities", "疏密"), ("focals", "视觉焦点")):
        print(f"{label}：" + "，".join(v[k]))


def main(argv=None):
    p = argparse.ArgumentParser(description="作品记录与查重")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--log", default="design-log.json")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, fn in (("init", cmd_init), ("summary", cmd_summary), ("vocab", cmd_vocab)):
        sub.add_parser(name, parents=[common]).set_defaults(fn=fn)
    s = sub.add_parser("suggest", parents=[common])
    s.add_argument("-n", type=int, default=3)
    s.add_argument("--seed", type=int)
    s.add_argument("--regional", action="store_true", help="包含中文语境的地区风格")
    s.set_defaults(fn=cmd_suggest)
    s = sub.add_parser("check", parents=[common])
    s.add_argument("files", nargs="+")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_check)
    for name, fn in (("add", cmd_add), ("learn-style", cmd_learn)):
        s = sub.add_parser(name, parents=[common])
        s.add_argument("file")
        s.set_defaults(fn=fn)
    s = sub.add_parser("feedback", parents=[common])
    s.add_argument("id")
    s.add_argument("--rating", type=int, choices=range(1, 6))
    s.add_argument("--keep", action="append", default=[])
    s.add_argument("--drop", action="append", default=[])
    s.set_defaults(fn=cmd_feedback)
    s = sub.add_parser("learn-ref", parents=[common])
    s.add_argument("--title", required=True)
    s.add_argument("--rule", action="append", required=True)
    s.add_argument("--url", default="")
    s.add_argument("--unseen", action="store_true", help="没有看到画面")
    s.set_defaults(fn=cmd_ref)
    a = p.parse_args(argv)
    try:
        return a.fn(a) or 0
    except InputError as e:
        print(f"输入有误：{e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
