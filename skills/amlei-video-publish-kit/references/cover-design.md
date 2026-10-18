# Cover design reference

这个参考只写“怎么做封面设计”，不复述 SKILL 的触发条件。

## 1. 先读已选帧

把帧当作画布，而不是随便加字的底图。按顺序记录：

1. **主体框**：人脸、眼镜、嘴、手势、产品、关键物件的位置。
2. **负空间**：左/右/上/下哪一块可以承接文字，宽度和暗度是否足够。
3. **视线与动势**：人物看向哪，手指向哪，运动模糊朝哪。
4. **明暗结构**：暗部、亮部、轮廓光、背景灯。
5. **色彩**：主色、肤色调、环境色、已有品牌色、可用强调色。
6. **内容调性**：技术、争议、人物故事、商业、文化、新闻、警告。

## 2. 强调色

强调色不是固定黄色。按下面的优先级选：

1. 视频内容语义：AI/科技可用冷白、电蓝、荧光绿；警告/冲突可用红或琥珀；商业访谈可用琥珀、铜金；文化/历史可考虑朱砂、赭石、米白。
2. 已选帧里的对比色：从画面灯光、道具、背景里找可提取的高对比色。
3. 品牌色：如果主体有稳定品牌色，可以用作主强调，但要保证缩略图可读。
4. 采样调色板：用 `make_cover.py palette --frame ... --count 8` 得到主色、暗部、亮部、可用色。

约束：

- 一张封面只保留一个主强调色。
- 强调色必须和主文字形成强对比。
- 避开接近肤色的中间调，避免和脸抢焦点。
- 深绿、深棕、黑蓝背景常用高亮白、琥珀、荧光黄、青绿；暖棕/橙色画面可试冷白、钴蓝、青色。
- 如果采样色不适合做强调色，可基于主色的补色生成一个新色，但降低饱和度直到不刺眼。

## 3. 字体

最多两族，通常一层标题 + 一层小字。

| 内容调性 | 可选方向 |
|---|---|
| AI / 科技 / 产品 | 重型无衬线、几何无衬线、窄体大写 |
| 人物访谈 / 纪录片 | 清晰粗黑、Humanist Sans、温和衬线小字 |
| 新闻 / 冲突 / 调查 | 窄体、粗黑、强对比白字或红/黄强调 |
| 文化 / 历史 / 书评 | 宋体、楷体、衬线，可配合米白或印章色 |
| 轻松闲聊 | 圆体、粗圆、高饱和色块 |

优先使用本地可商用或系统自带字体。把字体路径写进 design JSON，不要假设别人机器有同名字体。

## 4. 布局

不要固定“左标题”“右标题”。先找负空间，再选结构。

| 结构 | 适用帧 | 要点 |
|---|---|---|
| 左侧文字柱 | 主体在右，左侧暗/空 | 文字贴左柱，最后一行不碰脸 |
| 右侧文字柱 | 主体在左，右侧空 | 主强调靠右缘，但保留边距 |
| 上下分区 | 人物占中上，下方暗 | 小字上，主字下；不要盖嘴和手 |
| 斜向节奏 | 人物视线/手势斜向 | 字块沿动势错位，但每个词仍水平可读 |
| 字符群组 | 有一大片暗部 | 每个字单独定位，可调整间距，但词内不乱序 |
| 大词穿透 | 背景虚化且有明确主体 | 主词可以部分压背景，但不能压脸 |

## 5. 字 / 词 / 短语对象

可以把每个字、词或短语当独立对象。拆分粒度由内容决定：

- `我们该信` 可拆成 `我 / 们 / 该 / 信` 四个字符对象；
- `AI 公司` 应作为强调组一起处理，不宜拆成 `A / I / 公 / 司` 后乱放；
- `吗？` 可以单独作为语气对象，问号可放大、变色或位移。

规则：

- 保持阅读顺序清楚；
- 同一个词内部不要出现破坏识别的大间距；
- 行与行之间可错位，但错位要有方向；
- 每个对象只改变位置、字号、颜色、描边、高亮、透明度、旋转、字距；
- 避免把所有字都旋转；重点字符最多轻微旋转。

## 6. Design JSON schema

顶层字段：

```json
{
  "frame": "/absolute/path/to/frame.jpg",
  "output": "/absolute/path/to/cover.jpg",
  "width": 1920,
  "height": 1080,
  "quality": 95,
  "font": "/absolute/path/to/font.ttc",
  "font_index": 2,
  "background": {"type": "gradient", "direction": "left"},
  "elements": []
}
```

`background.direction` 支持 `left`、`bottom`、`top`。不想加渐变就用：

```json
{"type": "none"}
```

`elements[]` 支持：

| 字段 | 说明 |
|---|---|
| `type` | `text` / `char` / `rect` |
| `text` | 字、词、短语；可用 `\n` 分行 |
| `x`, `y` | `rotation=0` 时是文本左上角；有旋转时是元素中心 |
| `size` | 字号 |
| `color` | 文字色 |
| `opacity` | 0–1 |
| `font`, `font_index` | 覆盖顶层字体 |
| `tracking` | 字距，像素 |
| `line_height_ratio` | 多行行高倍数 |
| `stroke_color`, `stroke_width` | 文字描边 |
| `highlight.color` | 高亮底色 |
| `highlight.padding` | `[x, y]` 内边距 |
| `highlight.radius` | 圆角 |
| `rotation` | 旋转角度；有旋转时 `x/y` 是中心 |

`rect` 元素用于自制色带、细线或底块：

```json
{"type": "rect", "box": [96, 620, 118, 860], "color": "#FFD400", "radius": 12, "opacity": 1}
```

## 7. 示例：主体在右，左侧留白

```json
{
  "frame": "/path/to/frame.jpg",
  "output": "/path/to/cover.jpg",
  "font": "/System/Library/Fonts/Hiragino Sans GB.ttc",
  "font_index": 2,
  "background": {"type": "gradient", "direction": "left"},
  "elements": [
    {"type": "text", "text": "Anthropic CEO 深访", "x": 105, "y": 365, "size": 54, "color": "#0A0A0A", "highlight": {"color": "#FFD400", "padding": [22, 12], "radius": 16}},
    {"type": "char", "text": "我", "x": 98, "y": 460, "size": 145, "color": "#FFFFFF", "stroke_color": "#000000", "stroke_width": 7},
    {"type": "char", "text": "们", "x": 235, "y": 460, "size": 145, "color": "#FFFFFF", "stroke_color": "#000000", "stroke_width": 7},
    {"type": "char", "text": "该", "x": 372, "y": 460, "size": 145, "color": "#FFFFFF", "stroke_color": "#000000", "stroke_width": 7},
    {"type": "char", "text": "信", "x": 509, "y": 460, "size": 145, "color": "#FFFFFF", "stroke_color": "#000000", "stroke_width": 7},
    {"type": "text", "text": "AI 公司", "x": 98, "y": 640, "size": 145, "color": "#0A0A0A", "highlight": {"color": "#FFD400", "padding": [30, 20], "radius": 28}},
    {"type": "text", "text": "吗", "x": 625, "y": 640, "size": 145, "color": "#FFFFFF", "stroke_color": "#000000", "stroke_width": 7},
    {"type": "char", "text": "？", "x": 765, "y": 640, "size": 145, "color": "#FFD400", "stroke_color": "#000000", "stroke_width": 7}
  ]
}
```

## 8. QC

渲染后检查：

1. 1920x1080 原图；
2. 640x360 信息流缩略图；
3. 只看文字层是否读得通；
4. 遮脸检查：眼、镜、鼻、嘴、手；
5. 主体轮廓是否完整；
6. 强调色是否只有一个；
7. 字符间距是否还符合词序；
8. 640 宽下主词是否仍能识别。
