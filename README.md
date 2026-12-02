# AI & Agent Daily — AI / LLM / Agent 实战与研究雷达

> 工作日 08:00 精选 60% Agent 实战技巧与开源工具 + 40% LLM/Agent 前沿研究，周日汇总本周 Top 5 周报。严格过滤融资八卦、纯情绪水文与套壳推广，100% 公开外网一手信源，宁缺毋滥。

**在线阅读站（手机友好 + 一键复制摘要）**：https://Osovey.github.io/ai-agent-daily/  |  **RSS 订阅**：https://Osovey.github.io/ai-agent-daily/feed.xml  |  **更新提醒**：点击右上角 `Watch -> Custom -> Issues`

## 🧭 置顶常青实战指南

- **[AI 与 Agent 实战进阶指南：从“陪聊工具”到“本地工程搭档”](guides/ai-agent-practical-guide.md)** — 系统拆解底层模型、云端对话窗与本地智能体三层架构，讲透斜杠命令（/grill-me、/plan、/compact、/review）、上下文工程、验证闭环、Rules/Skills/MCP 与高质量 X 信息源。

## 🔥 最新一期日报（2026-12-02）

> 完整归档文件：[daily/2026-12/2026-12-02.md](daily/2026-12/2026-12-02.md)

## 2026-12-02｜编码 Agent 的“先访谈再施工”工作流、MCP 瘦身与动态沙箱研究观察

### ⚡ 今日速览（1 分钟抓重点）
- **看点 1**：开工前用 `/grill-me` 强迫 Agent 反过来拷问需求，能用 10 分钟前期摩擦省掉后面 80% 返工。
- **看点 2**：接入多个 MCP 工具时，“让 Agent 先写过滤脚本再返回摘要”比直接灌原始 JSON 省下数倍上下文且显著降低幻觉。
- **看点 3**：近期顶流研究指向同一个共识——拉长推理步数或盲目并发采样没有免费午餐，决定 Agent 上限的是可执行验证闭环与干净的上下文护栏。

### 🛠️ Agent 实用技巧与热门开源工具

#### 1. 用“主动制造摩擦”终结返工：`/grill-me` 技能实战（[mattpocock/skills](https://github.com/mattpocock/skills) · [Antigravity Docs](https://antigravity.google/docs)）
- **解决痛点**：给编码 Agent 一句模糊需求就让它直接改代码，往往产出偏离预期的“一次性垃圾”，反复修改反而越改越乱。
- **核心原理**：将需求拆解成一颗“设计决策树”，在写第一行代码前强迫模型围绕架构边界、异常分支和交互细节逐轮向人类发问，先把隐性假设全部显式锁死。
- **立刻上手**：下次启动新功能或脚本前，在 Antigravity / Claude Code / Codex 中直接这样起手：
  ```text
  /grill-me 我想在当前仓库加一个每日 Markdown 转静态网页并带全文搜索的构建脚本。先别写代码，逐轮把边界条件、目录约定和兼容性问题问清楚，对齐后再输出 docs/spec.md。
  ```
- **避坑提醒**：只用于中等以上复杂度的功能或新项目；改一行文案或明确小 Bug 没必要走完整访谈，直接指令更高效。

#### 2. 给 MCP 接上“数据漏斗”：防止工具响应撑爆上下文（[Model Context Protocol](https://modelcontextprotocol.io/) · [OpenAI Codex CLI](https://github.com/openai/codex)）
- **解决痛点**：同时连接 GitHub、文档、数据库等多个 MCP Server 后，几次工具调用返回的冗长 JSON 很快撑满上下文窗口，引发注意力分散（Context Rot）。
- **核心原理**：工具原始输出包含大量无关元数据；将“粗拉取 + 过滤聚合”下沉到本地脚本或最小查询参数中，只把决策所需的精炼结果送回对话上下文。
- **立刻上手**：在项目根目录的 `AGENTS.md` 里补充两条硬约束：
  ```markdown
  - 调用外部 MCP 或 CLI 查列表/日志时，优先限定字段与时间窗口，不要把超过 200 行的原始 JSON 直接贴进上下文。
  - 完成一个独立子阶段后，主动提醒或执行 `/compact` 压缩过程日志，再进入下一阶段。
  ```
- **避坑提醒**：过滤脚本本身要保留关键错误码和时间戳，避免“过度裁剪”导致排障丢失根因线索。

#### 3. 用极简 `AGENTS.md` 为任意仓库建立行为护栏（[Anthropic Engineering](https://www.anthropic.com/engineering/building-effective-agents)）
- **解决痛点**：每次新开会话都要重复交代“用什么包管理器、怎么跑测试、不要为了过测删断言”，既费口舌又容易漏。
- **核心原理**：现代主流 Coding Agent（Codex / Claude Code / Antigravity / Muse Code）启动时都会优先加载仓库根规范文件，将其作为常驻行为约束。
- **立刻上手**：在项目根目录新建不超过 20 行的 `AGENTS.md`：
  ```markdown
  # Project Rules
  - Runtime: Python 3.12 (stdlib preferred, no unnecessary third-party deps)
  - Verify before finish: `python3 -m unittest discover -s tests`
  - Ask for plan approval before editing > 3 files
  - Never delete or weaken existing tests to make CI pass
  ```
- **避坑提醒**：规则文件切忌写成几千字的冗长手册——越短越硬的 5~10 条规则遵守率最高，超过一屏反而稀释注意力。

### 🔬 LLM / Agent 前沿研究与工程洞察

#### 1. 终端编码 Agent 从“静态题库”迈向“动态环境演化闭环”（[Hugging Face Daily Papers](https://huggingface.co/papers)）
- **解决什么痛点**：传统代码评测多停留在单文件函数补全，与真实开发中“配环境 → 改多文件 → 跑测试 → 看报错自修复”的长程闭环脱节严重。
- **核心思路直觉**：近期高频研究转向让 Agent 在真实隔离沙箱中直接交互并基于执行结果迭代演化训练任务，使模型学会从真实的编译/测试失败信号里自我纠错，而不只是背诵静态代码模式。
- **工程启发**：日常用 Agent 写代码时，**最值钱的投入不是反复打磨形容词，而是给它配一条一键可跑的自动化验证命令**（单测、校验脚本或浏览器检查）。
- **阅读评级**：`建议精读` ｜ **长期价值**：高。无论底层模型如何迭代，“可验证反馈闭环”都是决定 Agent 交付可靠性的底层第一性原理。

#### 2. 开放场景下 Test-Time Scaling 的边际递减与护栏必要性（[Hugging Face Daily Papers](https://huggingface.co/papers) · [arXiv cs.AI](https://arxiv.org/list/cs.AI/recent)）
- **解决什么痛点**：许多模型在单点推理榜表现突出，但在“检索 + 编程 + 工具调用”交织的通用长程任务里成功率显著下滑。
- **核心思路直觉**：研究观察表明，单靠堆叠更多串行思考步数或盲目并行采样，并不能保证成功率线性上升；缺乏结构化记忆清理与早期纠错检查点时，额外算力往往只是在放大前几步已经走偏的假设。
- **工程启发**：当 Agent 针对同一个报错连续修复 3 轮仍在原地打转时，**立刻停止继续追问**——用 `git checkout` 回滚，清空脏上下文并从源头重新定位问题。
- **阅读评级**：`速览` ｜ **长期价值**：中高。随着模型长程推理能力提升，单次试错上限会放宽，但“早停回滚 + 上下文隔离”仍是防失控的核心工程纪律。

### 🧪 今日 15 分钟小实验
选一个你正在维护的代码目录：
1. 在根目录放一份 10 行以内的 `AGENTS.md`，写明**一键测试/校验命令**；
2. 用 `/grill-me` 让你的本地 Agent 针对一个小需求先采访你 5 分钟，输出简短 `spec.md`；
3. 让它按计划改完并**自己跑通验收命令**后再交给你审查 `git diff`，亲身对比与传统直接提问的返工差异。

## 📅 工作日日报归档（周一至周五 08:00）

| 日期 | 本期主题 | 核心看点 | 阅读 |
| :--- | :--- | :--- | :--- |
| `2026-12-02` | 编码 Agent 的“先访谈再施工”工作流、MCP 瘦身与动态沙箱研究观察 | 首期样刊（60% 实战技巧与开源工具 + 40% 前沿研究）：拆解 /grill-me 技能包与 MCP 最小返回原则，解读终端编码 Agent 环境演化与 Test-Time Scaling 瓶颈。 | [Markdown](daily/2026-12/2026-12-02.md) / [网页版](https://Osovey.github.io/ai-agent-daily/daily/2026-12-02.html) |

---

## ⚙️ 发刊节奏与参与方式
- **周一至周五 08:00（北京时间）**：聚焦 **60% Agent 实用技巧与热门开源工具**（痛点 + 原理 + 可抄命令/Prompt + 避坑）+ **40% LLM/Agent 前沿研究**（工程直觉 + 速览/精读评级）。
- **周六休刊不凑水**；**周日 08:00**：自动提炼「本周 Top 5 必看精华周报」。
- **邮件订阅 & 互动打卡**：点击仓库右上角 **Watch → Custom → Issues** 即可在每期发布时收到提醒，欢迎在对应 Issue 底下交流讨论。
- **自定义信源与过滤词**：直接编辑 [`config/sources.json`](config/sources.json)。
