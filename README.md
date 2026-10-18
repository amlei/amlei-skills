# Amlei Skills

![Agent Skills](https://img.shields.io/badge/format-Agent_Skills-blue) ![License](https://img.shields.io/badge/license-MIT-green) ![Compatible](https://img.shields.io/badge/compatible-Claude_Code_|_OpenCode_|_Agents-black)

一组开箱即用的 Agent Skills，覆盖信息分析、大纲梳理、内容创作、产业研究、视频生产、视觉设计与 Git 工作流等场景。所有 skill 均通过 [`skills-ref`](https://agentskills.io) 校验，符合 [Agent Skills](https://agentskills.io) 开放格式。

> A collection of production-ready Agent Skills: structured information analysis, multi-scheme outlining, story generation, podcast outlines, industry research, info-video production, video publishing kits, visual prompt design, CSDN publishing, image rendering and Git workflow.

## Highlights

- **信息与结构基座**：结构化分析素材，生成多个差异化大纲，且至少包含一个故事驱动方案
- **提示词设计方法论**：全正向描述、设计四律（中心主体 / 白底 / 颜色在主体 / 自成一体）、一形多读
- **中文场景原生**：九宫格、CSDN、知网 / 维普等中文互联网母语符号与信源
- **真实数据优先**：文献检索与产业研究均要求访问可核验来源，拒绝编造

## Skills

### 信息与大纲

| Skill | Description |
|-------|-------------|
| [amlei-info-analyze](skills/amlei-info-analyze/SKILL.md) | 信息结构化分析——拆解核心内容、事实、观点、证据、背景、矛盾、缺口和可信度 |
| [amlei-outliner](skills/amlei-outliner/SKILL.md) | 大纲梳理——生成 3-5 个差异化结构方案，至少包含一个故事驱动方案 |

### 内容创作

| Skill | Description |
|-------|-------------|
| [amlei-story-generator](skills/amlei-story-generator/SKILL.md) | 故事长文生成——把书 / 人 / 事 / 物 / 理 / 案写成有钩子、场景、金句和共鸣收尾的故事 |
| [amlei-podcast-outline](skills/amlei-podcast-outline/SKILL.md) | 播客口播大纲——把书 / 灵感 / 嘉宾对谈变成可录制的分段大纲与 Shownotes |
| [amlei-csdn-post](skills/amlei-csdn-post/SKILL.md) | CSDN 发布——复用已登录浏览器，把本地 Markdown 发布成 CSDN 博客文章 |
| [amlei-info-video](skills/amlei-info-video/SKILL.md) | 资讯视频生产——可靠来源选题、中文旁白、TTS / ASR、盲字幕、9:16 合成与 QC |
| [amlei-video-publish-kit](skills/amlei-video-publish-kit/SKILL.md) | 视频投稿三件套——为长视频提炼标题 / 简介 / 封面 |

### 研究分析

| Skill | Description |
|-------|-------------|
| [amlei-industry-master](skills/amlei-industry-master/SKILL.md) | 宏观产业研究——双轴扫描、源文件交叉验证、经济杠杆诊断、四流验证和传导图谱 |
| [amlei-academic-ref-retrieval](skills/amlei-academic-ref-retrieval/SKILL.md) | 学术参考文献检索——从知网 / 维普 / arXiv 等权威源提取真实文献，按标准格式输出 |

### 设计与视觉

| Skill | Description |
|-------|-------------|
| [amlei-theme-illustrator](skills/amlei-theme-illustrator/SKILL.md) | 主题插画提示词设计——从内容主题转译为场景瞬间，产出卡通 3D 风格、全正向描述的插画提示词 |
| [amlei-symbolist](skills/amlei-symbolist/SKILL.md) | 软件 Logo 提示词设计——从产品核心行为推演图形概念，遵循设计四律 |
| [amlei-md2img](skills/amlei-md2img/SKILL.md) | Markdown 转图片长图——pandoc + Playwright 按移动端宽度整页截图 |
| [amlei-web-image-gen](skills/amlei-web-image-gen/SKILL.md) | 网页版 AI 生图——豆包（doubao）克隆 profile 复用登录态，单会话批量出图 |

### 开发工作流

| Skill | Description |
|-------|-------------|
| [amlei-git-gh](skills/amlei-git-gh/SKILL.md) | Git commit / push / PR 工作流（gh CLI），含提交信息规范与 PR 确认门 |

## Install

```bash
# 作为 Claude Code 插件
claude plugin install npm:amlei-skills

# 或手动复制到标准 skills 目录（项目级 / 用户级二选一）
cp -r skills/amlei-outliner .claude/skills/   # Claude Code
cp -r skills/amlei-outliner .opencode/skills/ # OpenCode
cp -r skills/*                        ~/.agents/skills/ # 跨客户端标准位置
```

## License

MIT
