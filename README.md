# Excalidraw Visualizer

把中文口播文案、笔记、课程稿或产品讲解，转换成一张或多张可编辑的 Excalidraw 演示图。

它不是简单地把文字塞进图里，而是先判断内容关系，再决定应该画成流程图、对比图、分层图、总览信息图还是其他结构。生成前会先让用户确认内容大纲，生成后还会检查关系、文字和排版。

## 它解决什么问题

直接让 AI 绘图经常会遇到这些情况：

- 本来一张图能讲清楚，却被拆成多张图。
- 应该拆开的复杂内容，被强行塞进一张图。
- 文案关系与图形结构不匹配，例如把流程画成矩阵。
- 结果虽然能打开，但连线、文字或排版存在问题。

这个 Skill 把绘图过程变成一套相对稳定的工作流：

1. 判断使用单图总览还是多图拆解。
2. 提取核心主张、一级模块、关键关系和结论。
3. 先生成内容大纲供用户确认。
4. 根据内容关系选择合适的 Excalidraw 模板。
5. 生成可编辑的 `.excalidraw` 文件并完成视觉验收。

## 能做什么

- 中文口播文案配图
- 手绘白板讲解图
- 单图总览信息图
- 流程图、对比图、结构图和能力地图
- 多模块文案的分镜配图
- 可继续手动编辑的原生 Excalidraw 文件

## 安装

需要已安装 Git、Python 3，以及能够读取 `SKILL.md` 的 Codex 或其他 Agent。

以 Codex 为例，将仓库克隆到本地 Skills 目录：

```bash
mkdir -p ~/.codex/skills
git clone https://github.com/yan329689-bot/excalidraw-visualizer.git ~/.codex/skills/excalidraw-visualizer
```

重新启动或刷新 Agent，使其重新加载 Skills。

## 使用

把文案或文案链接交给 Agent，并明确调用这个 Skill，例如：

```text
使用 $excalidraw-visualizer，把这篇口播文案生成一张白板讲解图。
```

默认流程是：读取文案 → 判断单图或多图 → 提交内容大纲 → 用户确认 → 生成并验收 `.excalidraw` 文件。

生成脚本也可以单独运行：

```bash
python3 scripts/make_excalidraw_board.py \
  --input notes.md \
  --pattern overview-infographic \
  --output board.excalidraw
```

可用模板及节点限制见 [`references/visual-patterns.md`](references/visual-patterns.md)。

## 仓库结构

```text
excalidraw-visualizer/
├── SKILL.md
├── agents/openai.yaml
├── references/visual-patterns.md
└── scripts/make_excalidraw_board.py
```
