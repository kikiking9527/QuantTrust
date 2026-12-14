# QuantTrust OpenCode 配置安装

本包包含项目级 OpenCode 配置和 5 个 Agent（Router + 4 个执行 Agent）。

## 安装
将 `opencode.json` 和 `.opencode/` 复制到 QuantTrust 仓库根目录。不要覆盖你已有的配置；如果已经有 `opencode.json`，请先备份并合并 JSON 字段。

## 模型分工
- 默认主 Agent：Router（任务调度入口）
- Router：`opencode-go/gpt-6-luna`
- Build：`opencode-go/deepseek-v4-pro`
- Plan：`opencode-go/gpt-6-luna`
- Reviewer：`opencode-go/glm-5.4`
- Fast Build：`opencode/deepseek-v4.1-flash-free`

模型 ID 根据你提供的 `opencode models` 输出填写。若服务商目录中某个 ID 不可用，OpenCode 会报模型不可用；不要自行猜测替代 ID。

## 使用
在 QuantTrust 项目根目录启动 OpenCode。主会话默认使用 Router。
直接用自然语言描述需求即可，无需指定 Agent，Router 会自动判断任务类型并调度：
- 简单任务（文档/配置/简单 CRUD/UI 调整）→ fast-build
- 复杂任务（新模块/新 API/权限/合约）→ plan → build → reviewer
- 代码与安全审查 → reviewer
- 项目分析 / 路线规划 → plan

改动默认主 Agent 后，需在 OpenCode 中执行 `/reload` 或开启新会话才会生效。

## 注意
本配置是项目级配置，不会改动 `~/.local/share/opencode/auth.json` 或你的 API 凭证。安装前请备份现有项目配置。
