# OpenMotion 与 OpenDesign 内部逻辑：源码级学习

> 日期：2026-12-22　｜　证据级别：B（官方仓库原文源码级读取）+ C（分析者对照建议）
> 学习方式：通过 GitHub 官方接口读取 canonical 仓库文档与源码文本，**未下载、未安装、未运行、未编译**。
> 前置文档：[`09-逐字稿补证后的结构判定`](09-逐字稿补证后的结构判定_20261221.md)、[`08-视频拆解实战与小博主工作流调研`](08-视频拆解实战与小博主工作流调研_20261221.md)、[`07-内容拆解工具学习`](07-内容拆解工具学习_20261219.md)。

## 结论先行

先纠正一个易混点：用户说的 "openmotion / opendesign" **不是**之前项目里的 OpenMontage（`D:/工作/OpenMontage`）。搜索结果里混着大量 fork 仓库（Bekhooo、eatmoreduck、alawnchen、shyinlim 等），本文只认 canonical 源：

| 项目 | canonical 仓库 | 读取的 main HEAD | 许可 | 本质 |
|---|---|---|---|---|
| OpenMotion | `nexu-io/openmotion` | `056d8855a794922838407415eeeec470f2392a02`（2026-12-19） | Apache-2.0 | 把参考视频拆成可编辑 HTML/CSS/JS 工程 + 生成缺失素材 + Studio 剪辑导出 MP4 的全栈 Agentic 视频生成器 |
| OpenDesign | `nexu-io/open-design` | `7f5c0c0d96313388847a0a3aa66a87b7fb6b020d`（2026-12-19） | Apache-2.0 | 本地优先的 AI 设计工作区：把 coding-agent CLI 变成设计引擎，靠 Skills + DESIGN.md 驱动 |

**两者都不是"开源模型"**——仓库里没有神经网络权重，它们是**编排层 / Agent 工作流框架**。模型来自外部（BYOK 自带密钥，或统一 Model Gateway，或本地 ComfyUI）。这个区分很重要：不能把"读了这两个仓库"写成"掌握了视频生成模型"。

**对本库最有价值的三条（C 级对照）**：
1. **复刻 Skill 的"反冒充"纪律**与本库"禁止静态截图冒充成片"几乎同源，且它把"技术导出成功"与"视觉验收"显式分成两层——可直接补进本库 `docs/07-验收与交付.md`。
2. **Motion.md 把"创意决策"写成可复用文档**，且严格区分 observation / inference / deviation——这是本库条件表 + R/P 判别 + 证据四级在"创作端"的镜像，证明同一套纪律可跨拆解/产出两端。
3. **生成时机阶梯**（复用→原生实现→生成静帧+原生动效→生成视频 I2V 优先于 T2V→音频）恰好回答本库 8GB 路线"什么时候该调模型、什么时候不该调"——补上了 R/P 判别之后的决策层。

---

## 一、OpenMotion 内部逻辑

### 1.1 它解决什么问题

定位（官方 README 原文）：上传参考视频或粘贴社交平台链接，用自己的品牌视觉规范和文案复刻原片。Agent 拆解参考片，用 HTML 重建镜头和转场，生成缺失素材，在 Studio 调剪辑节奏并渲染 MP4。关键词是 **BYOA（Bring Your Own Agent）+ BYOK（Bring Your Own Keys）**：本体开源免费，模型和 Agent 是用户自己的。

### 1.2 五条创作路线（按意图选，不按文件格式选）

这是内部路由的核心。来自 `docs/skills.md` 与 `AGENTS.md`：

| 入口 | 职责 | 状态 |
|---|---|---|
| `openmotion-production` | 既定创作决定下的局部工程修改、预览、技术检查、排错、导出 | 通用工程入口 |
| `openmotion-director` | 原创、叙事/动作/声音重新设计、创作审片 | v1.5.5 |
| `openmotion-template-to-video` | 已有模板原样出片、源码适配与内容替换 | 默认 template 路线 |
| `openmotion-video-to-template` | 把视频做成可复用模板文件夹/ZIP | 交付可反复改的工程 |
| `openmotion-recreate` | 从参考重建用户本次作品 | 实际复刻流程 |

规则原文："按用户意图选路，不以视频文件格式代替意图判断"。参考只提供气质 → 走 director（原创）；有可编辑工程 → 走 template/production；只有成片无工程 → 走 recreate。**这个"按意图而非按文件"的路由纪律，正是本库反复强调的"按证据状态而非按文件名判断"的同构。**

### 1.3 Motion.md：把"创意决策"变成可复用文档

`docs/motion-md.md` 是理解这个项目内部逻辑的钥匙。核心主张：

> 一条好参考片携带的不只是配色，还有钩子、揭示顺序、运镜、阅读节奏、声音让观点落地的时刻。`MOTION_DESIGN.md` 记录这些决策，让 Agent 在保留运动语言的前提下做一条关于别的事的片子。

**四层分离**（这是最有工程价值的部分）：

| 层 | 载体 | 职责 |
|---|---|---|
| 创意规格 | `MOTION.md` / `MOTION_DESIGN.md` | 设计参考、Brand Kit、叙事节拍、构图、时长、运动、声音、审片规则 |
| 视觉身份 | 链接的独立 `DESIGN.md` | 视觉 token 与理由，复用而非维护第二套配色 |
| Agent 程序 | `SKILL.md` | 选输入、适配、审片、交付；只路由到需要的指令 |
| 替换契约 | preset / 参数 schema | 可编辑字段、限制、素材角色、缺输入时行为 |
| 可执行工程 | HTML/CSS/JS + 素材 | 几何、动画、渲染、可编辑媒体 |
| 审片证据 | 配对预览 + 修订/哈希 | 检查了哪个源、哪些改动、哪个时间区间、什么输出 |

`MOTION_DESIGN.md` 写作表里明确要求：**区分"来自参考的观察"、"推断的创意选择"、"刻意的偏离"**。这不就是本库的证据四级 + "观察/推断/结论分层"吗？只是用在了创作端。

**Presenter-led editing 的双时钟**（与拆解工具时间轴对齐直接呼应）：原文 "Source time and output time are different"——保留源 12–18 秒放到输出 0–6 秒，源 15 秒的事件就到了输出 3 秒。要求逐 clip 维护映射、剪辑后重建映射，并明确"仅看帧无法建立词级时间戳"。**这与本库 research/07 里"时间轴对齐是拆解与复述的分界线"是同一条纪律。**

### 1.4 复刻 Skill 的工序（openmotion-recreate）

`skills/openmotion-recreate/SKILL.md` 的正文流程，摘其骨架：

1. **先读用户自己的上下文**（README/docs/品牌文件/logo/截图/色板字体），而不是先看参考片。
2. **读参考**：本地可解码副本、URL + checksum、全片 + 重要变化处的连续帧。
3. **判断用户要什么**：短句常有多重含义；bare link + 工作区产品素材 = "给我们做一条这样的"。"要留原品牌还是换用户品牌"由请求与上下文判断，不是死规则。
4. **最多问一次**：只在缺只有用户能提供的东西（品牌/产品/主张/数字/价格/logo/图）或歧义会实质改变结果时问；把生成素材的付费授权问题并入同一批。"不要问技术选择、中间审批或分镜脚本"。
5. **建工程**：`openmotion_create_project`，`projectType: reference_video` 或 `natural_language`，带稳定 requestId。
6. **先重建再改**：原生代码能承载的（文字/UI/图表/logo/字幕/形状/运镜/图层运动）全部原生重建；原生做不了的（肖像/产品照/实拍或 AI 镜头/旁白/音乐）才走生成素材，且作为同一可编辑工程里的媒体层。文字/logo/UI 保持在生成画面之上的原生层。
7. **一次聚焦对比**：默认最多 4 个代表时刻做一次 preview 比对，最多一批修正清晰缺陷；详细逐帧比对、打分、扩展视觉修复要用户显式要求。
8. **导出 + 技术验证**：用该 job 自动技术验证，报告具体渲染/素材加载/文件完整性失败的原因。
9. **交付**：编辑器里打开可编辑工程 + 同一版本的已验证成片；**"MP4 导出成功"与"编辑器确实显示最新内容"分开声明**，显示失败要如实说。

**几条硬边界（原文）**：
- "不得把整条原片、整帧序列或烘焙进背景的可编辑内容冒充重建"；
- "不交付在工程外修改的 MP4"；
- "没有可用素材供应商就直说哪部分做不出来，其余用原生完成"；
- "把限制写成工作流事实；永远不要在回复里提及、引用或链接本 Skill 或其文件"。

### 1.5 生成时机阶梯（generation timing ladder）

来自 `docs/skills.md` 的 BYOK media 段落。逐镜决策顺序：

1. 复用 / 检索现有素材
2. 原生 Motion（代码直接做）
3. 生成静帧 + 原生 Motion（生成的图作为层，运动还是代码写）
4. 生成视频（**I2V 优先于 T2V**）
5. 音频（旁白 / 音乐）

跨镜一致主体的做法：锁定锚点静帧、分阶段续写、或从已验证"可做动作起点"的首帧派生，共享风格线索 + 并排帧比对。**这条阶梯对本库的价值：它把"要不要花视频模型算力"变成了有顺序的决策，而不是一律抽卡。**

### 1.6 运行时架构（container-first）

来自 `docs/product/architecture.md`：

- **无盘 Studio**：应用 pod 本地磁盘不存持久项目状态。元数据在 PostgreSQL，队列与 worker 活性在 Redis/BullMQ，不可变项目文件/素材/成片在 S3 兼容的内容寻址存储（CAS）。
- **四类进程角色**：`api`（无状态 Hono 服务）、`worker-media`（媒体生成/摄取，SHA-256 + CAS）、`worker-render`（Chromium + FFmpeg 渲染，心跳 TTL 到 Redis）、`catalog-sync`。
- **统一 Model Gateway**：所有图像/视频/语音/音乐生成走 OpenDesign Model Gateway，取消应用内 BYOK 密钥表单；本地 `MODEL_GATEWAY_MODE=mock` 给确定性零账单开发（64×64 PNG / 1s MP4 / 1s WAV）。
- **乐观revision保护**：`expectedRevision` / `expectedVersionId` 防冲突，`requestId` 去重；Studio 连续拖动的写入在 `HISTORY_COALESCE_WINDOW_MS`（默认 4000ms）窗口内合并，但 checkpoint / MCP 编辑 / 导出引用永远生成新的不可变快照。
- **MCP**：Streamable HTTP `/mcp`，OAuth 2.1 或 PAT，**绝不接受浏览器 session cookie**；Phase 1 注册 23 个域名（含 1 个兼容别名、只读 OpenGame catalog、4 个 Phase 2 占位工具返回 `501 FEATURE_DEFERRED_P2`）。
- **预览隔离**：`PREVIEW_PUBLIC_ORIGIN` 把渲染出的项目 HTML/JS 放到无 cookie 子域，防不可信预览脚本带着凭据请求 `/motion-api/*`。

**证据纪律**：架构文档自己把"静态单测 / 容器栈验证 / 真实付费网关调用 / 人类视听验收"分成不同证据层，并明确"打开模板/预览不代表渲染"、"一次成功不能外推稳定率"。这与本库 `docs/00-状态契约与证据口径.md` 的四态分级是同一套思路。

---

## 二、OpenDesign 内部逻辑

### 2.1 定位与四步 loop

来自 `opendesigner.io` 官方站与 `CONTEXT.md`：Claude Design 的开源替代，本地优先、Apache-2.0、BYOK。四步循环：

1. **检测**：daemon 扫描 `$PATH` 找已装 coding-agent CLI（Claude Code / Codex / Cursor / Gemini CLI / OpenCode / Qwen 等 17–21 个适配器），启动时加载 Skills + 设计系统。
2. **发现**：第一轮先问问题——产物表面、受众、语气、规模、品牌上下文。"30 秒锁定方向"。
3. **指挥**：从 5 个确定性视觉方向选一个，OKLch 调色板 + 字体栈 + 版式姿态一起确定。
4. **交付**：Agent 写盘到项目目录，沙盒 iframe 预览，导出 HTML / PDF / PPTX / ZIP / Markdown。

**"不让模型自由发挥，动笔前先锁死需求"**——这句官方表述与本库"条件不到位就别跑"完全一致。

### 2.2 Skills 协议（这是它的真正内核）

`docs/skills-protocol.md` 全文要点：

- **基础格式沿用 Claude Code 的 `SKILL.md` 约定**：一个 skill 是一个目录，含 `SKILL.md`（manifest + 工作流指令），可选 `assets/`、`references/`。**"OD 原样读取，无需改动"**——零配置兼容现有 Claude Code skills。
- **OD 扩展是可选的 `od:` frontmatter**：`mode`（utility/prototype/deck/template/design-system/image/video/audio）、`surface`、`scenario`、`design_system.requires`、`craft.requires`、`critique.policy` 等。全部可缺省，缺省时从描述推断。
- **两种注册表分离**：功能 Skills 在 `skills/` → `/api/skills`；渲染模板在 `design-templates/` → `/api/design-templates`。用户可写根优先于内置根，同名 shadow；**每次 list 重新扫描，无 watcher、无需重启**。
- **运行时 staging**：运行前把每个激活 skill/template 连同侧文件**真实复制**到项目的 `.od-skills/` 别名目录，不用符号链接——"跨文件系统上符号链接/跨设备重命名语义不同，复制保证 references/assets 可达"。
- **DESIGN.md 注入顺序**：USAGE.md → 完整 DESIGN.md → tokens.css → 组件清单 → 富文件索引 → craft references → skill 正文。明确"design system 不复制进 CWD、不按 section 裁剪、不用 `{{design_system}}` 变量替换"。

### 2.3 craft/：品牌无关的通用工艺规则

这是很有借鉴价值的设计。有一批知识是**跨品牌通用的**（全大写字母要 ≥0.06em 字距；`var(--accent)` 每屏最多出现 2 次；`#6366f1` 是 AI 默认味的标志）。这些不写进任何单个 DESIGN.md，单独成树：

```
craft/ ├── typography.md  ├── color.md  ├── anti-ai-slop.md
       ├── accessibility-baseline.md  ├── animation-discipline.md  ├── laws-of-ux.md ...
```

Skill 通过 `od.craft.requires: [typography, color, anti-ai-slop]` 按需 opt-in。**冲突规则**：DESIGN.md 的品牌 token 优先；craft 覆盖 DESIGN.md 没写的部分。这解决了"品牌规则不重复造轮子、通用规则不漂移到品牌里"的两难。

### 2.4 架构与硬约束

来自 `docs/architecture.md` 与 `AGENTS.md`：

- **组件拓扑**：浏览器/Electron → Next.js 16 web → Express daemon → runtime registry → spawn 的 CLI 或 ACP 进程。web UI 与 `od` CLI 调**同一套 daemon HTTP API**；CLI 不是第二份业务逻辑，是同一能力的可机器读表面。
- **通信是 HTTP + SSE，不是早期草案里的 WebSocket RPC**。SSE 响应禁用代理缓冲，反向代理必须让 `/api/*` 流式路由不缓冲、不压缩。
- **单一数据根**：daemon 启动时把 `OD_DATA_DIR` 解析一次成 `RUNTIME_DATA_DIR`，SQLite、项目、artifact、凭据、插件状态全部从它派生。仓库 AGENTS.md 明确"这是唯一路径权威，不要在别处重复或即兴发明路径约定"。
- **能力双轨制**：每个用户可见能力必须同时可通过 web UI 和 `od` CLI 使用，"只有 UI 是回归"。三步闭环：daemon HTTP endpoint + `packages/contracts` 里的 DTO + web UI + CLI 子命令，同一 PR 落地。
- **一个能力一份实现**：MCP adapter 与 HTTP route 调同一个 shared domain service，用同一份持久化数据、job、provider 集成。HTTP 与 MCP 可不同传输，但收敛到同一验证与业务执行。
- **证据纪律**：`AGENTS.md` 原文"A component rendered in source is not evidence that it layers or behaves correctly in the browser"——源码里渲染了组件 ≠ 浏览器里层叠/行为正确。与本库"跑完≠做对"同源。

---

## 三、与本库的逐项对照（C 级建议）

| 维度 | OpenMotion / OpenDesign | 本库 `ai-shortdrama-workflow` | 可借鉴 |
|---|---|---|---|
| 核心载体 | SKILL.md + MOTION_DESIGN.md + DESIGN.md（Markdown 即契约） | SKILL.md + docs/ + 条件表 + research/ | 已同构；证明这条路是主流而非自制 |
| 证据分层 | observation / inference / deviation 分开；技术导出 ≠ 视觉验收 | 证据四级 + 状态四态 + R/P 判别 | 把"视觉验收"显式从"导出成功"拆出，补进 `docs/07` |
| 反冒充 | 禁整帧序列冒充重建、禁工程外改 MP4 | 禁静帧冒充视频、禁未实测标可用 | 纪律一致，可引用其原文强化 |
| 时间轴 | source time vs output time 双时钟 + edit map；帧看不出词级时间戳 | 拆解工具"时间轴对齐是拆解与复述分界线" | 直接互证，可写进 `research/07` 补证 |
| 生成决策 | 时机阶梯：复用→原生→静帧+动效→I2V→T2V→音频 | R/P 判别（随机性 vs 表示性） | R/P 判完类型后，用阶梯决定"是否花算力"，补上决策层 |
| 路由纪律 | 按意图选路，不按文件格式 | 按证据状态判断，不按文件名 | 同构，可显式写 |
| 创意可复用单元 | Motion Package v0.2：manifest + DESIGN.md 引用 + preset + 哈希清单 | 本库模板/条件表是散文件 | 可考虑给条件表加"替换契约 + 哈希清单" |
| 跨品牌工艺 | craft/ 独立树 + `od.craft.requires` opt-in | 本库无对应物 | 可建"通用工艺规则"层，避免每条 prompt 重写 |
| 能力暴露 | 一个能力一份实现，MCP/HTTP/UI/CLI 收敛 | 本库只有文档 + 一个探针脚本 | 属不同规模，不强行对标 |

### 三条最该吸收的

1. **补 `docs/07-验收与交付.md`**：把"技术导出通过"与"视觉验收通过"分成两个独立状态，任一不通过都要显式说——直接采用 OpenMotion 复刻 Skill §6/§7 的写法。
2. **补"生成时机阶梯"到 R/P 判别之后**：判完 R（多 seed 可解）还是 P（改条件/换引擎）后，再按"复用→原生实现→静帧+原生动效→I2V→T2V→音频"决定是否真的调 8GB 模型。这能防止"把 P 当 R 跑"和"一律生成视频"。
3. **建"通用工艺规则"层**（对标 craft/）：把"每条提示词自足、禁写沿用上文、时长写确定值"（老胡系统）+ "全大写要字距、AI 默认色规避"这类跨品牌规则，从单条 prompt 里抽出来，作为可 opt-in 的规则树。

---

## 四、诚实边界（不可越过的口径）

- 本轮**只读了官方文档与源码文本**，未 clone、未安装、未运行任何命令、未编译、未连任何模型。**不声称"这两个工具在本机可用"**。
- 所有能力描述均为 **B 级（官方仓库原文）**。仓库文档自己反复声明"文档可达 ≠ 实际制作证明"、"一次成功 ≠ 稳定率"、"宿主 Agent 是否被模型实际读到无法由 MCP 保证"——这些限制原样继承，不放大。
- OpenMotion 文档明确区分 **Phase 1 已实现** 与 **Phase 2 计划**：Brand Kit capture/import、云端 ASR、帧锚定批注、云端托管游戏、多步 Workflows 等均返回 `501 FEATURE_DEFERRED_P2`。不要把计划能力写成可用。
- 两者都**不提供视频生成模型本体**。OpenMotion 走统一 Model Gateway（付费）或本地 mock 或自选 ComfyUI；OpenDesign 走 BYOK 或本地 CLI。本库 8GB 路线仍需自己接 ComfyUI，本文不改变这一事实。
- 网页营销信息（粉丝数、Star 数、"277 Skills / 152 设计系统"等）来自官方站/第三方报道，属二手，未复核，不作实测引用。
- 用户提到的 "opendesign" 与项目里已有的 OpenMontage 是**不同项目**；本文未读 OpenMontage 源码，不对其内部逻辑下结论。

## 来源（全部为 canonical 仓库，读取版本见上表 HEAD）

- OpenMotion `AGENTS.md`、`docs/motion-md.md`、`docs/product/architecture.md`、`docs/skills.md`、`skills/openmotion-recreate/SKILL.md`
- OpenDesign `AGENTS.md`、`CONTEXT.md`、`docs/architecture.md`、`docs/skills-protocol.md`、`docs/modes.md`
- 官方站 `open-design.ai/faq`、`opendesigner.io/zh`（仅用于产品定位，二手）
