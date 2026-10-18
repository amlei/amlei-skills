# 流水线契约

## 项目文件

人类可读产物使用 Markdown；机器状态使用 JSON，供下一步流水线读取。

```text
01_topics/topic_shortlist.md       资讯选题清单，含来源
01_topics/selected_topic.md       选定主题、时间线、风险
02_narration/narration.md         只用于 TTS 的旁白源稿
02_narration/narration.json    解析后的旁白状态
02_narration/title_description.md       标题与简介
03_materials/material_list.md       来源证据和下载记录
03_materials/visual_pool.json  不重复素材场景池
04_tts/tts_manifest.json  TTS 大段、URL、本地音频、offset
05_asr/asr_chunks.json    盲 ASR 分段与时间轴
06_subtitles/blind_cues.json   最终字幕 cue 状态
06_subtitles/subtitles.md           人类可读字幕检查
07_final/scene_plan.json   唯一素材分配
08_qc/QC_report.md           检查清单和结果
```

## 资讯拆解

写旁白前，先读 `references/editorial_intake.md`。

用它把报道、文件、链接、数据表、声明、产品资料或长文转换成可口播的资讯故事：

1. 找到核心已核验事件；
2. 从可靠来源补齐缺失背景；
3. 明确观众影响；
4. 选择叙事结构；
5. 写直接、平实、有来源的旁白；
6. 结尾收束或抛问题。

未证实内容不得进入旁白。指控、争议和否认必须准确分层。

## 模型契约

### TTS

默认：

```text
qwen-audio-3.1-tts-flash
```

大段按句子边界切分，单段建议不超过 420 字。  
不要逐句请求。

接口：

```http
POST /api/v1/services/audio/tts/SpeechSynthesizer
```

请求体：

```json
{
  "model": "qwen-audio-3.1-tts-flash",
  "input": {"text_prompt": "<大段文本>"},
  "parameters": {
    "voice": "Cherry",
    "text_type": "PlainText",
    "format": "wav",
    "sample_rate": 24000
  }
}
```

### 盲 ASR

默认：

```text
qwen-audio-3.1-asr-flash-filetrans
```

提交 TTS 返回的公开音频 URL：

```http
POST /api/v1/services/audio/asr/transcription
X-DashScope-Async: enable
```

先尝试：

```json
{
  "model": "qwen-audio-3.1-asr-flash-filetrans",
  "input": {"file_url": "<audio-url>"},
  "parameters": {
    "language_hints": ["zh"],
    "disfluency_removal_enabled": true,
    "timestamp_alignment_enabled": true
  }
}
```

如果后端拒绝单一 `file_url`，用 `file_urls` 重试一次。

轮询 `/api/v1/tasks/<task_id>` 直到 `SUCCEEDED`，再下载 `transcription_url`。

## 盲字幕规则

- ASR 文本是最终字幕文本；
- cue 生成阶段不读取 TTS 文稿；
- 优先使用 ASR sentence 边界；
- cue 开头加 0.08–0.12 秒，结尾加 0.18–0.30 秒；
- 后一条开始时间约束前一条结束时间；
- 中文每行目标 16 字，最多 3 行；
- 字幕无黑色背景；
- 水印文本由用户提供，默认不启用；
- 构建前必须询问：`你的防盗水印文本是什么？`
- 用户提供后渲染在右上角；
- 未提供则不渲染水印；
- 授权记录保存在 `<项目目录>/.amlei-skill/info-video/watermark.md` 和 `watermark.json`。

## 画面规则

- 输出 1080x1920；
- 前景按原比例适配，不拉伸；
- 背景来自同一素材，放大裁切后模糊；
- 背景 70% 不透明，即 30% 透明；
- 已使用素材区间全局唯一；
- 只能硬切；
- 裁掉原视频字幕、台标和滚动条；
- 不使用儿童正脸；
- 多主体事件优先同框或同场景画面。

## 素材池结构

```json
{
  "sources": [
    {
      "id": "SOURCE_01",
      "file": "/absolute/path/source.mp4",
      "duration": 215.64,
      "crop": [1138, 640, 400, 100],
      "scenes": [
        {
          "start": 40.0,
          "end": 48.0,
          "tags": ["产品界面", "发布现场"],
          "clean": true
        }
      ]
    }
  ]
}
```

## QC 最低要求

- `ffprobe` 确认 1080x1920 且有音频；
- `blackdetect` 不得发现转场黑场；
- 每 10 秒生成 contact sheet 抽帧；
- cue 重叠列表必须为空；
- 对最终旁白执行 STT 回听；
- 抽帧检查字幕、水印、原视频台标和重复画面。
