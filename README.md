# AI 代充客服一问一答手册

覆盖 ChatGPT（Plus / Pro / Codex）、Claude（Pro / Max / Claude Code）、Gemini（AI Pro / Ultra）、Cursor、Grok（SuperGrok）等海外 AI 会员代充全场景客服话术与排查技巧。

## 网页功能

- **极速全文检索**：支持按 `/` 或 `Cmd/Ctrl + K` 聚焦搜索，支持搜编号（如 `Q20`）、英文报错词（如 `401`、`Unusual`、`automatic review`）或中文场景（如 `降智`、`锁区`、`开票`）。
- **一键复制纯文本**：点击任意话术按钮自动去除 Markdown 标记，可直接粘贴发送给微信/企微客户。
- **高频快捷指令条**：顶栏内置 `/须知` `/结单` `/负载` `/2fa` `/违规` `/质保` `/claude` `/锁区` `/开票` `/排查` `/续费` 一键复制。
- **内部技巧隐藏开关**：右上角可一键关闭「内部技巧、一眼定责矩阵与沟通红黑榜」，方便向客户展示屏幕。

## 如何更新内容

直接编辑 [AI代充客服一问一答手册.md](./AI代充客服一问一答手册.md)，然后运行以下命令重新生成 `index.html` 并推送即可：

```bash
python3 build_site.py
git add -A && git commit -m "update manual" && git push
```
