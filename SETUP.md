# 3 分钟上线指南（SETUP）

本仓库所有脚本仅依赖 **Python 3 标准库**，无需安装任何第三方依赖。推上 GitHub 后自动按以下节奏运行：
- **周一至周五 北京时间 08:00**：抓取纯公开一手源，按 **60% Agent 实用技巧与热门开源工具 + 40% LLM/Agent 研究进展** 输出 5 分钟分层日报（料少发微刊，无达标静默跳过不凑水）。
- **周六**：休刊不硬凑。
- **周日 北京时间 08:00**：自动综合本周工作日日报，生成 **「本周 Top 5 必看精华周报」**。

---

## 第 1 步：在个人 GitHub 创建公开空仓库

用你的个人 GitHub 账号 **`Osovey`** 新建一个公开空仓库：`https://github.com/new` → Repository name 填 **`ai-agent-daily`**（Public，保持空仓库，不要勾选 README / `.gitignore`）。

## 第 2 步：推送已初始化好的本地仓库

> 本仓库已单独配置好局部 Git 身份为 `Osovey <349271901@qq.com>` 并完成了首次提交和远程地址绑定，直接推送即可：

```bash
cd ~/Desktop/ai-agent-daily
git push -u origin main
```

## 第 3 步：在 GitHub 配置 1 个模型 API Key（Secrets）

进入仓库页面 **Settings → Secrets and variables → Actions**：

1. 在 **Secrets** 页签点击 **New repository secret**，添加：
   - Name: `LLM_API_KEY`
   - Value: 你的公开大模型 API Key（支持 DeepSeek / Gemini / OpenAI / OpenRouter / Qwen 等任意兼容接口）
2. （可选）如果不使用默认的 DeepSeek，在旁边的 **Variables** 页签点击 **New repository variable** 按需配置：

| 模型服务 | `LLM_PROVIDER` | `LLM_BASE_URL` | `LLM_MODEL` |
| :--- | :--- | :--- | :--- |
| **DeepSeek（默认，极低成本）** | *(留空)* | *(留空，默认 `https://api.deepseek.com/v1`)* | *(留空，默认 `deepseek-chat`)* |
| **Google Gemini（原生接口）** | `gemini` | *(留空)* | `gemini-2.5-flash` |
| **OpenAI** | `openai` | `https://api.openai.com/v1` | `gpt-4.1-mini` |
| **OpenRouter / 其他兼容中转** | `openai` | 你的中转 `/v1` 地址 | 对应模型 ID |

> 即使暂时还没填 `LLM_API_KEY`，工作流也会自动降级输出结构化候选列表，保证整条流水线不报错。

## 第 4 步：开启 GitHub Pages（手机与社交分享秒开阅读）

1. 进入仓库 **Settings → Pages**
2. **Build and deployment → Source** 选择 **`GitHub Actions`**（保存即可）。

## 第 5 步：手动试跑一次验收

1. 进入仓库 **Actions → AI & Agent Daily and Weekly Radar**
2. 点击右侧 **Run workflow**（可自由选择 `mode = daily` 或 `weekly`，首次想覆盖今日样刊实测可勾选 `overwrite = true`）
3. 等待约 30 秒绿灯后检查：
   - 仓库首页 `README.md` 已置顶最新一期并带上在线阅读链接；
   - **Issues** 里自动出现了今日讨论帖（读者点右上角 **Watch → Custom → Issues** 即可每日收邮件提醒）；
   - 打开 `https://Osovey.github.io/ai-agent-daily/` 即可手机端丝滑阅读，每篇顶部支持**「一键复制分享摘要」**与 RSS 订阅！

---

## 日常自定义

- **增删信源或屏蔽词**：直接编辑 [`config/sources.json`](config/sources.json)（含 `github_trending_repos`、`github_releases`、`rss_feeds` 和 `blacklist_patterns`）。
- **本地私密小红书草稿**：`.gitignore` 已默认忽略 `xhs-drafts/` 目录，本地存放小红书改写稿永远不会被误推到公开仓库。
