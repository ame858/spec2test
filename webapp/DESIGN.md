---
name: VeriSpec
description: 把 3GPP 测试条款编译成可校验测试意图的验证工作台
colors:
  canvas: "rgb(248 249 250)"
  elevated: "rgb(255 255 255)"
  surface: "rgb(240 244 249)"
  surface-hover: "rgb(233 238 246)"
  line: "rgb(225 227 225)"
  ink: "rgb(31 31 31)"
  muted: "rgb(95 99 104)"
  primary: "rgb(11 87 208)"
  primary-tonal: "rgb(211 227 253)"
  pass: "rgb(19 115 51)"
  pass-bg: "rgb(230 244 234)"
  reject: "rgb(179 38 30)"
  reject-bg: "rgb(252 232 230)"
  warn: "rgb(180 83 9)"
typography:
  display:
    fontFamily: "Google Sans, Inter Variable, PingFang SC, Microsoft YaHei, system-ui, sans-serif"
    fontSize: "56px"
    fontWeight: 500
    lineHeight: 1.05
    letterSpacing: "-0.03em"
  display-sm:
    fontFamily: "Google Sans, Inter Variable, PingFang SC, Microsoft YaHei, system-ui, sans-serif"
    fontSize: "40px"
    fontWeight: 500
    lineHeight: 1.05
    letterSpacing: "-0.03em"
  title:
    fontFamily: "Google Sans, Inter Variable, PingFang SC, Microsoft YaHei, system-ui, sans-serif"
    fontSize: "20px"
    fontWeight: 600
    lineHeight: 1.3
    letterSpacing: "-0.01em"
  headline:
    fontFamily: "Google Sans, Inter Variable, PingFang SC, Microsoft YaHei, system-ui, sans-serif"
    fontSize: "16px"
    fontWeight: 600
    lineHeight: 1.4
  body:
    fontFamily: "Google Sans, Inter Variable, PingFang SC, Microsoft YaHei, system-ui, sans-serif"
    fontSize: "16px"
    fontWeight: 400
    lineHeight: 1.75
  label:
    fontFamily: "Google Sans, Inter Variable, PingFang SC, Microsoft YaHei, system-ui, sans-serif"
    fontSize: "12px"
    fontWeight: 500
    lineHeight: 1.5
  numeric:
    fontFamily: "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
    fontSize: "12px"
    fontWeight: 400
    lineHeight: 1.5
    fontFeature: "tnum"
rounded:
  sm: "8px"
  md: "12px"
  lg: "16px"
  xl: "24px"
  composer: "9999px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "16px"
  lg: "24px"
  xl: "32px"
components:
  button-primary:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.canvas}"
    rounded: "9999px"
    padding: "0 16px"
    height: "36px"
  button-tonal:
    backgroundColor: "{colors.primary-tonal}"
    textColor: "{colors.primary}"
    rounded: "9999px"
    padding: "0 16px"
    height: "36px"
  chip:
    backgroundColor: "{colors.primary-tonal}"
    textColor: "{colors.primary}"
    rounded: "9999px"
    padding: "2px 10px"
    height: "22px"
  card:
    backgroundColor: "{colors.elevated}"
    textColor: "{colors.ink}"
    rounded: "{rounded.lg}"
    padding: "16px"
  composer:
    backgroundColor: "{colors.elevated}"
    textColor: "{colors.ink}"
    rounded: "{rounded.composer}"
    padding: "8px 12px"
    height: "56px"
---

# Design System: VeriSpec

## Overview

**Creative North Star: "会呼吸的验证工作台"**

界面是一张摊开的、留白充足的验证工作台。浅灰白画布上，纯白的输入栏与卡片浮起来；用例、候选消息、
违规清单、判定与证据各就各位。柔和表面层负责分组，Google 蓝只在「可以动」的地方出现。它不装饰工作，
而是让工作本身可读——模型在做什么、规则判了什么、证据指向哪里，都摆在台面上。

视觉语言取自 Google Material 3 与 Gemini：大留白、柔和填充、无硬边框、全圆角胶囊、
克制的单色强调。密度在数据区保持紧凑，在对话与空态区大胆留白；留白不是气氛，是让判定链
（判定 → 指标 → 违规 → 拆解）在一屏内呼吸得开。

**Key Characteristics:**
- `#F8F9FA` 浅灰白画布 + 纯白 `#FFFFFF` 悬浮表面；柔和表面 `#F0F4F9` 只做次级分组
- 一个强调色：Google 蓝 `#0B57D0`；它出现的地方就是操作与链接
- 状态色严格绑定语义：通过绿、注意琥珀、拒收红、弃权灰
- 对话正文 16px / 1.75 行高、深墨色；正文与 760px 胶囊输入框严格同宽
- 卡片、对话、输入栏以 16px–全圆角与填充色/轻阴影分层，而不是描边
- 数字用等宽 + 表格数字对齐，结论可称量

## Colors

冷色中性打底，单一蓝色承担交互，语义色只在状态出现。

### Primary
- **Google 蓝**（`#0B57D0`）：主操作、发送按钮、链接、当前选中项、焦点环。占比小是刻意的。
- **蓝色调 surface**（`#D3E3FD`）：选中态、tonal 按钮、快捷 chip 的浅底。

### Neutral
- **浅灰白画布**（`#F8F9FA`）：页面底色，让纯白输入栏与卡片浮起来。
- **纯白悬浮表面**（`#FFFFFF`）：输入栏、卡片、导航胶囊、浮层内容面。
- **柔和表面**（`#F0F4F9`）：侧栏、卡内次级区块、用户消息气泡、tonal 浅底。
- **表面悬停**（`#E9EEF6`）：填充表面的 hover 加深，不改变边框。
- **细线灰**（`#E1E3E1`）：只用于表格行、浮层分隔等 1px 结构线；卡片外框不用它。
- **石墨墨色**（`#1F1F1F`）：正文与标题。
- **次级文字灰**（`#5F6368`）：说明、单位、辅助信息。

### Semantic
- **通过绿**（`#137333` / 浅底 `#E6F4EA`）
- **拒收红**（`#B3261E` / 浅底 `#FCE8E6`）
- **注意琥珀**（`#B45309`，10% 浅底）
- **弃权灰**（`#5F6368`，浅底 `#F0F4F9`）

### Named Rules
**The One Voice Rule.** Google 蓝在任意一屏的着色面积不超过 10%；它的稀有就是它的意义。

**The Semantic Color Rule.** 绿 / 琥珀 / 红只用于判定与风险提示，不做装饰；弃权永远是灰，不用红。

**The No-Gradient Rule.** 渐变只允许出现在空态品牌字（`#0B57D0 → #4285F4 → #00897B`）一处，
其余表面、按钮、图表一律纯色。

## Typography

**Display / Body Font:** Google Sans（未安装时回退 Inter Variable、PingFang SC、Microsoft YaHei）
**Numeric / Mono Font:** ui-monospace、SFMono-Regular、Menlo、Consolas

**Character:** 一套无衬线承担全部层级，靠字号、字重与颜色拉开差距；Google Sans 的字形更圆、
字距更松，标题用 500 而不是 600，避免“加粗即重要”的堆叠。数字单独走等宽，让判定与指标可以竖向对齐。

### Hierarchy
- **Display**（500，56px，行高 1.05，字距 -0.03em）：空态品牌字，每屏最多一个。
- **Display-sm**（500，40px）：窄屏（<640px）下的 Display 替代。
- **Title**（600，20px）：页面标题，每屏一个。
- **Headline**（600，16px）：卡片标题、区块标题。
- **Body**（400，16px，行高 1.75，字距 0.01em）：对话正文；长文控制在 65–75ch。
- **Label**（500，12px）：说明、参数名、表头。
- **Numeric**（400，12–13px，等宽，`tnum`）：用例号、L1/L3、违规数、耗时。

### Named Rules
**The Numbers Are Data Rule.** 数字一律等宽并右对齐；L1/L3 这类指标不居中、不左对齐。

## Layout

单页应用式布局：不设全宽顶栏，导航与工具以悬浮胶囊出现（左上：侧栏开关/新建对话 + 可编辑标题；
右上：图标导航与连接状态）；主体两栏——左侧会话列表（260px，可折叠，柔和表面填充），右侧内容区；
对话区单栏居中、外框最大 760px、左右内边距 24px，输入栏与正文使用同一外框宽，严格对齐。数据页与
关于页使用 860–1100px 的阅读宽度容器，页面内边距 24px。

空态（Hero）是竖向居中的品牌区：状态胶囊、渐变品牌字、一句提问、三枚快捷编译卡；
输入栏固定在 Hero 中部偏下的位置，卡片在输入栏下方展开，底部用工程元数据收口。

密度分区：数据区表行高约 36px，卡片内边距 16px，区块之间 16–24px；对话区留白优先，
消息之间 20–28px。响应式以 640 / 768 / 1024 为断点；浮层在窄屏收成 94vw，
表格在自身容器内横向滚动，不让整页横滚。

## Elevation & Depth

分层首先靠底色：`#F8F9FA` 画布 / 纯白悬浮面 / `#F0F4F9` 次级表面。纯白输入栏与空态卡允许
极轻投影托起，数据卡与结果卡保持平面，靠白底与画布色差分组。

### Shadow Vocabulary
- **输入栏静止影**（`0 2px 12px rgb(0 0 0 / 0.08)`）：悬浮胶囊的默认浮起感，配 `rgba(0,0,0,0.04)` 细环。
- **输入栏聚焦影**（`0 4px 20px rgb(0 0 0 / 0.11)`）：聚焦时加深，不切换底色、不出现蓝色发光。
- **空态卡轻影**（`0 1px 2px rgb(0 0 0 / 0.04)`）：纯白快捷卡在画布上的最小分离。
- **浮层影**（`0 8px 40px rgb(0 0 0 / 0.16)`）：菜单、弹窗、抽屉；方向正确，抽屉只向左/向上投。
- **数据卡不加影**：白底与 1px 语义内环已经完成分层。

### Named Rules
**The Lift-Only-When-Floating Rule.** 只有输入栏、导航胶囊、空态快捷卡这类真正悬浮的纯白表面加影；
数据卡与消息内结果卡保持平面。

## Shapes

圆角四档：控件 8px、小组件 12px、卡片与数据容器 16px、浮窗与 Hero 卡 24px；输入栏使用
`9999px` 全圆胶囊，标签、状态点、导航按钮同样全圆。卡片外框不描边；1px 细线只用于表格行与浮层分隔。
浮窗左侧圆角 24px 与页面边缘相接，其余直角。

## Components

### Buttons
- **Shape:** 全圆胶囊，高 36px（sm 28 / lg 40），横向内边距 16px。
- **Primary:** Google 蓝实底 + 白字；一屏的操作区只允许一个。
- **Composer Send:** `#1F1F1F` 墨色圆形 + 白箭头，禁用态 `#DADCE0`；它是输入栏内的局部动作，
  不与页面主操作争抢 Google 蓝。
- **Tonal:** `#D3E3FD` 浅蓝底 + Google 蓝字，用于“新建对话”“已选中的工具”等次要主操作。
- **Subtle / Icon:** 无边框，悬停用柔和表面或表面悬停；图标按钮 36×36。
- **Hover / Focus:** 颜色 150ms 过渡；焦点用 2px Google 蓝 40% 环，不用外发光。

### Chips
- **Style:** 全圆角，浅底深字（tonal 或语义色 10% 底），无描边；文字 12px。
- **State:** 选中态 `#D3E3FD` 底 + `#0B57D0` 字；可移除 chip 带独立可点的 ×。

### Cards / Containers
- **Corner Style:** 16px（大卡 24px）。
- **Background:** 纯白 `#FFFFFF`；卡内次级区块用 `#F0F4F9` 或 `#F8F9FA`。
- **Border:** 无外框；卡内标题下允许 1px `#E1E3E1 / 60%` 分隔线。
- **Shadow Strategy:** 数据卡与结果卡不加影，见 Elevation。
- **Internal Padding:** 16px（聊天结果卡 16–20px）。

### Inputs / Fields
- **Composer:** 全圆胶囊（`rounded-full`），白底、无边框，静止 `0 2px 12px rgba(0,0,0,0.08)`；
  聚焦只加深到 `0 4px 20px rgba(0,0,0,0.11)`，不换底色、不加蓝光。高度 56px，外框与对话流
  同为 760px；多行输入向上生长，按钮保持底部对齐。
- **Fields:** 画布灰底、12px 圆角、无边框；聚焦用 2px Google 蓝 30% 环。
- **Disabled:** 50% 不透明度，保留布局。
- **对话输入胶囊:** 左「+」打开参数/技能/MCP 与常用任务；中间是单行自适应输入框；右侧是紧凑的
  「自动 / n/4」工具入口、麦克风（浏览器支持语音识别时才出现）与墨色圆形发送按钮；
  框下居中 11px「R1–R5 确定性校验已开启 · 内容由 AI 生成，请结合协议核对。」
- **下一步建议:** 不再使用整条灰色长栏；改为输入框上方一排小圆角轻 chip，文案 11px，
  可一键回填。没有建议时不占位。

### Chat
- **User message:** 右对齐、`#F0F4F9` 填充、24px 圆角胶囊，内边距 10px 18px，最大宽度 80%。
- **Assistant message:** 占满 760px 内容宽度，不缩进、不套气泡、不使用头像；正文 16px / 1.75，
  颜色 `#1F1F1F`，段距 8px 上下。
- **Result cards:** 16px 圆角、纯白、无边框；判定卡可用 1px 语义色 20% 内环提示结论。
- **Tables:** 表头柔和表面 + 细线分隔；首列等宽、数字右对齐。

### Navigation
无全宽顶栏。导航是右上角一枚悬浮白色胶囊，四个图标（对话 / 数据与评测 / API / 关于），
当前项 `#D3E3FD` 圆底 + Google 蓝图标；旁边一枚圆点按钮显示后端连接状态（悬停显示 provider · model）。
左上角另一枚胶囊放侧栏开关与新建对话，其右是标题胶囊（可点击改名）。所有悬浮件使用
`bg-elevated/85–90` + 1px 环境影 + 极浅 ring，不用毛玻璃装饰。

### Sidebar
260px，`#F0F4F9` 填充，无右边框。顶部品牌与搜索/收起图标；「开启新对话」为 tonal 胶囊；
会话项为全圆胶囊，当前项 `#D3E3FD`，悬停纯白；底部本地工作区信息不加分隔线。

### Signature: 用例浮窗 (Case Drawer)
右侧 880px 抽屉，遮罩 25% 墨色 + 3px 背景模糊；280ms `cubic-bezier(0.16,1,0.3,1)` 滑入，
点遮罩、右上角 × 或 Esc 关闭；关闭后焦点归还触发元素。面板头是标题 + 用例号 + 一句说明，
正文复用用例页内容，不复制第二套样式。

## Implementation Map

- 令牌与全局样式：`webapp/app/globals.css`（`--g-*` 原始色 + `--canvas/--surface/...` RGB 通道别名）
- Tailwind 语义类：`bg-canvas`、`bg-elevated`、`bg-surface`、`bg-surface-hover`、`bg-tonal`、
  `text-ink`、`text-muted`、`text-accent-ink`、`bg-accent-solid`、`border-line`
- 空态：`webapp/components/GoogleHero.tsx`
- 输入栏外壳：`webapp/components/GoogleComposer.tsx`（`ComposerShell` / `ComposerIconButton` / `ComposerSendButton`）
- 共享组件：`webapp/ui/index.tsx`

## Do's and Don'ts

### Do:
- **Do** 让每个判定都能在同一屏找到依据：判定点 → 指标 → 违规 → 拆解入口。
- **Do** 用底色分层、用留白分组，而不是加深边框。
- **Do** 给浮层加方向正确的影（抽屉只向左），并保留 220–280ms 的位移过渡。
- **Do** 数字用等宽、右对齐、`tnum`。
- **Do** 在空态与对话区留出大块白，让输入栏成为视觉锚点。

### Don't:
- **Don't** 给卡片加硬边框或粗描边；需要分组时换底色。
- **Don't** 把状态色当装饰；弃权不得用红色。
- **Don't** 在卡片里再套卡片，或用超过 16px 的圆角做数据容器（输入栏/浮窗除外）。
- **Don't** 用渐变文字（空态品牌字除外）、玻璃拟态或发光描边制造“科技感”。
- **Don't** 在一个操作区放两个实心主按钮。
