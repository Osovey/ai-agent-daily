# AI & Agent Daily — AI / LLM / Agent 实战与研究雷达

> 工作日 08:00 精选 60% Agent 实战技巧与开源工具 + 40% LLM/Agent 前沿研究，周日汇总本周 Top 5 周报。严格过滤融资八卦、纯情绪水文与套壳推广，100% 公开外网一手信源，宁缺毋滥。

**在线阅读站（手机友好 + 一键复制摘要）**：https://Osovey.github.io/ai-agent-daily/  |  **RSS 订阅**：https://Osovey.github.io/ai-agent-daily/feed.xml  |  **更新提醒**：点击右上角 `Watch -> Custom -> Issues`

## 🧭 置顶常青实战指南

- **[AI 与 Agent 实战进阶指南：从“陪聊工具”到“本地工程搭档”](guides/ai-agent-practical-guide.md)** — 系统拆解底层模型、云端对话窗与本地智能体三层架构，讲透斜杠命令（/grill-me、/plan、/compact、/review）、上下文工程、验证闭环、Rules/Skills/MCP 与高质量 X 信息源。

## 🔥 最新一期日报（2026-12-04）

> 完整归档文件：[daily/2026-12/2026-12-04.md](daily/2026-12/2026-12-04.md)

## 2026-12-04｜eBPF 约束 Agent 沙盒、Rust 3D 引擎与「局部正确、全局出错」陷阱

### ⚡ 今日速览（1 分钟抓重点）
- **看点 1**：`ActPlane` / `AgentSight` 把 eBPF + BPF LSM 下沉到 Linux 内核，拦截 Agent 绕过工具层用 Bash/Python 偷跑的越权行为，并把可读语义反馈喂回上下文循环。
- **看点 2**：纯 Rust 3D B-rep 引擎 `forma`（5195★）把无头 Blender 从 ~953 MB 压到 ~1.7 MB，用声明式管道语法和 MCP Server 让 Agent 直接输出可打印实体模型。
- **看点 3**：今日两篇研究共同戳破「拆碎就能变强」的幻想——8,000+ 预注册工作流证明多 Agent 交接极易打破全局约束、成本反超单 Agent 5 倍以上；真实部署项目中 57 次 Agent 提交竟藏着 95 个过测却全局出错的缺陷。

### 🛠️ Agent 实用技巧与热门开源工具

#### 1. Agent harnesses need their eBPF：用内核级信息流控管住 Agent 执行边界（[文章](https://ut-infraai.github.io/2026/12/01/agent-harnesses-need-their-ebpf/) / [HN 讨论](https://news.ycombinator.com/item?id=50740535)）
- **解决痛点**：传统 Agent 安全护栏只拦 JSON Tool Call——只要模型手写一段 `python -c` 或拉起子进程就能轻松绕过；而常规 OS 沙盒只认粗粒度目录权限，报错也是冷冰冰的 `EPERM`，既管不住「先改代码必须跑完测试才能 commit」这类因果约束，还容易把 Agent 卡死在盲目重试里。
- **核心原理**：文章结合 eunomia-bpf 生态的开源项目 [ActPlane](https://github.com/eunomia-bpf/ActPlane) 与 [AgentSight](https://github.com/eunomia-bpf/agentsight) 指出，策略上下文应留在 Harness 层，但强制执行必须下沉到 **Linux 内核 eBPF / BPF LSM**。`ActPlane` 通过 `actplane.yaml` 声明信息流控制（IFC）规则并编译为预构建 CO-RE eBPF 字节码，透明追踪整棵进程树与文件/网络系统调用；违规时不仅拦截，还能把「为什么被拦、缺哪步前置动作」转成语义提示喂回 Agent。配套的 `AgentSight` 则像 Agent 世界的 `top`/`strace`，可关联 TLS 加密模型请求与底层系统调用。
- **立刻上手**：
  ```bash
  # 1. 安装 ActPlane（预构建 CO-RE eBPF，仅需 Rust 工具链，无需重装 clang/llvm）
  cargo install actplane

  # 2. 初始化规则模板、校验并检查宿主机内核 Hook 支持情况
  actplane init
  actplane compile
  actplane doctor

  # 3. 用 eBPF 策略沙盒托管 Claude Code 执行任务
  sudo -E actplane run claude -p "review this repo"

  # 4. 配套观测：使用 AgentSight 实时查看 Agent 会话与系统动作
  cargo install agentsight
  agentsight top
  ```
- **避坑提醒**：eBPF 与 BPF LSM 强依赖较新的 Linux 内核及特权加载权限（`sudo`）；macOS/Windows 本地开发需在 Linux 虚拟机或带内核支持的容器宿主机中使用，不能直接裸跑内核探针。

#### 2. wrong-nebula/forma：1.7 MB 纯 Rust 替代无头 Blender 的 Agent 3D 引擎（[仓库](https://github.com/wrong-nebula/forma)）
- **解决痛点**：让 Coding Agent 驱动无头 Blender 写 `bpy` 脚本做 3D 建模时，往往要拖着近 1 GB 的运行时（约 953 MB）、冷启动慢，而且模型极易把脆性的顶点/边数字索引写错，导致非流形破面。
- **核心原理**：`forma`（5195★，Rust）专为 AI Agent 重写了双精度多面体 B-rep 建模内核、CLI 与 MCP Server，体积仅约 1.2～1.7 MB。它用声明式链式语法 `forma-pipe`（例如 `box(4, 2, 0.4) | cut(cyl(0.5, 1))`）和语义化拓扑选择器（`top`、`sides`、`top_rim`、`outer_rim`）取代数字 ID，配合 BVH 局部化的布尔运算保证几何体始终闭合（manifold），并内置零 GPU 渲染器直接吐出多视角 PNG/SVG 供视觉模型自检，支持导出 GLB、STL、3MF、OBJ、STEP。按仓库自测基准，冷启动导出比无头 Blender 快约 77～89 倍。
- **立刻上手**：
  ```bash
  # 方式 A：零安装直接用 npx (WASM) 求值并导出 GLB
  npx -y forma-3d eval --strict --out part.glb script.forma

  # 方式 B：编译原生 Rust 二进制并同时输出 3D 模型 + 预览图 + 矢量图
  git clone https://github.com/wrong-nebula/forma.git && cd forma
  cargo build --release
  ./target/release/forma eval --strict --out flange.glb --render flange.png --draw flange.svg script.forma
  ```
  接入 Claude / Cursor 等客户端的 MCP 配置：
  ```json
  {
    "mcpServers": {
      "forma": {
        "command": "npx",
        "args": ["-y", "-p", "forma-3d", "forma-3d-mcp"]
      }
    }
  }
  ```
- **避坑提醒**：`forma` 定位是参数化实体 / CAD 构件建模，不适合有机生物雕塑或复杂 PBR 光影渲染；复杂多步布尔链路后建议加 `--strict` 并查看渲染预览图确认结构意图。

#### 3. finiteloop/truss：专为「Agent 写代码」设计的契约与证明编程语言（[仓库](https://github.com/finiteloop/truss) / [HN 讨论](https://news.ycombinator.com/item?id=50733838)）
- **解决痛点**：传统编程语言优先考虑人类手写和阅读的简洁度，但当代码主力变成 AI Agent 后，真正的瓶颈变成「如何低成本验证 Agent 没写错边界条件和副作用」，而不是省几行键盘敲击。
- **核心原理**：Bret Taylor 发起的实验性语言 `Truss` 反其道而行之——用 Rust 实现自举编译器与工具链，把负担从人类编写便利性转移到编译期形式化验证。每个函数和包都围绕 `requires`（前置条件）、`ensures`（后置保证）、`terminates`（终止性证明）与 `effects`（状态/内存副作用边界）构建契约；实现方发布包时必须附带预生成的 `package.proof` 证明文件。虽然让 Agent 搜索并生成证明需要消耗更多前置 Token，但下游依赖方只需用 `truss proof check` 快速重放校验即可确认行为严格满足契约，校验速度远高于从头推导。
- **立刻上手**：
  ```bash
  # 克隆仓库并使用 Cargo 与宿主 C 链接器构建引导编译器（详见仓库 README）
  git clone https://github.com/finiteloop/truss.git && cd truss
  cargo build --release

  # 典型日常工作流：检查包契约、更新实现证明、独立重放校验
  truss check <package>
  truss proof update
  truss proof check
  ```
- **避坑提醒**：目前仍是早期实验性语言原型，标准库（排序、哈希、编码等）仍在演进中，且让 Agent 构造复杂循环不变量与证明的 Token 开销显著高于普通语言，适合关注下一代 AI-Native 语言范式的团队跟进参考。

#### 4. w01fb0ss/PiBot：本地优先的多 Agent 桌面工作台，支持 ACP 编排 Claude Code 与 Codex（[仓库](https://github.com/w01fb0ss/PiBot)）
- **解决痛点**：很多人同时开着 Claude Code、Codex、浏览器和 MCP 工具，切换终端与审批窗口很割裂，远程离开电脑时也无法安全确认高危操作。
- **核心原理**：`PiBot`（829★，TypeScript，支持 macOS / Windows / Linux）是一款零遥测的本地优先桌面应用。它通过 **ACP（Agent Client Protocol）** 把 Claude Code、Codex 等外部 Agent 作为团队 Bot 拉进同一个群聊式工作台协同分工，同时内置浏览器、Computer Use 与自定义 **MCP Connections** 管理；所有涉及高风险的系统动作都会触发人类在环（Human-in-the-loop）确认，并支持从手机端远程审批。
- **立刻上手**：
  ```bash
  # 可直接下载 pibot.space / GitHub Releases 桌面安装包，或从源码启动开发版：
  git clone https://github.com/w01fb0ss/PiBot.git && cd PiBot
  nvm use       # 切换至 .nvmrc 指定 Node 版本
  pnpm install
  pnpm dev
  ```
  启动后在 **Connections** 面板添加本地或远程 MCP Server，即可在工作台按 ACP 协议接入现有 Coding Agent。
- **避坑提醒**：把多个拥有 shell 与 Computer Use 权限的 Agent 串进同一工作台会放大误操作半径，务必保留高危命令人工审批开关，并对接入的第三方 MCP 工具参数 schema 做白名单审计。

### 🔬 LLM / Agent 前沿研究与工程洞察

#### 1. What Survives Preregistered Testing in Multi-Agent Handoffs?（[论文](https://arxiv.org/abs/2612.04274) / [HF Papers](https://huggingface.co/papers/2612.04274)）
- **解决什么痛点**：当用户提出带联合互斥约束的需求（例如「发货晚一周可以，或者改包装可以，但**两者不能同时发生**」），编排器拆给两个并行子 Agent 各自检查都通过，合并后却违背全局规则——也就是「部分全对、合起来错了」。工程上大家爱加各种交接技巧（给子 Agent 传完整上下文、强制结构化摘要、让合并者重读原题），但到底哪些技巧真能跨任务泛化，一直缺乏无偏检验。
- **核心思路直觉**：UMass Amherst、Georgia Tech、Duke 与 UIUC 研究团队设计了**完全不用 LLM 当裁判、纯精确评分**的 7 层预注册（hash-frozen）评测基准，横跨 **8,000+ 条工作流与 9 个模型家族**（含 `GPT-6.1` 两档、`gpt-oss-20b`、`Gemma-4-12B`、`GLM-4.7-Flash` 等）。结果非常清醒：绝大多数「看上去很美」的交接改造在换到新任务分布或跑等价性检验后都不成立（比如在 `Qwen3-8B` 原集有效的「合并时重读原请求」，换到新任务就失效）；而在前沿模型上，改可见性或交接格式带来的差异大多落在一个狭窄的 ±10 分等价区间内。反而是**由单个 Agent 直接读取完整请求的基线架构在质量—成本比上从未被击败，在 GPT-6.1 上的开销不到并行多 Agent 方案的五分之一（<20%）**。
- **工程启发**：新需求别一上来就画 Orchestrator + N 个 Subagent 的架构图。先把「单上下文 + 完整约束」当默认基线跑通；只有当单上下文确实装不下或必须并发隔离时，才拆多 Agent，并把「全局跨子任务约束断言」写进确定性合并校验器，而不是靠提示词祈祷子 Agent 自觉对齐。
- **阅读评级**：`建议精读` ｜ **长期价值**：极高——用严格的预注册统计学方法拆穿了大量「多 Agent 伪优化」，单上下文优先与确定性全局校验原则长期有效。

#### 2. Locally Correct, Globally Wrong: The Defects Humans Had to Catch in an Agent-Built System（[论文](https://arxiv.org/abs/2612.04234v1)）
- **解决什么痛点**：Coding Agent 跑通了单测、CI 全绿，合进仓库后一到真实集成或人类试用却频频翻车。这类「过了测试依然要人类返工」的隐性缺陷到底长什么样？
- **核心思路直觉**：作者团队对一个由 AI Coding Agent 参与构建的真实已部署软件系统做了「归因追踪（blame linkage）」，顺藤摸瓜把 Agent 提交的代码与后续人类修复提交一一对应，在 **57 个 Agent Commit 中定位出 95 个实际缺陷**。对照传统的函数级错误分类法，作者发现大量真实缺陷根本不在函数内部语法或逻辑里，而是集中暴雷在两类**系统级全局问题**：**不一致的单一事实来源（inconsistent sources of truth）** 与 **不完整的变更传播（incomplete change propagation）**——而且**只有少数**这类结构性缺陷被自动化测试拦截下来。
- **工程启发**：给 Coding Agent 配 CI 不能只盯着覆盖率和局部单元测试；PR 审查清单与自动化检查必须显式覆盖「跨模块状态唯一性（配置/Schema/常量是否出现多份拷贝）」和「关联调用方、文档、迁移脚本是否同步修改」，必要时在 `REVIEW.md` 里强制列出高耦合文件的联动核对表。
- **阅读评级**：`建议精读` ｜ **长期价值**：高——精准命名了当前 Coding Agent 最核心的能力盲区（局部对、全局错），对设计仓库级护栏与人工 Review 焦点极具指导意义。

### 🧪 今日 15 分钟小实验
围绕今天两篇论文共同指出的「全局约束与变更传播盲区」，花 15 分钟给你当前主力仓库加一道防线：
1. 在仓库里找一个最容易被 Coding Agent「改了一处忘改另一处」的耦合点（例如 API Schema 与前端类型、环境变量定义与部署模板、或互斥业务规则）。
2. 把这条跨文件不变量写成一条确定性检查脚本或 `REVIEW.md` 强制核对项（例如用 `rg`/AST 检查两处枚举或字段名是否严格一致），再刻意让你的 Coding Agent 只改其中一侧并跑一遍检查——亲手验证「局部单测全绿时，全局守卫能不能把漏改拦下来」。

## 📅 工作日日报归档（周一至周五 08:00）

| 日期 | 本期主题 | 核心看点 | 阅读 |
| :--- | :--- | :--- | :--- |
| `2026-12-04` | eBPF 约束 Agent 沙盒、Rust 3D 引擎与「局部正确、全局出错」陷阱 | 今日精选 Agent Harness 内核级 eBPF 策略引擎 ActPlane/AgentSight、面向 Agent 的纯 Rust 3D 引擎 forma、契约证明语言 Truss、本地多 Agent 工作台 PiBot，以及多 Agent 交接预注册评测与编码 Agent 全局缺陷两篇实证研究。 | [Markdown](daily/2026-12/2026-12-04.md) / [网页版](https://Osovey.github.io/ai-agent-daily/daily/2026-12-04.html) |
| `2026-12-03` | Agent 配置安全审计、AREC 录屏上下文与极简 Harness 反思 | 今日精选 Rust 安全审计器 safe-anything、Agent 可读录屏 clipy、Claude Code 远程 MCP 与 REVIEW.md 更新、代码驱动 SVG 绘图技巧，以及 Freehand 极简 Harness 与编码 Agent 反馈上限两篇研究。 | [Markdown](daily/2026-12/2026-12-03.md) / [网页版](https://Osovey.github.io/ai-agent-daily/daily/2026-12-03.html) |
| `2026-12-02` | Agent Harness 图解、热函数 Rust 化与零数据自进化 | 今日精选 Agent Harness 可视化拆解、fast-anything 热函数 Rust 化工作流、skill-distill 会话蒸馏技能，以及零数据 on-policy 自进化与长程 Agent 风险对齐两篇论文。 | [Markdown](daily/2026-12/2026-12-02.md) / [网页版](https://Osovey.github.io/ai-agent-daily/daily/2026-12-02.html) |

---

## ⚙️ 发刊节奏与参与方式
- **周一至周五 08:00（北京时间）**：聚焦 **60% Agent 实用技巧与热门开源工具**（痛点 + 原理 + 可抄命令/Prompt + 避坑）+ **40% LLM/Agent 前沿研究**（工程直觉 + 速览/精读评级）。
- **周六休刊不凑水**；**周日 08:00**：自动提炼「本周 Top 5 必看精华周报」。
- **邮件订阅 & 互动打卡**：点击仓库右上角 **Watch → Custom → Issues** 即可在每期发布时收到提醒，欢迎在对应 Issue 底下交流讨论。
- **自定义信源与过滤词**：直接编辑 [`config/sources.json`](config/sources.json)。
