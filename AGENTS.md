# AGENTS.md

npm-published Claude Code plugin — **reusable utility skills only**（不放完整工作流 skill）。No build/test/lint (doc-only repo).

> 简历全流程 skill（`amlei-resume` + `amlei-profile`）已拆到独立仓库 [amlei/amlei-resume](https://github.com/amlei/amlei-resume)。本仓只保留可复用 utility skill。

## Owned skills (`skills/`)

| Skill | Path | 用途 |
|-------|------|------|
| amlei-info-analyze | `skills/amlei-info-analyze/` | 信息素材的结构化分析：事实 / 观点 / 证据 / 矛盾 / 缺口 |
| amlei-outliner | `skills/amlei-outliner/` | 通用大纲梳理：3-5 个差异化方案，至少一个故事驱动方案 |
| amlei-academic-ref-retrieval | `skills/amlei-academic-ref-retrieval/` | 学术文献检索（arXiv / CNKI）|
| amlei-csdn-post | `skills/amlei-csdn-post/` | 本地 Markdown 发布到 CSDN |
| amlei-git-gh | `skills/amlei-git-gh/` | Git commit / push / PR 工作流 |
| amlei-industry-master | `skills/amlei-industry-master/` | 产业研究：双轴扫描、源文件交叉验证、经济杠杆诊断 / 四流验证 / 传导图谱 |
| amlei-info-video | `skills/amlei-info-video/` | 9:16 中文资讯视频：选题、旁白、TTS/ASR、盲字幕、合成与 QC |
| amlei-md2img | `skills/amlei-md2img/` | markdown → 图片长图 |
| amlei-podcast-edit | `skills/amlei-podcast-edit/` | 播客精剪：BaoCut 转写分析、重录口癖清理、停顿节奏、配乐闪避与音频母带 |
| amlei-podcast-outline | `skills/amlei-podcast-outline/` | 播客口播大纲与 Shownotes |
| amlei-story-generator | `skills/amlei-story-generator/` | 故事长文写作 |
| amlei-symbolist | `skills/amlei-symbolist/` | 软件 Logo 提示词设计 |
| amlei-theme-illustrator | `skills/amlei-theme-illustrator/` | 主题插画提示词设计 |
| amlei-video-publish-kit | `skills/amlei-video-publish-kit/` | 长视频投稿三件套：标题 / 简介 / 封面 |
| amlei-web-image-gen | `skills/amlei-web-image-gen/` | 网页版 AI 生图（豆包 doubao） |

## Versioning

`package.json` `version` 的变动只由用户明确指令驱动，与代码改动量无关。完整规则（何时不动 / 何时 patch +1 / 何时 minor +1 / 版本号回退约束）见 [docs/release-versioning.md](docs/release-versioning.md)。

## Publishing

```sh
# 1. bump version in package.json
# 2. verify package.json files array includes all skills/dirs to ship
# 3. npm publish
```

`package.json` `files` array is the **sole source of truth** for what ships.

## Stale CLAUDE.md

`CLAUDE.md` describes 14 skills / 10 agents / 7 hooks / 2 commands — **majority don't exist in this repo**. Treat CLAUDE.md as reference-only; the tracked git files are the actual source.

## What's NOT in this repo

- `agents/` is empty (no tracked agent files)
- No `hooks/` or `commands/` directories
- No CI, no test suite, no formatter config
- `.opencode/skills/` are OpenCode built-in skills (gitignored)
- `.claude/` is gitignored
- **简历 skill 已迁出** —— 不在本仓（见顶部链接）

## SKILL.md naming and conventions

- All owned skills in `skills/` **must** use the `amlei-{}` prefix for their directory and SKILL name (e.g. `amlei-text-polish`, `amlei-story-generator`).
- After modifying any `SKILL.md`, run `skills-ref validate <skill-dir>` to check frontmatter legality and naming conventions.
- When the user asks questions or discusses changes to any `SKILL.md` — do NOT edit the file. Only read and answer. Edits require explicit user confirmation ("go ahead", "write it", etc.).
- **SKILL 与 reference 职责分离，不重复**：触发条件 / 工作流步骤 / "何时做、做什么"只在 `SKILL.md` 写一次；`references/*.md` 只写"怎么做"的详细方法论（公式 / 范式 / 规范 / 示例），开头不复述 SKILL 已有的触发指令。reference 是 SKILL 的展开，不是复述。

## Git rules for this repo

- Do NOT commit/sync `.opencode/`, `.claude/`, `.amlei-skill/`, or `test/` (gitignored)
- Do NOT commit `.docx` or `.pdf` files

## npm publish

Every push to `main` triggers an `npm publish` to update the published package. Bump version in `package.json` before pushing if changes should ship.
