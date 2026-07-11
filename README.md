# Excalidraw Visualizer

这是一个把中文文案变成 Excalidraw 讲解图的 Skill。

你只需要把口播文案、笔记或课程稿交给智能体，它会先理解内容，再选择合适的画法，生成可以继续编辑的 `.excalidraw` 文件。

## 能做什么

- 自动判断画一张图还是拆成多张图
- 根据内容选择流程图、对比图、结构图等合适形式
- 生成口播配图、白板讲解图和总览信息图
- 检查文字、连线和排版，减少 AI 绘图不稳定的问题
- 输出可编辑的 Excalidraw 文件

## 安装

### 方法一：发给智能体安装（推荐）

把下面这句话发给 Codex、Claude Code 等支持 Skills 的智能体：

```text
请安装这个 Skill：https://github.com/yan329689-bot/excalidraw-visualizer
请帮我安装并使用它。
```

### 方法二：用 NPX 安装

```bash
npx skills add yan329689-bot/excalidraw-visualizer
```
