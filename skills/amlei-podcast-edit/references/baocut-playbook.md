# BaoCut 播客工程手册

本文记录操作顺序和对象关系，不替代已安装 CLI 的实时契约。每次执行前以 `baocut help <command>`、`baocut spec <area>`、`baocut edits ops <op>` 的当前输出为准。

## 1. 启动与版本门

按当前 BaoCut skill 使用它自己的解析器，不直接假定 PATH 上的旧 `bcut` 就是正确版本：

```bash
BAOCUT_SKILL_ROOT="<baocut-skill-directory>"
"$BAOCUT_SKILL_ROOT/bin/baocut" --json version
"$BAOCUT_SKILL_ROOT/bin/baocut" status
```

先完成 BaoCut skill 要求的版本检查和更新门，再检查：

- Runtime 版本与 CLI 是否一致；
- 中文转写模型是否可用，是否提供词级时间；
- 音频分析、闪避、导出能力是否可用；
- 输出磁盘是否有足够空间。

命令接口不一致时停止。不要用旧参数、旧二进制或别的项目路径绕过版本门。

## 2. 建工程与链接素材

优先在 BaoCut 共享项目库中建工程，除非用户明确指定工作目录。具体参数先看帮助；对象关系应为：

```text
projects create  →  projects list / project show  →  videos create
videos create    →  assets import --storage linked  →  addItem
```

保持以下不变量：

- 原始音频按链接导入，不复制、不重编码覆盖；
- 新建独立播客工程，不在旧视频工程里原地改样；
- 导入后读回素材的真实路径、时长、采样率、声道与 `assetId`；
- 不手工编辑 `.bcut`、`timeline.json`、`transcript.json`、`cut-set` 或指纹。

如果项目已存在，先 `projects list`、`videos list`、`videos inspect` 核对项目身份和当前版本，避免把同名节目改错。

## 3. 转写

中文完整口播优先使用带原生词时间的本地模型，例如当前环境可用的 Qwen MLX 变体。模型 ID 以 `models capabilities` 为准。

```bash
baocut models capabilities --capability transcribe
baocut transcribe --help
baocut transcribe <input.json-or-flags> --jsonl
```

不要为了“先看看”而重复转写同一份长音频。长任务若宿主有超时，先拿 `jobId` 或使用 `--timeout`；出现 `WAIT_TIMEOUT` 时任务仍在运行：

```bash
baocut jobs wait <jobId> --timeout <seconds>
```

只有终态失败才重新提交。不要用 `jobs inspect` 高频轮询。

完成后读 `videos inspect` 与 `documents read`，记录：

- `documentId`、语言、说话人数；
- 词数、首尾时间、句数；
- 缺失或零时长词；
- 词时间是否为 `native`；
- 转写覆盖是否跨过整段音频。

词级转写里的 `start/end` 先按 `timescale` 换算成秒。若转写里没有可用的词时间，先修复模型或转写配置，不要改用音量估计冒充词对齐。

## 4. 生成只读分析证据

### 4.1 重录候选

```bash
baocut speech retakes --help
baocut speech retakes <video-or-document-flags> --json
```

读取每组候选的 `wordIds`、时间、文本、`differ`、`suggestedKeep` 和 `effectiveMode`。语义模型不可用时结果可能退回字面索引，报告里必须写明。

### 4.2 停顿与口癖候选

先用 `edits ops proposeCuts` 查当前字段，再调用。自然聊天感的起点示例：

```json
{
  "pauses": true,
  "fillers": true,
  "minPause": 2,
  "compressTo": 0.9,
  "maxGap": 120,
  "fillerLanguage": "zh",
  "trimChapterStarts": false
}
```

这组参数只用于生成提案：

- `minPause=2` 秒意味着约 2 秒以内的停顿不自动压；
- `compressTo=0.9` 是把确实过长的空等压到约 0.9 秒，不是把所有句间停顿统一成 0.9 秒；
- 情绪收束、设问、章节交界和用户点名的节奏要保留；
- `fillers=true` 产生的固定口癖候选仍需逐条复核。

`proposeCuts` 只写 `editorial-proposal` 文档，不改时间线。用 `documents read` 读取提案的 `suggestions`、源区间、文本和理由。

### 4.3 音频事实

转写无法说明底噪、爆点、相位和音乐节拍。用 `assets analyze` 或只读 ffprobe/ebur128 补充：

```bash
ffprobe -v error -show_streams -show_format "<source-audio>"
ffmpeg -hide_banner -nostats -i "<source-audio>" \
  -filter_complex ebur128=peak=true -f null -
```

分析命令不写源文件。保留输出摘要，不把整段海量日志塞进交付文档。

## 5. 两层时间不要混用

| 对象 | 使用哪个时钟 |
| --- | --- |
| 转写词的 `start/end` | 源素材时间 |
| `proposeCuts` 的建议区间 | 源素材时间 |
| `addCuts` 的 `from/to` | 源素材时间 |
| `splitItem`、`moveItem`、`trimItem` | 时间线时间 |
| `removeRange`、`insertRange` | 时间线时间 |
| 章节与音乐片段的位置 | 时间线时间 |
| `export --range` | 时间线时间 |

源时间 `t` 在时间线上的位置按当前实例计算：

```text
timeline_t = item.startSeconds + (t - item.sourceInSeconds) / speed
```

变过速、裁过源起点、已经应用剪口时，不要凭这一个公式猜；重新 `videos inspect` 读映射。剪口提交后先重新读取 `cut-set` 和 item 映射，再安排音乐与导出范围。

## 6. 形成编辑计划

建议先生成纯 JSON 的 `edit-plan.json`，每个剪口至少包含：

```json
{
  "cuts": [
    {
      "from": 125.32,
      "to": 127.48,
      "ref": "retake-0042-earlier-attempt",
      "reason": "删掉重录前半句，保留后版完整表达",
      "confidence": 0.98
    }
  ]
}
```

`ref` 必须稳定、唯一、可读。不要把 source/timeline 时间藏在一个没有说明的数字里。

提交前运行：

```bash
python3 "$SKILL_ROOT/scripts/validate_edl.py" edit-plan.json \
  --source-duration 3602.780
```

其中 `SKILL_ROOT` 指 `skills/amlei-podcast-edit` 目录，调用前按实际安装路径展开。

脚本检查：

- 区间是有限数字、`from < to`；
- 升序且不重叠；
- 不越过源时长；
- 删除比例默认不超过 40%；
- `ref` 非空且不重复。

40% 是异常保护，不是目标。正常播客的删除比例由内容和录音质量决定。

## 7. 一次性落剪

先用 `edits ops addCuts` 核对当前 schema。每次 `edits apply` 最多 200 个 operation；多个 cuts 应放在同一个 `addCuts` operation 中，而不是拆成数百个 operation。

把确认后的计划编译成类似：

```json
{
  "type": "addCuts",
  "sequenceId": "<sequence>",
  "assetId": "<asset>",
  "cuts": [
    {"from": 10.2, "to": 11.1, "ref": "filler-0001"},
    {"from": 31.4, "to": 35.8, "ref": "retake-0002"}
  ]
}
```

流程：

1. `videos inspect` 读取当前 revision；
2. 用 `edits apply ... --dry-run --json` 验证参数、引用和影响；
3. dry-run 通过后用相同 revision 提交；
4. 读回新的 revision、transaction、cut-set 和时长；
5. 对照 `edit-plan.json` 与 `cut-set`，确认没有漏剪、误剪或自动合并造成的区间变化。

同一 `addCuts` 的 cuts 必须升序且不重叠。相邻区间若都只隔几毫秒，先判断是否应该合并，避免制造无意义的碎片。

### 错误处理

| 结果 | 处理 |
| --- | --- |
| `PROJECT_REVISION_CONFLICT` | 重新 inspect，按最新 revision 重建操作；不要盲目重试同一版本 |
| `TARGET_LOCKED` | 找到锁定的轨道或实例，让用户决定是否解锁 |
| `INVALID_OPERATION` | 用 `edits ops` 查 schema，修字段或对象引用 |
| `WAIT_TIMEOUT` | 任务仍运行，接 `jobs wait` |
| `proposal-stale` | 转写在提案后改过，重新生成提案 |

## 8. 拼接口精修

剪口可能落在正确的“词间”，却仍因帧量化、底噪跳变或硬切产生听觉爆点。处理顺序：

1. 先确认是否吃掉了辅音、起音或尾音；
2. 修正剪口或给重点句增加约 20–50 ms 缓冲；
3. 只在仍有硬拼爆点时加约 8–20 ms 的微型淡变；
4. 抽查底噪前后是否连续。

不要用长淡变掩盖错误剪点。长交叉淡化会让字头变软，并制造两个环境声叠加。

## 9. 配乐工程

口播剪口定稿后再加音乐。先测正文人声的分段 LUFS，再决定音乐实例的 `volume`；不要给片头片尾预设固定倍数。建议拆成可读事务：

1. 导入音乐，链接原文件；记录 `assetId` 和真实时长；
2. `addTrack` 新建“配乐”和“配乐低幅”两条音频轨；
3. 重新 inspect 取得两条 track ID；
4. `addItem` 放入选中的音乐节选，位置和源区间分开写；
5. 重新 inspect 取得 item ID；
6. `setAudioMix` 设置实测反推的基础音量与交叉淡化；
7. 导出小段复测，再决定是否需要自动闪避。

如果平台支持任意关键帧音量包络，直接在同一实例上画连续曲线。若只有片段级 `fadeIn` / `fadeOut`，用两条轨做源时间完全一致的等长交叉淡化。

### 片头让位

先从词级转写计算第一个实际发音的词 `v` 和问候语或第一个短句的结束 `phrase_end`，再换算到时间线。取交叉区间 `[a,b]`：

- `a` 在 `v` 前约 0–0.2 秒或与 `v` 同时；
- `b` 在问候语/短句内，通常使 `b-a` 为 0.6–1.2 秒；
- 高电平实例从原起点播放到 `b`，`fadeOut = b-a`；
- 低电平实例从 `a` 开始，`fadeIn = b-a`；
- 两实例在 `[a,b]` 播放同一段音乐、同一源时间，但分处两条轨道；
- 低电平实例继续到人声开始后再自然淡出。

如果听感是“Hello 说完才开始降”，优先检查 `a` 是否等于音频实例起点而不是首字时间，以及 `b` 是否被拉到了整句结尾。

### 片尾回升

设最后一句人声结束为 `e`：

- 低电平实例从收束段开始，持续到 `e` 之后；
- 高电平实例从 `e` 开始，源时间与低电平实例对齐；
- 两者用相同的 1.5–3 秒交叉区间，低实例 `fadeOut`、高实例 `fadeIn`；
- 最后一句结束前不要把高电平实例提前抬起；
- 用户要求保留完整尾奏时，让音乐播放到作品本身的自然结尾，只裁真实静音。

示意（数值由实测决定，不是预设）：

```json
{
  "type": "setAudioMix",
  "itemId": "<low-level-item>",
  "volume": 0.04,
  "fadeIn": 0.8,
  "fadeOut": 2.5
}
```

真实 `volume` 用当前实测反推：

```text
delta_db = target_music_lufs - measured_music_lufs
new_gain = current_gain × 10^(delta_db / 20)
```

目标是无人口播音乐不高于正文人声；无法精确匹配时取更低。人声下铺底应显著低于说话人声。

### 自动闪避

`setDucking` 只在平台包络和导出行为都验证过后使用。剪口之后，`{"kind":"speech"}` 会按转写投影后的时间工作；无转写的合成旁白改用按人声轨发声触发。

要检查：

- 首字是否已经触发，而不是延迟到下一句；
- attack/release 是否造成抽吸或台阶；
- 导出是否与预览包络一致；
- 词间换气是否反复抬起音乐。

若出现任一问题，改用显式包络或双轨交叉淡化。

音乐片段通常应为 `sequence-fixed` 或明确设置不跟剪口移动的放置策略，避免后补人声剪口时把片头片尾节选切碎。具体字段用 `edits ops addItem` / `updateItem` 查询。

提交最终导出前，至少 preview 导出纯人声音乐段、无人声片头音乐、无人声片尾音乐和人声下铺底段，分段测 `ebur128`，确认无人声音乐不高于人声、交界没有硬台阶。

## 10. 导出与等待

导出前：

- `videos inspect` 确认人声、配乐轨和总时长；
- 检查没有锁定轨道、待完成烘焙或过期引用；
- 用 `edits ops export` 或 `baocut export --help` 查当前参数；
- 音频交付通常使用无损 WAV，并让工程采样率不低于源素材。

示意：

```bash
baocut export --video <videoId> --kind audio --output "<final.wav>" --json
baocut jobs wait <jobId> --timeout 300 --json
```

导出是独立任务，终态后再测量文件。不要看到任务已提交就把 `.wav` 当成已完成成品。

## 11. 读回与交叉核对

至少保留这些证据：

```text
源文件 SHA-256
源时长 / 采样率 / 声道
转写 documentId / 词数 / 覆盖范围
cut-set ID / 剪口数 / 删除秒数
最终 revision / transactionId
正文人声分段 LUFS / 无人声音乐分段 LUFS / 人声下铺底 LUFS
导出文件 SHA-256 / 大小
最终时长 / LUFS / dBTP / 采样率 / 声道
```

重测输出时用只读工具。发现时长或响度异常，先查工程内容、轨道重叠和导出范围，不要用二次压缩“修”掉证据。
