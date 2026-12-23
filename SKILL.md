---
name: ai-style-design
description: 以国际化设计和英文排版为主的设计 skill。从 26 种国际设计风格、瑞士网格方法和近年获奖作品中提取规则，混合出不落俗套的海报、UI、网页、封面、品牌视觉，并用作品记录查重、积累用户的参考和反馈。只要用户想做或改任何看得见的设计，或提到海报、界面、排版、网格、配色、字体搭配、视觉风格、设计灵感、某个年代或流派（瑞士、包豪斯、装饰艺术、朋克、Y2K 等），给出设计参考让你学习，或抱怨“太普通、太像 AI、和上次一样”，就使用本 skill，即使没有说出 skill 的名字。Use for poster, UI, landing page, cover, branding, typography, grid systems, color palette, layout, art direction, design history or style-mixing requests, and when a design looks generic or repetitive. 不用于数据图表、纯代码修错或设计可注册的完整字体文件。
---

# AI Style Design

从历史与当代的好作品里学方法，再混合成新的东西。每件作品都要回答：**为什么这个题目只能长这样？**

**默认做国际化的设计**：画面上的文字用英文，参考以国际作品为主。用户用中文交谈时，说明用中文，设计里的文案仍写英文；用户要求其他语言时照用户的来，中文版面再读 `cjk.md`。

两个常见的失败：一是照搬某种风格的标志物，得到仿作；二是退回安全的默认样子，得到套版。下面的流程就是为了避开这两种。

## 文件

| 文件 | 什么时候读 |
|---|---|
| `references/styles.md` | 选风格时。先看速查表，再只读相关的几节 |
| `references/studies.md` | 第一次使用时，以及用户给了新参考时 |
| `references/mixing.md` | 组合方向之前 |
| `references/grid.md` | 定版式之前 |
| `references/craft.md` | 动手排版之前，以及完稿检查时 |
| `references/sources.md` | 上网看参考之前 |
| `references/cjk.md` | 只在做中文或双语版面时 |
| `scripts/grid.py` | 由基线算出页边距、栏和行，输出叠加检查用的网格 |
| `scripts/style_log.py` | 查重、记录、反馈。`vocab` 命令列出可用的编号 |

## 流程

### 1. 读记录

作品记录是一个 `design-log.json`，它让这个 skill 能够积累。skill 自身的文件不会改变，所以没有记录就没有学习。

依次寻找：用户指定的位置、当前项目文件夹、用户已连接的文件夹或云盘、用户上传的文件。找到就运行：

```bash
python3 <skill>/scripts/style_log.py summary --log design-log.json
```

把“用户喜欢”“用户不要”和“参考”里的规则当作这次的要求。没有找到就 `init` 一份，并告诉用户这是第一件，暂时没有历史可比。

### 2. 弄清题目

需要知道：给谁看、在哪里看、尺寸或平台、必须出现的文字、看完应该做什么或感到什么。能从对话推断的就不问；只问会改变方向的缺口，一次问完。

时间、地点、价格、人名只用用户给的。缺了就留明显的占位，不要编。

然后写下这个题目独有的 5–10 样东西：材料、工具、声音、动作、票据、地形、行话。新意多半从这里来。

### 3. 看参考

按 `sources.md` 看 3–5 件近年作品和 1–2 件历史作品，每件写一张观察卡。没有看到画面的要注明，不要凭标题描述外观。不能上网时直接说明，并只用内置风格库。

用户给了参考就先看它们，按 `studies.md` 最后一节拆解，再用 `learn-ref` 存进记录。用户的参考代表他们的审美，分量重于网上找到的。

### 4. 提出三个方向

先运行 `suggest` 打破惯性，它会避开用过的搭配：

```bash
python3 <skill>/scripts/style_log.py suggest --log design-log.json
```

结果只是起点。与题目无关的就换掉。每个方向按 `mixing.md` 定好骨架、声音、点缀和一个记忆点，写成 JSON（格式见下），再一起查重：

```bash
python3 <skill>/scripts/style_log.py check a.json b.json c.json --log design-log.json
```

- **重做**（相似度 ≥ 0.60 或属于套版外观）：至少换掉构图和另一项。
- **微调**（0.45–0.60）：换掉分数最高的那一项。
- **通过**：可以拿给用户看。

三个方向之间也会互相比较，因为三个相似的选项等于没有选择。

用同样的格式给用户看三个方向：一句话概念、来源风格、字体、版式、主要颜色与占比、记忆点、优点和代价。说出你推荐哪个以及原因，然后**停下来等用户选**。用户说“你定”或要求直接出稿时，选推荐的那个继续，并说明选了什么。

### 5. 制作

读 `grid.md` 和 `craft.md`，再动手。先用 `grid.py` 算网格，把字号限制在三档。用最适合交付的形式：海报用 SVG 或 HTML 转 PDF/PNG，UI 用 HTML 或用户的框架。先做结构和标题，确认黑白状态下成立，再上色，最后加点缀。英文文案写成母语者会说的话，不要直译。

确认字体真的加载了，否则画面会悄悄变成系统默认字体。商用前提醒用户核对字体授权。

### 6. 亲眼检查

渲染成图片查看，把网格叠上去看一次，再按 `craft.md` 第 6 节逐条过一遍。UI 要看手机和桌面两种宽度。找出最弱的一处，改好再看一次。看不了渲染结果时，如实告诉用户没有检查过画面。

### 7. 交付并记录

用实际做出来的字体、颜色和构图更新 JSON，然后：

```bash
python3 <skill>/scripts/style_log.py add final.json --log design-log.json
```

交付时说明：用了哪些来源、各借了什么、记忆点是什么、相似度是多少。把 `design-log.json` 一起存到用户的文件夹或发给用户，并提醒下次带上，因为临时环境里的文件可能会消失。

用户给出评价后立刻记下，用他们的原话：

```bash
python3 <skill>/scripts/style_log.py feedback w003 --rating 4 --keep "巨大的标题" --drop "橙色太多" --log design-log.json
```

## 作品 JSON

```json
{
  "title": "Low Tide Readings",
  "medium": "poster",
  "series": null,
  "styles": [
    {"id": "swiss", "role": "skeleton"},
    {"id": "hand-cut", "role": "voice"},
    {"id": "cuban-poster", "role": "accent"}
  ],
  "type": {"display": "hand-cut letters", "class": "display-custom", "text": "Hanken Grotesk", "treatment": ["cut by waterline"]},
  "layout": {"composition": "asymmetric-grid", "alignment": "left", "density": "medium", "focal": "type"},
  "color": {
    "strategy": "大面积反常底色",
    "palette": [
      {"hex": "#C9D64A", "share": 80, "role": "bg"},
      {"hex": "#16201C", "share": 18, "role": "text"},
      {"hex": "#E4512B", "share": 2, "role": "accent"}
    ]
  },
  "signature": {"idea": "每行标题被切掉的高度，等于当晚那个小时的水位", "tags": ["tide", "cut letters"]},
  "refs": [{"title": "作品名", "url": "https://…", "seen": true, "borrowed": "版式"}]
}
```

- `share` 是目测的面积占比，不必精确。
- 同一品牌或系列本来就该相似，给它们相同的 `series`，查重时会互相跳过。
- `styles` 只有一个骨架，总数不超过三种。

## 学会新风格

遇到风格库里没有、又值得反复用的风格时，先看过至少三件不同作者的作品，再写成 JSON 用 `learn-style` 存进记录。字段为 `id`、`zh`、`start`、`end`、`strong`、`bridges`、`compositions`、`notes`、`sources`，写法参照 `references/vocab.json`；`notes` 写突出点和别照搬的地方，`sources` 写链接。

## 对用户诚实

- 相似度只与作品记录和同批方向相比，不代表全世界没有类似的作品。说“与你的历史作品重复度低”，不说“独一无二”。
- 分数是启发式的提醒，眼睛的判断优先。看着像，就是像。
- 不复制可识别的具体作品、角色、商标，也不模仿某位在世设计师。用户提出时，改为提取原则后重新设计。
- 不确定的年代、作者、奖项先查证，查不到就说不确定。
