# 流水线契约

本文只定义项目文件契约、模型请求契约和低层流水线状态。选题判断、旁白写作、来源安全、画面规则和 QC 标准以 `SKILL.md`、`editorial_intake.md`、`source_rules.md` 为准。

## 项目文件契约

```text
00_project.md                       项目元信息
01_topics/topic_shortlist.md        可核验选题清单
01_topics/selected_topic.md         选定主题、时间线、风险
02_narration/narration.md           只用于 TTS 的旁白源稿
02_narration/narration.json         解析后的旁白状态
02_narration/title_description.md   占位；仅用户要求时填写
03_materials/material_list.md       来源、下载记录、素材风险
03_materials/visual_pool.json       不重复素材场景池
04_tts/tts_manifest.json            TTS 分段、URL、音频和 offset
05_asr/asr_chunks.json              盲 ASR 分段与时间轴
06_subtitles/blind_cues.json        最终字幕 cue 状态
06_subtitles/subtitles.md           人类可读字幕检查
07_final/scene_plan.json            素材分配
07_final/成片_1080x1920.mp4          正式成片
08_qc/QC_report.md                  QC 结果
```

人类可读产物用 Markdown。下一步流水线读取的机器状态用 JSON。

## TTS 契约

默认模型：

```text
qwen-audio-3.1-tts-flash
```

请求规则：

- 按句子边界切分成大段；
- 单段建议不超过 420 字；
- 不逐句请求；
- API key 只能由脚本读取，不写入日志或交付文件。

请求形态：

```http
POST /api/v1/services/audio/tts/SpeechSynthesizer
```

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

## 盲 ASR 契约

默认模型：

```text
qwen-audio-3.1-asr-flash-filetrans
```

优先提交 TTS 返回的公开音频 URL：

```http
POST /api/v1/services/audio/asr/transcription
X-DashScope-Async: enable
```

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
轮询任务接口直到 `SUCCEEDED`，再下载 `transcription_url`。

ASR 只提供文本和时间轴；不读取旁白稿作为提示词，不用旁白稿修正 ASR 输出。

## cue 状态契约

`blind_cues.json` 至少保留：

| 字段 | 含义 |
|---|---|
| start | cue 开始时间 |
| end | cue 结束时间 |
| text | ASR 生成的字幕文本 |
| source | 生成来源，通常为 blind ASR |

约束：

- cue 时间不重叠、不倒退；
- 文本来自 ASR，不由旁白稿覆盖；
- 每条 cue 是完整句或完整语义段。

## 素材池契约

```json
{
  "sources": [
    {
      "id": "SOURCE_01",
      "file": "/absolute/path/source.mp4",
      "duration": 215.64,
      "crop": [1138, 640, 400, 100],
      "scenes": [
        {"start": 40.0, "end": 48.0, "tags": ["产品界面", "发布现场"], "clean": true}
      ]
    }
  ]
}
```

`scenes` 的时间区间供场景计划读取。已使用区间不得重复；裁切、画面安全和素材合法性由上层规则判断。

## 状态流转

```text
narration.json → tts_manifest.json → asr_chunks.json →
blind_cues.json → visual_pool.json → scene_plan.json → final.mp4 → QC_report.md
```

任一前置状态缺失时，不要手工伪造后续状态；先修复或重新生成前置产物。
