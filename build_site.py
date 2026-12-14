#!/usr/bin/env python3
"""
将 AI代充客服一问一答手册.md 构建为单文件零依赖静态网页 index.html。
"""

import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MD_PATH = ROOT / "AI代充客服一问一答手册.md"
OUT_PATH = ROOT / "index.html"


def strip_md_for_copy(text: str) -> str:
    """将话术转为发给微信/企微客户时最干净的纯文本（去除 ** 和反引号）。"""
    t = text.strip()
    t = re.sub(r"\*\*(.+?)\*\*", r"\1", t)
    t = re.sub(r"`([^`]+)`", r"\1", t)
    # 清理多余空行
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t


def render_inline_md(text: str) -> str:
    """将行内 Markdown（加粗、行内代码、换行）安全转为 HTML。"""
    escaped = html.escape(text)
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"`([^`]+)`", r"<code>\1</code>", escaped)
    return escaped


def render_block_md(text: str) -> str:
    """将回答正文块转为语义化 HTML（段落 + 列表）。"""
    lines = text.strip().splitlines()
    out = []
    in_ul = False
    in_ol = False
    para_buf = []

    def flush_para():
        nonlocal para_buf
        if para_buf:
            out.append("<p>" + "<br>".join(render_inline_md(l) for l in para_buf) + "</p>")
            para_buf = []

    def close_lists():
        nonlocal in_ul, in_ol
        if in_ul:
            out.append("</ul>")
            in_ul = False
        if in_ol:
            out.append("</ol>")
            in_ol = False

    for raw in lines:
        line = raw.strip()
        if not line:
            flush_para()
            close_lists()
            continue
        m_ul = re.match(r"^[-*]\s+(.+)$", line)
        m_ol = re.match(r"^\d+\.\s+(.+)$", line)
        if m_ul:
            flush_para()
            if in_ol:
                out.append("</ol>")
                in_ol = False
            if not in_ul:
                out.append("<ul>")
                in_ul = True
            out.append(f"<li>{render_inline_md(m_ul.group(1))}</li>")
        elif m_ol:
            flush_para()
            if in_ul:
                out.append("</ul>")
                in_ul = False
            if not in_ol:
                out.append("<ol>")
                in_ol = True
            out.append(f"<li>{render_inline_md(m_ol.group(1))}</li>")
        else:
            close_lists()
            para_buf.append(line)

    flush_para()
    close_lists()
    return "\n".join(out)


def parse_markdown(md: str) -> dict:
    # 1. 置顶快捷卡片 A / B
    quick_cards = []
    for m in re.finditer(r"### 快捷卡片 ([A-Z])：([^\n]+)\n+```text\n(.*?)\n```", md, re.S):
        code, title, body = m.group(1), m.group(2).strip(), m.group(3).strip()
        quick_cards.append({
            "id": f"card-{code.lower()}",
            "code": f"/{'须知' if code == 'A' else '结单'}",
            "badge": "成交前留痕" if code == "A" else "发货后必发",
            "title": title,
            "copyText": body,
            "html": render_block_md(body),
        })

    # 2. 切分二级标题（一～九）
    sec_pattern = re.compile(r"^## ([一二三四五六七八九])、([^\n]+)$", re.M)
    sec_matches = list(sec_pattern.finditer(md))

    sections = []
    qa_items = []
    matrix_rows = []
    redblack_rows = []
    shortcut_items = []

    color_map = {
        "一": "blue",
        "二": "blue",
        "三": "green",
        "四": "red",
        "五": "yellow",
        "六": "neutral",
        "七": "yellow",
        "八": "red",
    }

    short_names = {
        "一": "售前咨询",
        "二": "发货配合",
        "三": "ChatGPT 专题",
        "四": "Claude 风控",
        "五": "Gemini 专题",
        "六": "Cursor / Grok",
        "七": "网络与合规",
        "八": "售后与纠纷",
    }

    for idx, sm in enumerate(sec_matches):
        cn_num = sm.group(1)
        sec_title = sm.group(2).strip()
        start = sm.end()
        end = sec_matches[idx + 1].start() if idx + 1 < len(sec_matches) else len(md)
        body = md[start:end].strip()

        if cn_num == "九":
            # 解析第九章：一眼定责矩阵、红黑榜、快捷短语
            sub_parts = re.split(r"^### ", body, flags=re.M)
            for sp in sub_parts:
                if sp.startswith("1. 一眼定责矩阵"):
                    for line in sp.splitlines():
                        if line.startswith("|") and not line.startswith("| 客户反馈") and not line.startswith("| :---"):
                            cols = [c.strip() for c in line.strip("|").split("|")]
                            if len(cols) == 4:
                                status_raw = cols[2]
                                if "质保" in status_raw and "不质保" not in status_raw:
                                    status_type = "pass"
                                    status_label = "质保"
                                elif "看资金到账" in status_raw:
                                    status_type = "check"
                                    status_label = "看资金到账"
                                elif "不质保" in status_raw:
                                    status_type = "deny"
                                    status_label = "不质保"
                                elif "核实" in status_raw:
                                    status_type = "check"
                                    status_label = "需核实"
                                else:
                                    status_type = "neutral"
                                    status_label = "非质量问题"
                                matrix_rows.append({
                                    "symptom": render_inline_md(cols[0]),
                                    "cause": render_inline_md(cols[1]),
                                    "statusType": status_type,
                                    "statusLabel": status_label,
                                    "action": render_inline_md(cols[3]),
                                })
                elif sp.startswith("2. 客服沟通红黑榜"):
                    for line in sp.splitlines():
                        if line.startswith("|") and not line.startswith("| ❌") and not line.startswith("| :---"):
                            cols = [c.strip() for c in line.strip("|").split("|")]
                            if len(cols) == 3:
                                redblack_rows.append({
                                    "bad": render_inline_md(cols[0]),
                                    "good": render_inline_md(cols[1]),
                                    "reason": render_inline_md(cols[2]),
                                })
                elif sp.startswith("3. 客服快捷短语"):
                    for line in sp.splitlines():
                        m_sc = re.match(r"^- `(/[^`]+)`\s*->\s*(.+)$", line.strip())
                        if m_sc:
                            cmd = m_sc.group(1)
                            desc = m_sc.group(2).strip()
                            target_q = None
                            mq = re.search(r"Q(\d+)", desc)
                            if mq:
                                target_q = f"Q{mq.group(1)}"
                            elif "卡片 A" in desc:
                                target_q = "card-a"
                            elif "卡片 B" in desc:
                                target_q = "card-b"
                            shortcut_items.append({
                                "cmd": cmd,
                                "desc": re.sub(r"（.*?）", "", desc).replace("快捷卡片 A", "下单前必发须知").replace("快捷卡片 B", "发货完成结单语").strip(),
                                "detail": desc,
                                "target": target_q,
                            })
            continue

        sec_id = f"sec-{idx + 1}"
        # 章节级内部提醒
        sec_tip = ""
        first_q = re.search(r"^### Q\d+：", body, re.M)
        preamble = body[:first_q.start()].strip() if first_q else ""
        if preamble:
            m_pt = re.search(r"技巧\*\*：(.+)", preamble)
            if m_pt:
                sec_tip = render_inline_md(m_pt.group(1).strip())

        sections.append({
            "id": sec_id,
            "num": cn_num,
            "title": sec_title,
            "shortName": short_names.get(cn_num, sec_title),
            "tone": color_map.get(cn_num, "neutral"),
            "tip": sec_tip,
        })

        # 提取每一条 Q
        q_matches = list(re.finditer(r"^### (Q\d+)：([^\n]+)$", body, re.M))
        for q_idx, qm in enumerate(q_matches):
            q_num = qm.group(1)
            q_title = qm.group(2).strip()
            q_start = qm.end()
            q_end = q_matches[q_idx + 1].start() if q_idx + 1 < len(q_matches) else len(body)
            q_body = body[q_start:q_end].strip()
            # 去掉结尾分隔线
            q_body = re.sub(r"\n---\s*$", "", q_body).strip()

            # 提取【直接复制】引用块
            ans_lines = []
            tip_lines = []
            mode = None
            for line in q_body.splitlines():
                if "**【直接复制】**" in line:
                    mode = "ans"
                    continue
                if "💡" in line and "技巧" in line and "：" in line:
                    mode = "tip"
                    after = line.split("：", 1)
                    if len(after) == 2 and after[1].strip():
                        tip_lines.append(after[1].strip())
                    continue
                if mode == "ans":
                    if line.startswith("> "):
                        ans_lines.append(line[2:])
                    elif line.strip() == ">":
                        ans_lines.append("")
                    elif line.strip() == "":
                        if ans_lines and ans_lines[-1] != "":
                            ans_lines.append("")
                elif mode == "tip":
                    if line.strip():
                        tip_lines.append(line.strip())

            ans_md = "\n".join(ans_lines).strip()
            tip_md = "\n".join(tip_lines).strip()
            copy_text = strip_md_for_copy(ans_md)

            qa_items.append({
                "id": q_num,
                "sectionId": sec_id,
                "sectionShort": short_names.get(cn_num, sec_title),
                "tone": color_map.get(cn_num, "neutral"),
                "question": q_title,
                "answerHtml": render_block_md(ans_md),
                "copyText": copy_text,
                "tipHtml": render_block_md(tip_md) if tip_md else "",
                "searchIndex": f"{q_num} {q_title} {copy_text} {tip_md} {sec_title}".lower(),
            })

    return {
        "quickCards": quick_cards,
        "sections": sections,
        "qaItems": qa_items,
        "matrixRows": matrix_rows,
        "redblackRows": redblack_rows,
        "shortcuts": shortcut_items,
    }


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>AI 代充客服一问一答手册 — 全场景话术与实战技巧</title>
  <meta name="description" content="ChatGPT、Claude、Gemini、Cursor、Grok 等海外 AI 会员代充全场景客服问答话术库，支持极速检索与一键复制。" />
  <style>
    :root {
      --bg-canvas: #FBFBFA;
      --bg-surface: #FFFFFF;
      --bg-subtle: #F7F6F3;
      --bg-hover: #F3F2EE;
      --text-primary: #111111;
      --text-body: #2F3437;
      --text-muted: #787774;
      --border: #EAEAEA;
      --border-strong: #D9D8D4;

      /* Muted Pastels */
      --red-bg: #FDEBEC;
      --red-fg: #9F2F2D;
      --blue-bg: #E1F3FE;
      --blue-fg: #1F6C9F;
      --green-bg: #EDF3EC;
      --green-fg: #346538;
      --yellow-bg: #FBF3DB;
      --yellow-fg: #956400;
      --neutral-bg: #F1F0EC;
      --neutral-fg: #52514E;

      --font-sans: "SF Pro Display", "SF Pro Text", -apple-system, BlinkMacSystemFont, "PingFang SC", "Hiragino Sans GB", "Helvetica Neue", "Microsoft YaHei", sans-serif;
      --font-serif: "Newreader", "Georgia", "Songti SC", "Noto Serif SC", serif;
      --font-mono: "SF Mono", "JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;

      --radius-sm: 4px;
      --radius-md: 8px;
      --radius-lg: 10px;
      --topbar-h: 60px;
    }

    * {
      box-sizing: border-box;
    }

    html {
      scroll-behavior: smooth;
      scroll-padding-top: calc(var(--topbar-h) + 20px);
    }

    body {
      margin: 0;
      font-family: var(--font-sans);
      background-color: var(--bg-canvas);
      background-image: radial-gradient(rgba(17, 17, 17, 0.045) 1px, transparent 1px);
      background-size: 24px 24px;
      color: var(--text-body);
      line-height: 1.65;
      -webkit-font-smoothing: antialiased;
      text-rendering: optimizeLegibility;
    }

    /* Top sticky bar */
    .topbar {
      position: sticky;
      top: 0;
      z-index: 40;
      height: var(--topbar-h);
      background: rgba(251, 251, 250, 0.88);
      backdrop-filter: blur(10px);
      -webkit-backdrop-filter: blur(10px);
      border-bottom: 1px solid var(--border);
    }

    .topbar-inner {
      max-width: 1280px;
      margin: 0 auto;
      height: 100%;
      padding: 0 24px;
      display: flex;
      align-items: center;
      gap: 16px;
    }

    .brand {
      display: flex;
      align-items: center;
      gap: 10px;
      text-decoration: none;
      color: var(--text-primary);
      flex-shrink: 0;
    }

    .brand-mark {
      width: 26px;
      height: 26px;
      border: 1px solid var(--text-primary);
      border-radius: 6px;
      display: grid;
      place-items: center;
      font-family: var(--font-mono);
      font-size: 12px;
      font-weight: 600;
      background: var(--text-primary);
      color: #FFFFFF;
    }

    .brand-title {
      font-size: 14px;
      font-weight: 600;
      letter-spacing: -0.01em;
    }

    .search-wrap {
      position: relative;
      flex: 1;
      max-width: 480px;
    }

    .search-icon {
      position: absolute;
      left: 12px;
      top: 50%;
      transform: translateY(-50%);
      color: var(--text-muted);
      pointer-events: none;
      display: flex;
    }

    .search-input {
      width: 100%;
      height: 36px;
      padding: 0 72px 0 36px;
      border: 1px solid var(--border);
      border-radius: 6px;
      background: var(--bg-surface);
      font-family: var(--font-sans);
      font-size: 13.5px;
      color: var(--text-primary);
      outline: none;
      transition: border-color 150ms ease, background-color 150ms ease;
    }

    .search-input::placeholder {
      color: var(--text-muted);
    }

    .search-input:focus {
      border-color: var(--text-primary);
    }

    .search-right {
      position: absolute;
      right: 8px;
      top: 50%;
      transform: translateY(-50%);
      display: flex;
      align-items: center;
      gap: 4px;
    }

    .clear-btn {
      display: none;
      border: none;
      background: transparent;
      color: var(--text-muted);
      cursor: pointer;
      padding: 2px 6px;
      font-size: 12px;
      border-radius: 4px;
    }

    .clear-btn:hover {
      background: var(--bg-subtle);
      color: var(--text-primary);
    }

    .clear-btn.visible {
      display: inline-flex;
      align-items: center;
    }

    kbd {
      font-family: var(--font-mono);
      font-size: 11px;
      color: var(--text-muted);
      background: var(--bg-subtle);
      border: 1px solid var(--border);
      border-radius: 4px;
      padding: 1px 5px;
      line-height: 1.4;
    }

    .topbar-actions {
      display: flex;
      align-items: center;
      gap: 8px;
      margin-left: auto;
      flex-shrink: 0;
    }

    .btn-ghost {
      height: 32px;
      padding: 0 11px;
      border: 1px solid var(--border);
      border-radius: 5px;
      background: var(--bg-surface);
      color: var(--text-body);
      font-family: var(--font-sans);
      font-size: 12.5px;
      font-weight: 500;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 6px;
      transition: background-color 140ms ease, border-color 140ms ease, transform 120ms ease;
      white-space: nowrap;
    }

    .btn-ghost:hover {
      background: var(--bg-subtle);
      border-color: var(--border-strong);
    }

    .btn-ghost:active {
      transform: scale(0.98);
    }

    .btn-ghost.active {
      background: var(--text-primary);
      border-color: var(--text-primary);
      color: #FFFFFF;
    }

    .btn-primary {
      height: 32px;
      padding: 0 12px;
      border: 1px solid var(--text-primary);
      border-radius: 5px;
      background: var(--text-primary);
      color: #FFFFFF;
      font-family: var(--font-sans);
      font-size: 12.5px;
      font-weight: 500;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 6px;
      transition: background-color 140ms ease, transform 120ms ease;
      white-space: nowrap;
    }

    .btn-primary:hover {
      background: #2C2C2C;
    }

    .btn-primary:active {
      transform: scale(0.98);
    }

    .btn-primary.copied,
    .btn-copy.copied {
      background: var(--green-bg);
      border-color: #C7DEC4;
      color: var(--green-fg);
    }

    /* Main Shell */
    .shell {
      max-width: 1280px;
      margin: 0 auto;
      padding: 36px 24px 96px;
      display: grid;
      grid-template-columns: 236px minmax(0, 1fr);
      gap: 44px;
      align-items: start;
    }

    /* Sidebar */
    .sidebar {
      position: sticky;
      top: calc(var(--topbar-h) + 24px);
      max-height: calc(100vh - var(--topbar-h) - 48px);
      overflow-y: auto;
      padding-right: 4px;
    }

    .sidebar-label {
      font-family: var(--font-mono);
      font-size: 11px;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: var(--text-muted);
      margin: 0 0 10px 10px;
    }

    .nav-list {
      list-style: none;
      margin: 0 0 24px;
      padding: 0;
      display: flex;
      flex-direction: column;
      gap: 2px;
    }

    .nav-btn {
      width: 100%;
      border: none;
      background: transparent;
      text-align: left;
      padding: 7px 10px;
      border-radius: 6px;
      font-family: var(--font-sans);
      font-size: 13px;
      color: var(--text-body);
      cursor: pointer;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      transition: background-color 120ms ease, color 120ms ease;
    }

    .nav-btn:hover {
      background: var(--bg-hover);
      color: var(--text-primary);
    }

    .nav-btn.active {
      background: var(--bg-surface);
      color: var(--text-primary);
      font-weight: 600;
      box-shadow: inset 0 0 0 1px var(--border);
    }

    .nav-btn.muted {
      opacity: 0.42;
    }

    .nav-count {
      font-family: var(--font-mono);
      font-size: 11px;
      color: var(--text-muted);
      background: var(--bg-subtle);
      padding: 1px 6px;
      border-radius: 9999px;
      flex-shrink: 0;
    }

    .nav-btn.active .nav-count {
      background: var(--neutral-bg);
      color: var(--text-primary);
    }

    .sidebar-divider {
      height: 1px;
      background: var(--border);
      margin: 16px 10px;
    }

    /* Mobile category rail */
    .mobile-rail {
      display: none;
      overflow-x: auto;
      gap: 6px;
      padding: 10px 16px;
      background: var(--bg-surface);
      border-bottom: 1px solid var(--border);
      -webkit-overflow-scrolling: touch;
    }

    .mobile-rail::-webkit-scrollbar {
      display: none;
    }

    .rail-chip {
      flex-shrink: 0;
      border: 1px solid var(--border);
      background: var(--bg-canvas);
      color: var(--text-body);
      font-size: 12.5px;
      padding: 5px 11px;
      border-radius: 5px;
      cursor: pointer;
      font-family: var(--font-sans);
    }

    .rail-chip.active {
      background: var(--text-primary);
      border-color: var(--text-primary);
      color: #FFFFFF;
    }

    /* Content column */
    .content {
      min-width: 0;
      max-width: 920px;
    }

    /* Editorial Hero */
    .hero {
      padding-bottom: 28px;
      border-bottom: 1px solid var(--border);
      margin-bottom: 28px;
    }

    .hero-meta {
      display: flex;
      align-items: center;
      gap: 10px;
      flex-wrap: wrap;
      margin-bottom: 14px;
    }

    .pill {
      display: inline-flex;
      align-items: center;
      border-radius: 9999px;
      font-size: 11px;
      font-weight: 600;
      letter-spacing: 0.04em;
      padding: 3px 9px;
      line-height: 1.3;
      white-space: nowrap;
    }

    .pill-blue { background: var(--blue-bg); color: var(--blue-fg); }
    .pill-red { background: var(--red-bg); color: var(--red-fg); }
    .pill-green { background: var(--green-bg); color: var(--green-fg); }
    .pill-yellow { background: var(--yellow-bg); color: var(--yellow-fg); }
    .pill-neutral { background: var(--neutral-bg); color: var(--neutral-fg); }

    .hero h1 {
      margin: 0 0 10px;
      font-family: var(--font-serif);
      font-size: clamp(26px, 3.4vw, 36px);
      font-weight: 600;
      line-height: 1.18;
      letter-spacing: -0.025em;
      color: var(--text-primary);
    }

    .hero-desc {
      margin: 0;
      font-size: 14.5px;
      color: var(--text-muted);
      max-width: 680px;
    }

    /* Quick Shortcut Bar */
    .shortcut-bar {
      margin-bottom: 28px;
      padding: 16px 18px;
      background: var(--bg-surface);
      border: 1px solid var(--border);
      border-radius: var(--radius-md);
    }

    .shortcut-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      margin-bottom: 12px;
    }

    .shortcut-title {
      font-size: 12.5px;
      font-weight: 600;
      color: var(--text-primary);
      display: flex;
      align-items: center;
      gap: 8px;
    }

    .shortcut-hint {
      font-size: 12px;
      color: var(--text-muted);
    }

    .shortcut-grid {
      display: flex;
      flex-wrap: wrap;
      gap: 7px;
    }

    .shortcut-btn {
      border: 1px solid var(--border);
      background: var(--bg-canvas);
      border-radius: 5px;
      padding: 5px 9px;
      font-family: var(--font-sans);
      font-size: 12px;
      color: var(--text-body);
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 6px;
      transition: border-color 140ms ease, background-color 140ms ease, transform 120ms ease;
    }

    .shortcut-btn:hover {
      border-color: var(--text-primary);
      background: var(--bg-surface);
      color: var(--text-primary);
    }

    .shortcut-btn:active {
      transform: scale(0.98);
    }

    .shortcut-cmd {
      font-family: var(--font-mono);
      font-size: 11.5px;
      font-weight: 600;
      color: var(--text-primary);
    }

    .shortcut-btn.copied {
      background: var(--green-bg);
      border-color: #C7DEC4;
      color: var(--green-fg);
    }

    .shortcut-btn.copied .shortcut-cmd {
      color: var(--green-fg);
    }

    /* Bento Quick Cards */
    .bento-cards {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 16px;
      margin-bottom: 40px;
    }

    .quick-card {
      background: var(--bg-surface);
      border: 1px solid var(--border);
      border-radius: var(--radius-md);
      padding: 20px 22px;
      display: flex;
      flex-direction: column;
      transition: box-shadow 200ms ease, border-color 200ms ease;
    }

    .quick-card:hover {
      box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
      border-color: var(--border-strong);
    }

    .quick-card-head {
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: 10px;
      margin-bottom: 14px;
    }

    .quick-card-title {
      margin: 6px 0 0;
      font-size: 15px;
      font-weight: 600;
      color: var(--text-primary);
      line-height: 1.35;
    }

    .quick-card-body {
      flex: 1;
      font-size: 13.5px;
      color: var(--text-body);
      background: var(--bg-subtle);
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 13px 15px;
      margin-bottom: 14px;
    }

    .quick-card-body p {
      margin: 0 0 8px;
    }

    .quick-card-body p:last-child,
    .quick-card-body ol:last-child,
    .quick-card-body ul:last-child {
      margin-bottom: 0;
    }

    .quick-card-body ol,
    .quick-card-body ul {
      margin: 4px 0 8px;
      padding-left: 18px;
    }

    .quick-card-body li {
      margin-bottom: 4px;
    }

    .quick-card-foot {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
    }

    /* Filter Status Banner */
    .filter-status {
      display: none;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      padding: 10px 14px;
      margin-bottom: 24px;
      background: var(--bg-surface);
      border: 1px solid var(--border);
      border-radius: 6px;
      font-size: 13px;
      color: var(--text-body);
    }

    .filter-status.visible {
      display: flex;
    }

    .filter-status strong {
      color: var(--text-primary);
    }

    /* Section Block */
    .qa-section {
      margin-bottom: 48px;
    }

    .section-header {
      display: flex;
      align-items: baseline;
      justify-content: space-between;
      gap: 12px;
      padding-bottom: 12px;
      border-bottom: 1px solid var(--border);
      margin-bottom: 6px;
    }

    .section-title-group {
      display: flex;
      align-items: center;
      gap: 10px;
      flex-wrap: wrap;
    }

    .section-num {
      font-family: var(--font-mono);
      font-size: 12px;
      color: var(--text-muted);
    }

    .section-header h2 {
      margin: 0;
      font-size: 19px;
      font-weight: 600;
      letter-spacing: -0.02em;
      color: var(--text-primary);
    }

    .section-count {
      font-family: var(--font-mono);
      font-size: 12px;
      color: var(--text-muted);
      flex-shrink: 0;
    }

    .section-tip {
      margin: 14px 0 6px;
      padding: 11px 14px;
      border: 1px solid #EFE2BA;
      background: var(--yellow-bg);
      color: var(--yellow-fg);
      border-radius: 6px;
      font-size: 13px;
      line-height: 1.55;
    }

    /* Editorial Accordion QA Items */
    .qa-item {
      border-bottom: 1px solid var(--border);
      padding: 18px 0;
      transition: background-color 140ms ease;
    }

    .qa-item.hidden {
      display: none;
    }

    .qa-trigger {
      width: 100%;
      border: none;
      background: transparent;
      padding: 0;
      text-align: left;
      cursor: pointer;
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: 16px;
      font-family: var(--font-sans);
    }

    .qa-q-left {
      display: flex;
      align-items: baseline;
      gap: 12px;
      min-width: 0;
    }

    .qa-id {
      font-family: var(--font-mono);
      font-size: 12px;
      font-weight: 600;
      color: var(--text-muted);
      flex-shrink: 0;
      min-width: 32px;
    }

    .qa-question {
      font-size: 15.5px;
      font-weight: 600;
      color: var(--text-primary);
      line-height: 1.45;
      letter-spacing: -0.01em;
    }

    .qa-toggle-icon {
      flex-shrink: 0;
      width: 22px;
      height: 22px;
      display: grid;
      place-items: center;
      color: var(--text-muted);
      font-family: var(--font-mono);
      font-size: 16px;
      line-height: 1;
      margin-top: 1px;
    }

    .qa-body {
      margin-top: 14px;
      padding-left: 44px;
    }

    .qa-item.collapsed .qa-body {
      display: none;
    }

    .answer-box {
      position: relative;
      background: var(--bg-surface);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 16px 18px;
      transition: border-color 160ms ease, box-shadow 160ms ease;
    }

    .answer-box:hover {
      border-color: var(--border-strong);
      box-shadow: 0 2px 8px rgba(0, 0, 0, 0.035);
    }

    .answer-bar {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      margin-bottom: 10px;
      padding-bottom: 9px;
      border-bottom: 1px solid var(--border);
    }

    .answer-label {
      font-family: var(--font-mono);
      font-size: 11px;
      color: var(--text-muted);
      letter-spacing: 0.03em;
    }

    .btn-copy {
      height: 27px;
      padding: 0 10px;
      border: 1px solid var(--text-primary);
      border-radius: 4px;
      background: var(--text-primary);
      color: #FFFFFF;
      font-family: var(--font-sans);
      font-size: 12px;
      font-weight: 500;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 5px;
      transition: background-color 130ms ease, transform 120ms ease;
    }

    .btn-copy:hover {
      background: #333333;
    }

    .btn-copy:active {
      transform: scale(0.98);
    }

    .answer-content {
      font-size: 14.5px;
      color: var(--text-body);
      line-height: 1.72;
    }

    .answer-content p {
      margin: 0 0 10px;
    }

    .answer-content p:last-child,
    .answer-content ul:last-child,
    .answer-content ol:last-child {
      margin-bottom: 0;
    }

    .answer-content ul,
    .answer-content ol {
      margin: 6px 0 10px;
      padding-left: 20px;
    }

    .answer-content li {
      margin-bottom: 5px;
    }

    .answer-content strong {
      color: var(--text-primary);
      font-weight: 600;
    }

    .answer-content code {
      font-family: var(--font-mono);
      font-size: 12.5px;
      background: var(--bg-subtle);
      border: 1px solid var(--border);
      padding: 1px 5px;
      border-radius: 4px;
      color: var(--text-primary);
      word-break: break-word;
    }

    .tip-box {
      margin-top: 10px;
      padding: 10px 14px;
      background: var(--bg-subtle);
      border: 1px solid var(--border);
      border-left: 3px solid #C8B478;
      border-radius: 6px;
      font-size: 13px;
      color: #5C5544;
      line-height: 1.6;
    }

    .tip-tag {
      font-family: var(--font-mono);
      font-size: 11px;
      font-weight: 600;
      color: var(--yellow-fg);
      background: var(--yellow-bg);
      padding: 1px 6px;
      border-radius: 4px;
      margin-right: 6px;
      display: inline-block;
      vertical-align: 1px;
    }

    .tip-box p {
      margin: 0 0 6px;
      display: inline;
    }

    .tip-box ol,
    .tip-box ul {
      margin: 6px 0 0;
      padding-left: 18px;
    }

    /* Hide internal guidance when client-safe mode is active */
    body.hide-internal .internal-only {
      display: none !important;
    }

    /* Tables (Section 9) */
    .handbook-block {
      margin-bottom: 36px;
    }

    .handbook-sub {
      font-size: 15px;
      font-weight: 600;
      color: var(--text-primary);
      margin: 22px 0 12px;
    }

    .table-wrap {
      width: 100%;
      overflow-x: auto;
      background: var(--bg-surface);
      border: 1px solid var(--border);
      border-radius: 8px;
    }

    table {
      width: 100%;
      border-collapse: collapse;
      font-size: 13.5px;
      text-align: left;
    }

    thead th {
      background: var(--bg-subtle);
      color: var(--text-muted);
      font-size: 12px;
      font-weight: 600;
      padding: 11px 14px;
      border-bottom: 1px solid var(--border);
      white-space: nowrap;
    }

    tbody td {
      padding: 12px 14px;
      border-bottom: 1px solid var(--border);
      vertical-align: top;
      line-height: 1.55;
    }

    tbody tr:last-child td {
      border-bottom: none;
    }

    tbody td code {
      font-family: var(--font-mono);
      font-size: 12px;
      background: var(--bg-subtle);
      padding: 1px 4px;
      border-radius: 3px;
    }

    .bad-cell {
      color: var(--red-fg);
      background: #FFF9F9;
    }

    .good-cell {
      color: var(--green-fg);
      background: #F9FCF9;
    }

    /* Search highlight */
    mark.hl {
      background: var(--yellow-bg);
      color: var(--text-primary);
      padding: 0 2px;
      border-radius: 2px;
    }

    /* Empty state */
    .empty-state {
      display: none;
      text-align: center;
      padding: 56px 24px;
      background: var(--bg-surface);
      border: 1px solid var(--border);
      border-radius: 8px;
      color: var(--text-muted);
    }

    .empty-state.visible {
      display: block;
    }

    .empty-state h3 {
      margin: 0 0 8px;
      font-size: 16px;
      color: var(--text-primary);
    }

    /* Footer */
    .footer {
      margin-top: 64px;
      padding-top: 20px;
      border-top: 1px solid var(--border);
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 12px;
      font-size: 12.5px;
      color: var(--text-muted);
    }

    /* Toast */
    .toast {
      position: fixed;
      bottom: 24px;
      left: 50%;
      transform: translateX(-50%) translateY(16px);
      background: var(--text-primary);
      color: #FFFFFF;
      font-size: 13px;
      padding: 9px 16px;
      border-radius: 6px;
      opacity: 0;
      pointer-events: none;
      transition: opacity 180ms ease, transform 180ms ease;
      z-index: 100;
      display: flex;
      align-items: center;
      gap: 8px;
    }

    .toast.show {
      opacity: 1;
      transform: translateX(-50%) translateY(0);
    }

    /* Back to top */
    .back-top {
      position: fixed;
      right: 22px;
      bottom: 22px;
      width: 36px;
      height: 36px;
      border-radius: 6px;
      border: 1px solid var(--border);
      background: var(--bg-surface);
      color: var(--text-primary);
      cursor: pointer;
      display: grid;
      place-items: center;
      opacity: 0;
      pointer-events: none;
      transition: opacity 180ms ease, transform 180ms ease;
      z-index: 30;
    }

    .back-top.visible {
      opacity: 1;
      pointer-events: auto;
    }

    .back-top:hover {
      background: var(--bg-subtle);
      border-color: var(--text-primary);
    }

    /* Responsive */
    @media (max-width: 960px) {
      .shell {
        grid-template-columns: 1fr;
        gap: 0;
        padding: 24px 16px 80px;
      }
      .sidebar {
        display: none;
      }
      .mobile-rail {
        display: flex;
      }
      .bento-cards {
        grid-template-columns: 1fr;
      }
      .qa-body {
        padding-left: 0;
      }
      .topbar-inner {
        padding: 0 14px;
        gap: 10px;
      }
      .brand-title {
        display: none;
      }
      .search-wrap {
        max-width: none;
      }
      .kbd-hint {
        display: none;
      }
    }

    @media (max-width: 560px) {
      .btn-ghost span.btn-label {
        display: none;
      }
      .hero h1 {
        font-size: 24px;
      }
    }
  </style>
</head>
<body>
  <header class="topbar">
    <div class="topbar-inner">
      <a class="brand" href="#top">
        <span class="brand-mark">QA</span>
        <span class="brand-title">AI 代充客服手册</span>
      </a>

      <div class="search-wrap">
        <span class="search-icon" aria-hidden="true">
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>
        </span>
        <input
          id="searchInput"
          class="search-input"
          type="search"
          placeholder="搜索问题、报错词、场景（如：降智、401、Claude、锁区、开票、Q20）"
          autocomplete="off"
        />
        <div class="search-right">
          <button id="clearSearch" class="clear-btn" type="button" title="清空搜索">清空</button>
          <kbd class="kbd-hint">/</kbd>
        </div>
      </div>

      <div class="topbar-actions">
        <button id="toggleCollapse" class="btn-ghost" type="button" title="展开或折叠全部问答">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m7 15 5 5 5-5"/><path d="m7 9 5-5 5 5"/></svg>
          <span class="btn-label" id="collapseLabel">收起答案</span>
        </button>
        <button id="toggleInternal" class="btn-ghost active" type="button" title="切换是否显示内部客服技巧、定责表与红黑榜">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z"/><circle cx="12" cy="12" r="3"/></svg>
          <span class="btn-label" id="internalLabel">内部技巧：开</span>
        </button>
      </div>
    </div>
  </header>

  <nav id="mobileRail" class="mobile-rail" aria-label="场景分类"></nav>

  <div id="top" class="shell">
    <aside class="sidebar" aria-label="手册目录">
      <p class="sidebar-label">场景筛选</p>
      <ul id="sidebarNav" class="nav-list"></ul>
      <div class="sidebar-divider internal-only"></div>
      <p class="sidebar-label internal-only">内部参考</p>
      <ul class="nav-list internal-only">
        <li>
          <button class="nav-btn" type="button" data-jump="#sec-matrix">
            <span>一眼定责矩阵</span>
          </button>
        </li>
        <li>
          <button class="nav-btn" type="button" data-jump="#sec-redblack">
            <span>沟通红黑榜</span>
          </button>
        </li>
      </ul>
    </aside>

    <main class="content">
      <section class="hero">
        <div class="hero-meta">
          <span class="pill pill-green">正价充值口径</span>
          <span class="pill pill-blue" id="totalBadge">63 组高频问答</span>
          <span class="pill pill-neutral">支持一键复制纯文本</span>
        </div>
        <h1>AI 会员代充客服一问一答手册</h1>
        <p class="hero-desc">
          覆盖 ChatGPT（Plus / Pro / Codex）、Claude（Pro / Max / Claude Code）、Gemini（AI Pro / Ultra）、Cursor、Grok 全生命周期售前、发货、报错排查与售后纠纷处理。点击任意话术按钮即可复制为无 Markdown 标记的干净微信文本。
        </p>
      </section>

      <section class="shortcut-bar" aria-label="高频快捷短语">
        <div class="shortcut-head">
          <div class="shortcut-title">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>
            高频快捷指令（单击直接复制话术）
          </div>
          <span class="shortcut-hint">按 <kbd>/</kbd> 快速搜词</span>
        </div>
        <div id="shortcutGrid" class="shortcut-grid"></div>
      </section>

      <section id="quickCardsSection" class="bento-cards" aria-label="置顶必发卡片"></section>

      <div id="filterStatus" class="filter-status">
        <span id="filterSummary"></span>
        <button id="resetFilter" class="btn-ghost" type="button">重置筛选</button>
      </div>

      <div id="qaContainer"></div>

      <div id="emptyState" class="empty-state">
        <h3>没有找到匹配的话术</h3>
        <p>试试更短的关键词，例如：负载、降智、401、Claude、锁区、开票、退款、2FA。</p>
        <button id="emptyReset" class="btn-primary" type="button">查看全部话术</button>
      </div>

      <section id="internalHandbook" class="qa-section internal-only">
        <div class="section-header">
          <div class="section-title-group">
            <span class="section-num">09</span>
            <h2>客服实战心法与避坑技巧</h2>
            <span class="pill pill-yellow">仅内部培训参考</span>
          </div>
        </div>

        <div id="sec-matrix" class="handbook-block">
          <h3 class="handbook-sub">1. 一眼定责矩阵（遇到售后先判类别，不乱背锅也不错拒）</h3>
          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>客户反馈现象</th>
                  <th>常见真实原因</th>
                  <th>质保界定</th>
                  <th>标准处理动作</th>
                </tr>
              </thead>
              <tbody id="matrixBody"></tbody>
            </table>
          </div>
        </div>

        <div id="sec-redblack" class="handbook-block">
          <h3 class="handbook-sub">2. 客服沟通红黑榜（千万别踩的坑）</h3>
          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>绝对不要说</th>
                  <th>推荐改成这样说</th>
                  <th>原因说明</th>
                </tr>
              </thead>
              <tbody id="redblackBody"></tbody>
            </table>
          </div>
        </div>
      </section>

      <footer class="footer">
        <span>AI 代充客服实战答题手册 · 本地零依赖单页版</span>
        <span>右上角可一键关闭「内部技巧」，方便直接向客户展示屏幕</span>
      </footer>
    </main>
  </div>

  <button id="backTop" class="back-top" type="button" aria-label="回到顶部" title="回到顶部">
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="m18 15-6-6-6 6"/></svg>
  </button>

  <div id="toast" class="toast" role="status" aria-live="polite"></div>

  <script>
    const MANUAL_DATA = __MANUAL_DATA_JSON__;

    const state = {
      activeSection: "all",
      query: "",
      allCollapsed: false,
      showInternal: true
    };

    const copyMap = new Map();
    MANUAL_DATA.quickCards.forEach(c => copyMap.set(c.id, { text: c.copyText, label: c.title }));
    MANUAL_DATA.qaItems.forEach(q => copyMap.set(q.id, { text: q.copyText, label: q.id + " " + q.question }));

    let toastTimer = null;
    function showToast(msg) {
      const el = document.getElementById("toast");
      el.textContent = msg;
      el.classList.add("show");
      clearTimeout(toastTimer);
      toastTimer = setTimeout(() => el.classList.remove("show"), 1800);
    }

    async function copyToClipboard(text, btnEl, toastLabel) {
      try {
        if (navigator.clipboard && window.isSecureContext) {
          await navigator.clipboard.writeText(text);
        } else {
          const ta = document.createElement("textarea");
          ta.value = text;
          ta.style.position = "fixed";
          ta.style.left = "-9999px";
          document.body.appendChild(ta);
          ta.select();
          document.execCommand("copy");
          document.body.removeChild(ta);
        }
        if (btnEl) {
          const origHtml = btnEl.dataset.origHtml || btnEl.innerHTML;
          btnEl.dataset.origHtml = origHtml;
          btnEl.classList.add("copied");
          if (btnEl.classList.contains("shortcut-btn")) {
            // keep command visible
          } else {
            btnEl.innerHTML = '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg><span>已复制</span>';
          }
          clearTimeout(btnEl._copyTimer);
          btnEl._copyTimer = setTimeout(() => {
            btnEl.classList.remove("copied");
            if (!btnEl.classList.contains("shortcut-btn")) {
              btnEl.innerHTML = origHtml;
            }
          }, 1400);
        }
        showToast("已复制话术：" + toastLabel);
      } catch (err) {
        showToast("复制失败，请手动选中文本复制");
      }
    }

    function escapeRegex(s) {
      return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    }

    function highlightText(htmlStr, query) {
      if (!query) return htmlStr;
      const tokens = query.trim().split(/\s+/).filter(Boolean);
      if (!tokens.length) return htmlStr;
      const pattern = new RegExp("(" + tokens.map(escapeRegex).join("|") + ")", "gi");
      // 仅替换 HTML 标签之外的纯文本
      return htmlStr.replace(/(<[^>]+>)|([^<]+)/g, (match, tag, text) => {
        if (tag) return tag;
        return text.replace(pattern, '<mark class="hl">$1</mark>');
      });
    }

    function renderShortcuts() {
      const grid = document.getElementById("shortcutGrid");
      grid.innerHTML = MANUAL_DATA.shortcuts.map(sc => `
        <button class="shortcut-btn" type="button" data-shortcut="${sc.target || ""}" title="点击直接复制：${sc.detail.replace(/"/g, "&quot;")}">
          <span class="shortcut-cmd">${sc.cmd}</span>
          <span>${sc.desc}</span>
        </button>
      `).join("");

      grid.querySelectorAll(".shortcut-btn").forEach(btn => {
        btn.addEventListener("click", () => {
          const target = btn.dataset.shortcut;
          const entry = copyMap.get(target);
          if (entry) {
            copyToClipboard(entry.text, btn, btn.querySelector(".shortcut-cmd").textContent);
          }
        });
      });
    }

    function renderQuickCards() {
      const wrap = document.getElementById("quickCardsSection");
      wrap.innerHTML = MANUAL_DATA.quickCards.map(c => `
        <article class="quick-card" id="${c.id}">
          <div class="quick-card-head">
            <div>
              <span class="pill ${c.id === 'card-a' ? 'pill-red' : 'pill-green'}">${c.badge}</span>
              <h2 class="quick-card-title">${c.title}</h2>
            </div>
            <kbd>${c.code}</kbd>
          </div>
          <div class="quick-card-body">${c.html}</div>
          <div class="quick-card-foot">
            <span style="font-size:12px;color:var(--text-muted)">建议直接存为客服快捷回复</span>
            <button class="btn-primary" type="button" data-copy-id="${c.id}">
              <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><rect width="14" height="14" x="8" y="8" rx="2" ry="2"/><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/></svg>
              <span>一键复制</span>
            </button>
          </div>
        </article>
      `).join("");

      wrap.querySelectorAll("[data-copy-id]").forEach(btn => {
        btn.addEventListener("click", () => {
          const entry = copyMap.get(btn.dataset.copyId);
          if (entry) copyToClipboard(entry.text, btn, entry.label);
        });
      });
    }

    function renderHandbookTables() {
      const badgeClass = {
        pass: "pill-green",
        deny: "pill-red",
        check: "pill-yellow",
        neutral: "pill-neutral"
      };
      document.getElementById("matrixBody").innerHTML = MANUAL_DATA.matrixRows.map(r => `
        <tr>
          <td><strong>${r.symptom}</strong></td>
          <td>${r.cause}</td>
          <td><span class="pill ${badgeClass[r.statusType] || 'pill-neutral'}">${r.statusLabel}</span></td>
          <td>${r.action}</td>
        </tr>
      `).join("");

      document.getElementById("redblackBody").innerHTML = MANUAL_DATA.redblackRows.map(r => `
        <tr>
          <td class="bad-cell">${r.bad}</td>
          <td class="good-cell">${r.good}</td>
          <td>${r.reason}</td>
        </tr>
      `).join("");
    }

    function matchesQuery(item, query) {
      if (!query) return true;
      const tokens = query.trim().toLowerCase().split(/\s+/).filter(Boolean);
      return tokens.every(tok => item.searchIndex.includes(tok));
    }

    function renderNav(sectionCounts, totalMatches) {
      const sidebar = document.getElementById("sidebarNav");
      const mobile = document.getElementById("mobileRail");

      const allItems = [
        { id: "all", label: "全部场景", count: totalMatches },
        ...MANUAL_DATA.sections.map((s, i) => ({
          id: s.id,
          label: `${String(i + 1).padStart(2, "0")} ${s.shortName}`,
          count: sectionCounts[s.id] || 0
        }))
      ];

      sidebar.innerHTML = allItems.map(item => `
        <li>
          <button
            class="nav-btn ${state.activeSection === item.id ? "active" : ""} ${item.count === 0 && item.id !== "all" ? "muted" : ""}"
            type="button"
            data-section="${item.id}"
          >
            <span>${item.label}</span>
            <span class="nav-count">${item.count}</span>
          </button>
        </li>
      `).join("");

      mobile.innerHTML = allItems.map(item => `
        <button
          class="rail-chip ${state.activeSection === item.id ? "active" : ""}"
          type="button"
          data-section="${item.id}"
        >${item.label} (${item.count})</button>
      `).join("");

      document.querySelectorAll("[data-section]").forEach(btn => {
        btn.addEventListener("click", () => {
          state.activeSection = btn.dataset.section;
          render();
          if (state.activeSection !== "all") {
            const target = document.getElementById(state.activeSection);
            if (target) target.scrollIntoView({ behavior: "smooth", block: "start" });
          } else {
            window.scrollTo({ top: 0, behavior: "smooth" });
          }
        });
      });
    }

    function render() {
      const query = state.query.trim();
      const matchedItems = MANUAL_DATA.qaItems.filter(item => matchesQuery(item, query));

      const sectionCounts = {};
      MANUAL_DATA.sections.forEach(s => { sectionCounts[s.id] = 0; });
      matchedItems.forEach(item => { sectionCounts[item.sectionId]++; });

      renderNav(sectionCounts, matchedItems.length);

      // Show/hide quick cards when searching
      const quickSec = document.getElementById("quickCardsSection");
      quickSec.style.display = (query || state.activeSection !== "all") ? "none" : "grid";

      const visibleSections = MANUAL_DATA.sections.filter(s => {
        if (state.activeSection !== "all" && s.id !== state.activeSection) return false;
        return (sectionCounts[s.id] || 0) > 0;
      });

      const container = document.getElementById("qaContainer");
      const empty = document.getElementById("emptyState");
      const filterStatus = document.getElementById("filterStatus");
      const filterSummary = document.getElementById("filterSummary");

      const visibleCount = visibleSections.reduce((acc, s) => acc + sectionCounts[s.id], 0);

      if (query || state.activeSection !== "all") {
        filterStatus.classList.add("visible");
        const secObj = MANUAL_DATA.sections.find(s => s.id === state.activeSection);
        const parts = [];
        if (secObj) parts.push(`分类「${secObj.shortName}」`);
        if (query) parts.push(`关键词「${query}」`);
        filterSummary.innerHTML = `当前筛选：<strong>${parts.join(" + ")}</strong>，共找到 <strong>${visibleCount}</strong> 条问答`;
      } else {
        filterStatus.classList.remove("visible");
      }

      if (visibleSections.length === 0) {
        container.innerHTML = "";
        empty.classList.add("visible");
        return;
      }

      empty.classList.remove("visible");

      container.innerHTML = visibleSections.map((sec, idx) => {
        const secNumIndex = MANUAL_DATA.sections.findIndex(s => s.id === sec.id) + 1;
        const items = matchedItems.filter(it => it.sectionId === sec.id);
        return `
          <section class="qa-section" id="${sec.id}">
            <div class="section-header">
              <div class="section-title-group">
                <span class="section-num">${String(secNumIndex).padStart(2, "0")}</span>
                <h2>${sec.title}</h2>
                <span class="pill pill-${sec.tone}">${sec.shortName}</span>
              </div>
              <span class="section-count">${items.length} 条</span>
            </div>
            ${sec.tip ? `<div class="section-tip internal-only"><strong>内部提示：</strong>${sec.tip}</div>` : ""}
            <div class="qa-list">
              ${items.map(it => `
                <article class="qa-item ${state.allCollapsed && !query ? "collapsed" : ""}" id="${it.id}">
                  <button class="qa-trigger" type="button" aria-expanded="${!(state.allCollapsed && !query)}">
                    <span class="qa-q-left">
                      <span class="qa-id">${it.id}</span>
                      <span class="qa-question">${highlightText(it.question, query)}</span>
                    </span>
                    <span class="qa-toggle-icon" aria-hidden="true">${state.allCollapsed && !query ? "+" : "−"}</span>
                  </button>
                  <div class="qa-body">
                    <div class="answer-box">
                      <div class="answer-bar">
                        <span class="answer-label">可直接发送给客户</span>
                        <button class="btn-copy" type="button" data-copy-id="${it.id}">
                          <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><rect width="14" height="14" x="8" y="8" rx="2" ry="2"/><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/></svg>
                          <span>复制话术</span>
                        </button>
                      </div>
                      <div class="answer-content">${highlightText(it.answerHtml, query)}</div>
                    </div>
                    ${it.tipHtml ? `
                      <div class="tip-box internal-only">
                        <span class="tip-tag">内部技巧</span>
                        ${highlightText(it.tipHtml, query)}
                      </div>
                    ` : ""}
                  </div>
                </article>
              `).join("")}
            </div>
          </section>
        `;
      }).join("");

      // Bind accordions & copy buttons
      container.querySelectorAll(".qa-trigger").forEach(btn => {
        btn.addEventListener("click", () => {
          const item = btn.closest(".qa-item");
          const collapsed = item.classList.toggle("collapsed");
          btn.setAttribute("aria-expanded", String(!collapsed));
          btn.querySelector(".qa-toggle-icon").textContent = collapsed ? "+" : "−";
        });
      });

      container.querySelectorAll("[data-copy-id]").forEach(btn => {
        btn.addEventListener("click", () => {
          const entry = copyMap.get(btn.dataset.copyId);
          if (entry) copyToClipboard(entry.text, btn, entry.label);
        });
      });
    }

    // Bind global controls
    const searchInput = document.getElementById("searchInput");
    const clearBtn = document.getElementById("clearSearch");

    searchInput.addEventListener("input", () => {
      state.query = searchInput.value;
      clearBtn.classList.toggle("visible", state.query.length > 0);
      render();
    });

    function resetAllFilters() {
      state.query = "";
      state.activeSection = "all";
      searchInput.value = "";
      clearBtn.classList.remove("visible");
      render();
    }

    clearBtn.addEventListener("click", () => {
      state.query = "";
      searchInput.value = "";
      clearBtn.classList.remove("visible");
      searchInput.focus();
      render();
    });

    document.getElementById("resetFilter").addEventListener("click", resetAllFilters);
    document.getElementById("emptyReset").addEventListener("click", resetAllFilters);

    document.getElementById("toggleCollapse").addEventListener("click", () => {
      state.allCollapsed = !state.allCollapsed;
      document.getElementById("collapseLabel").textContent = state.allCollapsed ? "展开答案" : "收起答案";
      render();
    });

    const toggleInternalBtn = document.getElementById("toggleInternal");
    toggleInternalBtn.addEventListener("click", () => {
      state.showInternal = !state.showInternal;
      document.body.classList.toggle("hide-internal", !state.showInternal);
      toggleInternalBtn.classList.toggle("active", state.showInternal);
      document.getElementById("internalLabel").textContent = state.showInternal ? "内部技巧：开" : "内部技巧：关";
      showToast(state.showInternal ? "已显示内部客服技巧与定责表" : "已隐藏内部技巧（适合对外展示）");
    });

    document.querySelectorAll("[data-jump]").forEach(btn => {
      btn.addEventListener("click", () => {
        const el = document.querySelector(btn.dataset.jump);
        if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
      });
    });

    // Keyboard shortcuts: / or Cmd/Ctrl+K focuses search, Esc clears
    document.addEventListener("keydown", e => {
      if ((e.key === "/" && document.activeElement !== searchInput) || ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k")) {
        e.preventDefault();
        searchInput.focus();
        searchInput.select();
      } else if (e.key === "Escape" && document.activeElement === searchInput) {
        if (searchInput.value) {
          state.query = "";
          searchInput.value = "";
          clearBtn.classList.remove("visible");
          render();
        } else {
          searchInput.blur();
        }
      }
    });

    // Back to top visibility via IntersectionObserver on hero
    const backTop = document.getElementById("backTop");
    const heroEl = document.querySelector(".hero");
    if ("IntersectionObserver" in window && heroEl) {
      const io = new IntersectionObserver(entries => {
        backTop.classList.toggle("visible", !entries[0].isIntersecting);
      }, { threshold: 0 });
      io.observe(heroEl);
    }
    backTop.addEventListener("click", () => window.scrollTo({ top: 0, behavior: "smooth" }));

    // Init
    document.getElementById("totalBadge").textContent = MANUAL_DATA.qaItems.length + " 组高频问答";
    renderShortcuts();
    renderQuickCards();
    renderHandbookTables();
    render();
  </script>
</body>
</html>
"""


def main():
    md = MD_PATH.read_text(encoding="utf-8")
    data = parse_markdown(md)
    assert len(data["quickCards"]) == 2, f"Expected 2 quickCards, got {len(data['quickCards'])}"
    assert len(data["sections"]) == 8, f"Expected 8 sections, got {len(data['sections'])}"
    assert len(data["qaItems"]) >= 63, f"Expected >=63 qaItems, got {len(data['qaItems'])}"
    assert len(data["matrixRows"]) >= 5, f"Expected matrixRows, got {len(data['matrixRows'])}"
    assert len(data["redblackRows"]) >= 5, f"Expected redblackRows, got {len(data['redblackRows'])}"
    assert len(data["shortcuts"]) >= 10, f"Expected shortcuts, got {len(data['shortcuts'])}"

    json_str = json.dumps(data, ensure_ascii=False)
    # 防止 </script> 意外闭合标签
    json_str = json_str.replace("</script>", "<\\/script>")
    final_html = HTML_TEMPLATE.replace("__MANUAL_DATA_JSON__", json_str)
    OUT_PATH.write_text(final_html, encoding="utf-8")
    print(
        f"Generated {OUT_PATH.name}: "
        f"{len(data['quickCards'])} quick cards, "
        f"{len(data['sections'])} sections, "
        f"{len(data['qaItems'])} Q&As, "
        f"{len(data['matrixRows'])} matrix rows, "
        f"{len(data['redblackRows'])} red/black rows, "
        f"{len(data['shortcuts'])} shortcuts "
        f"({OUT_PATH.stat().st_size:,} bytes)"
    )


if __name__ == "__main__":
    main()
