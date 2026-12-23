# AI Style Design

一个给 Claude 用的设计 skill，以国际化设计和英文排版为主：从 26 种国际设计风格、瑞士网格方法和近年获奖作品里学方法，混合出不落俗套的海报、UI、网页和品牌视觉，并用作品记录减少重复。

*A Claude skill for English-first, international design. It mixes methods from 26 design styles, Swiss grid systems and recent award-winning work, and keeps a design log to avoid repeating itself. Instructions are in Chinese.*

## 它怎么工作

1. 读取你的作品记录，了解做过什么、你喜欢什么、不要什么、给过哪些参考。
2. 看几件近年获奖作品和历史作品，每件只借一处。
3. 提出三个不同的方向，说明取舍，等你选择。
4. 由基线推导网格，制作、渲染成图、叠上网格检查并修改。
5. 把结果和你的评价写回记录，下次避开重复。

每个方向由三个角色组成：**骨架**（版式）、**声音**（字体）、**点缀**（颜色或装饰），分别来自不同年代的风格。

## 安装

**Claude Code**

```bash
git clone https://github.com/Blu3524/ai-style-design.git ~/.claude/skills/ai-style-design
```

**Claude 应用**：把整个文件夹压缩成 zip，在 skill 管理页面上传。能否上传取决于你的账号或组织设置。

## 使用

直接说需求就行，例如：

- Design a poster for our library's late opening hours
- 这个 App 首页太像模板了，换个有性格的方向
- 这是我喜欢的几张海报，学一下再帮我做

## 作品记录

记录是一个 `design-log.json` 文件，由你保管。没有它，skill 就不会积累经验。查重工具只需要 Python 3，不用安装其他东西：

```bash
python3 scripts/style_log.py init                 # 新建记录
python3 scripts/style_log.py suggest              # 推荐没用过的搭配
python3 scripts/style_log.py check a.json b.json  # 与历史作品比对
python3 scripts/style_log.py add a.json           # 存入记录
python3 scripts/style_log.py feedback w001 --rating 4 --keep "巨大的标题"
python3 scripts/style_log.py learn-ref --title "作品名" --rule "学到的规则"
```

相似度综合风格、字体、版式、配色和记忆点。0.60 以上建议重做，0.45 到 0.60 建议微调。

## 网格工具

先定基线，再让页边距吸收余数，每一格都是基线的整数倍：

```bash
python3 scripts/grid.py A0 --cols 4 --rows 4 --baseline 36                       # 页边距 47.197 pt
python3 scripts/grid.py 1440x900px --cols 12 --rows 6 --baseline 8 --gutter 3 --css
python3 scripts/grid.py 1080x1350px --cols 6 --rows 8 --baseline 15 --svg grid.svg
```

## 文件

| 位置 | 内容 |
|---|---|
| `SKILL.md` | 工作流程 |
| `references/styles.md` | 26 种国际风格的突出点、字体、排版、色彩和禁忌 |
| `references/studies.md` | 参考研究：The Swiss Grid 展览、瑞士网格图、国际设计日海报 |
| `references/grid.md` | 网格的推导、使用和打破 |
| `references/mixing.md` | 风格搭配方法 |
| `references/craft.md` | 英文字体与排版细节、版式、色彩、完稿检查 |
| `references/cjk.md` | 中文设计附录，只在需要时使用 |
| `references/sources.md` | 设计网站清单和读取方法 |
| `references/vocab.json` | 查重脚本使用的词表 |
| `scripts/style_log.py` | 作品记录与查重 |
| `scripts/grid.py` | 网格计算 |
| `tests/` | 脚本测试：`python3 -m unittest discover -s tests` |

## 局限

- skill 不会自己学习，积累全靠作品记录。
- 低相似度只代表与你的记录不重复，不保证世界上没有类似的作品。
- 相似度权重和阈值是经验设定，没有经过大规模验证。
- 风格库的年代是通行说法，色值是按整体印象拟定的，不是从原作取样。
- 参考网站的读取情况测试于 2026-12-22，之后可能变化。
