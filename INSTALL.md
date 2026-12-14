# QuantTrust OpenCode 配置安装

本包包含项目级 OpenCode 配置和 4 个 Agent。

## 安装
将 `opencode.json` 和 `.opencode/` 复制到 QuantTrust 仓库根目录。不要覆盖你已有的配置；如果已经有 `opencode.json`，请先备份并合并 JSON 字段。

## 模型分工
- 默认主 Agent：Build
- Build：`opencode-go/deepseek-v4-pro`
- Plan：`opencode-go/gpt-6-luna`
- Reviewer：`opencode-go/glm-5.4`
- Fast Build：`opencode/deepseek-v4.1-flash-free`

模型 ID 根据你提供的 `opencode models` 输出填写。若服务商目录中某个 ID 不可用，OpenCode 会报模型不可用；不要自行猜测替代 ID。

## 使用
在 QuantTrust 项目根目录启动 OpenCode。主会话默认使用 Build。
可以在对话中要求主 Agent：
- “先调用 plan 子 Agent 制定实现计划，再执行。”
- “完成后调用 reviewer 子 Agent 做只读审查。”
- “把简单文档/CRUD 子任务交给 fast-build。”

## 注意
本配置是项目级配置，不会改动 `~/.local/share/opencode/auth.json` 或你的 API 凭证。安装前请备份现有项目配置。
