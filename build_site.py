#!/usr/bin/env python3
"""
将 AI代充客服一问一答手册.md 构建为单文件零依赖现代客服工作台网页 index.html。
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
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t


def make_preview(text: str, limit: int = 56) -> str:
    """生成单行精炼摘要，供问题列表快速扫读。"""
    clean = re.sub(r"\s+", " ", text).strip()
    return clean if len(clean) <= limit else clean[:limit].rstrip("，。、：； ") + "…"


def render_inline_md(text: str) -> str:
    """将行内 Markdown（加粗、行内代码、URL 链接）安全转为 HTML。"""
    escaped = html.escape(text)
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"`([^`]+)`", r"<code>\1</code>", escaped)
    escaped = re.sub(
        r"(https?://[^\s<>&\"']+)",
        r'<a href="\1" target="_blank" rel="noopener noreferrer">\1</a>',
        escaped,
    )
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
        clean_title = re.sub(r"（.*?）", "", title).strip()
        quick_cards.append({
            "id": f"card-{code.lower()}",
            "code": f"/{'须知' if code == 'A' else '结单'}",
            "badge": "成交前留底" if code == "A" else "发货后必发",
            "title": clean_title,
            "subtitle": "新客成交前必发，提前同步质保边界" if code == "A" else "充完随手发出，附网络与防封提醒",
            "copyText": body,
            "preview": make_preview(body, 64),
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
        "五": "amber",
        "六": "slate",
        "七": "amber",
        "八": "red",
    }

    short_names = {
        "一": "售前咨询",
        "二": "发货配合",
        "三": "ChatGPT",
        "四": "Claude 风控",
        "五": "Gemini",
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
                    sc_label_map = {
                        "/须知": "下单须知",
                        "/结单": "发货结单",
                        "/负载": "负载爆满",
                        "/2fa": "两步验证",
                        "/远程": "远程协助",
                        "/电脑": "电脑操作",
                        "/分流": "分流规则",
                        "/违规": "违规防封",
                        "/质保": "掉单质保",
                        "/自退": "主动退款",
                        "/claude": "风控预警",
                        "/锁区": "地区锁区",
                        "/开票": "开发票",
                        "/对公": "对公采购",
                        "/排查": "售后收集",
                        "/续费": "续费提醒",
                    }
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
                            short_desc = sc_label_map.get(cmd, cmd.lstrip("/"))
                            shortcut_items.append({
                                "cmd": cmd,
                                "desc": short_desc,
                                "detail": desc,
                                "target": target_q,
                            })
            continue

        sec_id = f"sec-{idx + 1}"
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
            "tone": color_map.get(cn_num, "slate"),
            "tip": sec_tip,
        })

        q_matches = list(re.finditer(r"^### (Q\d+)：([^\n]+)$", body, re.M))
        for q_idx, qm in enumerate(q_matches):
            q_num = qm.group(1)
            q_title = qm.group(2).strip()
            q_start = qm.end()
            q_end = q_matches[q_idx + 1].start() if q_idx + 1 < len(q_matches) else len(body)
            q_body = body[q_start:q_end].strip()
            q_body = re.sub(r"\n---\s*$", "", q_body).strip()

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
                "sectionTitle": sec_title,
                "sectionShort": short_names.get(cn_num, sec_title),
                "tone": color_map.get(cn_num, "slate"),
                "question": q_title,
                "preview": make_preview(copy_text, 54),
                "answerHtml": render_block_md(ans_md),
                "copyText": copy_text,
                "tipHtml": render_block_md(tip_md) if tip_md else "",
                "secTip": sec_tip,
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
  <title>AI 代充客服应答工作台</title>
  <meta name="description" content="ChatGPT、Claude、Gemini、Cursor、Grok 全场景客服一问一答话术库，支持极速检索与一键复制。" />
  <link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='16' fill='%230071E3'/%3E%3Ctext x='50%25' y='54%25' dominant-baseline='middle' text-anchor='middle' fill='white' font-family='-apple-system,sans-serif' font-size='26' font-weight='700'%3EQA%3C/text%3E%3C/svg%3E" />
  <style>
    :root {
      --bg-canvas: #F5F5F7;
      --bg-shell: rgba(255, 255, 255, 0.72);
      --bg-card: #FFFFFF;
      --bg-muted: #F0F1F4;
      --bg-hover: #F6F7FA;

      --ink-1: #1D1D1F;
      --ink-2: #424245;
      --ink-3: #6E6E73;
      --ink-4: #86868B;

      --accent: #0071E3;
      --accent-hover: #0077ED;
      --accent-soft: #EBF4FF;
      --accent-ring: rgba(0, 113, 227, 0.16);

      --green-bg: #ECFDF3;
      --green-fg: #15803D;
      --red-bg: #FFF1F2;
      --red-fg: #BE123C;
      --amber-bg: #FFFBEB;
      --amber-fg: #B45309;
      --slate-bg: #F1F5F9;
      --slate-fg: #475569;

      --hairline: rgba(15, 23, 42, 0.075);
      --hairline-strong: rgba(15, 23, 42, 0.13);
      --shadow-soft: 0 12px 32px -16px rgba(15, 23, 42, 0.12), 0 2px 6px -1px rgba(15, 23, 42, 0.04);
      --shadow-island: 0 10px 30px -10px rgba(15, 23, 42, 0.14), 0 1px 2px rgba(15, 23, 42, 0.05);

      --ease-spring: cubic-bezier(0.22, 1, 0.36, 1);
      --font-sans: "SF Pro Display", "SF Pro Text", -apple-system, BlinkMacSystemFont, "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
      --font-mono: "SF Mono", "JetBrains Mono", ui-monospace, Menlo, Consolas, monospace;
    }

    * { box-sizing: border-box; }

    html, body {
      margin: 0;
      padding: 0;
      min-height: 100dvh;
      font-family: var(--font-sans);
      color: var(--ink-2);
      background-color: var(--bg-canvas);
      -webkit-font-smoothing: antialiased;
      text-rendering: optimizeLegibility;
    }

    /* Ambient top light bloom */
    body::before {
      content: "";
      position: fixed;
      inset: 0 0 auto 0;
      height: 520px;
      pointer-events: none;
      z-index: 0;
      background:
        radial-gradient(62% 70% at 18% 0%, rgba(0, 113, 227, 0.085), transparent 72%),
        radial-gradient(50% 60% at 86% 4%, rgba(99, 102, 241, 0.055), transparent 70%);
    }

    .app {
      position: relative;
      z-index: 1;
      max-width: 1380px;
      margin: 0 auto;
      padding: 18px 24px 56px;
    }

    /* Floating Glass Island Navbar */
    .nav-wrap {
      position: sticky;
      top: 14px;
      z-index: 40;
      margin-bottom: 24px;
    }

    .nav-island {
      display: flex;
      align-items: center;
      gap: 14px;
      padding: 8px 10px 8px 16px;
      border-radius: 999px;
      background: rgba(255, 255, 255, 0.80);
      backdrop-filter: blur(22px) saturate(180%);
      -webkit-backdrop-filter: blur(22px) saturate(180%);
      border: 1px solid rgba(255, 255, 255, 0.9);
      box-shadow: var(--shadow-island), inset 0 1px 0 rgba(255, 255, 255, 0.9);
    }

    .brand {
      display: flex;
      align-items: center;
      gap: 10px;
      text-decoration: none;
      color: var(--ink-1);
      flex-shrink: 0;
    }

    .brand-icon {
      width: 30px;
      height: 30px;
      border-radius: 10px;
      background: var(--ink-1);
      color: #FFFFFF;
      display: grid;
      place-items: center;
      font-family: var(--font-mono);
      font-size: 12px;
      font-weight: 700;
      letter-spacing: -0.02em;
    }

    .brand-meta {
      display: flex;
      flex-direction: column;
      line-height: 1.15;
    }

    .brand-name {
      font-size: 14px;
      font-weight: 600;
      letter-spacing: -0.015em;
      color: var(--ink-1);
    }

    .brand-sub {
      font-size: 11px;
      color: var(--ink-4);
    }

    /* Spotlight Search */
    .search-box {
      position: relative;
      flex: 1;
      max-width: 520px;
      margin: 0 auto;
    }

    .search-ico {
      position: absolute;
      left: 14px;
      top: 50%;
      transform: translateY(-50%);
      color: var(--ink-4);
      display: flex;
      pointer-events: none;
      transition: color 200ms var(--ease-spring);
    }

    .search-input {
      width: 100%;
      height: 38px;
      padding: 0 76px 0 38px;
      border-radius: 999px;
      border: 1px solid var(--hairline);
      background: rgba(245, 245, 247, 0.85);
      color: var(--ink-1);
      font-family: var(--font-sans);
      font-size: 13.5px;
      outline: none;
      transition: all 220ms var(--ease-spring);
    }

    .search-input::placeholder { color: var(--ink-4); }

    .search-input:focus {
      background: #FFFFFF;
      border-color: var(--accent);
      box-shadow: 0 0 0 4px var(--accent-ring);
    }

    .search-box:focus-within .search-ico { color: var(--accent); }

    .search-right {
      position: absolute;
      right: 10px;
      top: 50%;
      transform: translateY(-50%);
      display: flex;
      align-items: center;
      gap: 6px;
    }

    .btn-clear {
      display: none;
      border: none;
      background: rgba(15, 23, 42, 0.08);
      color: var(--ink-2);
      width: 20px;
      height: 20px;
      border-radius: 999px;
      cursor: pointer;
      font-size: 12px;
      align-items: center;
      justify-content: center;
      padding: 0;
    }

    .btn-clear.visible { display: inline-flex; }
    .btn-clear:hover { background: rgba(15, 23, 42, 0.14); }

    .kbd {
      font-family: var(--font-mono);
      font-size: 11px;
      color: var(--ink-3);
      background: #FFFFFF;
      border: 1px solid var(--hairline-strong);
      border-radius: 6px;
      padding: 1px 6px;
      line-height: 1.5;
    }

    .nav-actions {
      display: flex;
      align-items: center;
      gap: 8px;
      flex-shrink: 0;
    }

    /* Segmented toggle switch for Internal Mode */
    .switch-pill {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      height: 36px;
      padding: 0 14px 0 12px;
      border-radius: 999px;
      border: 1px solid var(--hairline);
      background: #FFFFFF;
      color: var(--ink-2);
      font-family: var(--font-sans);
      font-size: 12.5px;
      font-weight: 500;
      cursor: pointer;
      transition: all 220ms var(--ease-spring);
      white-space: nowrap;
    }

    .switch-pill:hover { border-color: var(--hairline-strong); background: var(--bg-hover); }
    .switch-pill:active { transform: scale(0.97); }

    .switch-dot {
      width: 8px;
      height: 8px;
      border-radius: 999px;
      background: #CBD5E1;
      transition: background-color 220ms var(--ease-spring), box-shadow 220ms var(--ease-spring);
    }

    .switch-pill.active .switch-dot {
      background: #16A34A;
      box-shadow: 0 0 0 3px rgba(22, 163, 74, 0.16);
    }

    /* Quick Action Ribbon (Shortcuts + 2 Must-Send Cards) */
    .deck-top {
      display: grid;
      grid-template-columns: minmax(0, 1.35fr) minmax(0, 1fr);
      gap: 16px;
      margin-bottom: 20px;
    }

    /* Double-Bezel Shell */
    .bezel {
      padding: 6px;
      border-radius: 22px;
      background: rgba(255, 255, 255, 0.58);
      border: 1px solid rgba(15, 23, 42, 0.06);
      box-shadow: var(--shadow-soft);
    }

    .bezel-core {
      background: var(--bg-card);
      border-radius: 16px;
      border: 1px solid rgba(15, 23, 42, 0.045);
      height: 100%;
    }

    .shortcuts-core {
      padding: 16px 18px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      gap: 12px;
    }

    .panel-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
    }

    .eyebrow {
      font-size: 12px;
      font-weight: 600;
      color: var(--ink-1);
      letter-spacing: -0.01em;
      display: inline-flex;
      align-items: center;
      gap: 7px;
    }

    .eyebrow-dot {
      width: 6px;
      height: 6px;
      border-radius: 999px;
      background: var(--accent);
    }

    .panel-hint {
      font-size: 11.5px;
      color: var(--ink-4);
    }

    .shortcut-grid {
      display: flex;
      flex-wrap: wrap;
      gap: 7px;
    }

    .sc-chip {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      padding: 6px 11px;
      border-radius: 10px;
      border: 1px solid var(--hairline);
      background: var(--bg-canvas);
      color: var(--ink-2);
      font-family: var(--font-sans);
      font-size: 12px;
      cursor: pointer;
      transition: all 200ms var(--ease-spring);
    }

    .sc-chip:hover {
      background: #FFFFFF;
      border-color: rgba(0, 113, 227, 0.35);
      color: var(--ink-1);
      transform: translateY(-1px);
      box-shadow: 0 4px 12px -4px rgba(0, 113, 227, 0.18);
    }

    .sc-chip:active { transform: scale(0.97); }

    .sc-cmd {
      font-family: var(--font-mono);
      font-size: 11.5px;
      font-weight: 600;
      color: var(--accent);
    }

    .sc-chip.copied {
      background: var(--green-bg);
      border-color: rgba(21, 128, 61, 0.25);
      color: var(--green-fg);
    }

    .sc-chip.copied .sc-cmd { color: var(--green-fg); }

    /* Must-Send Compact Pair */
    .must-cards {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 10px;
      padding: 10px;
    }

    .must-card {
      border-radius: 13px;
      background: var(--bg-canvas);
      border: 1px solid var(--hairline);
      padding: 13px 14px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      gap: 10px;
      transition: all 220ms var(--ease-spring);
    }

    .must-card:hover {
      background: #FFFFFF;
      border-color: var(--hairline-strong);
      box-shadow: 0 6px 18px -10px rgba(15, 23, 42, 0.12);
    }

    .must-top {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 6px;
    }

    .badge {
      display: inline-flex;
      align-items: center;
      font-size: 11px;
      font-weight: 600;
      padding: 2px 8px;
      border-radius: 6px;
      line-height: 1.45;
      white-space: nowrap;
    }

    .badge-blue { background: var(--accent-soft); color: var(--accent); }
    .badge-green { background: var(--green-bg); color: var(--green-fg); }
    .badge-red { background: var(--red-bg); color: var(--red-fg); }
    .badge-amber { background: var(--amber-bg); color: var(--amber-fg); }
    .badge-slate { background: var(--slate-bg); color: var(--slate-fg); }

    .must-title {
      margin: 6px 0 3px;
      font-size: 14px;
      font-weight: 600;
      color: var(--ink-1);
      letter-spacing: -0.01em;
    }

    .must-desc {
      margin: 0;
      font-size: 12px;
      color: var(--ink-3);
      line-height: 1.45;
    }

    .must-actions {
      display: flex;
      align-items: center;
      gap: 6px;
      margin-top: 2px;
    }

    .btn-mini-copy {
      flex: 1;
      height: 30px;
      border-radius: 8px;
      border: none;
      background: var(--ink-1);
      color: #FFFFFF;
      font-family: var(--font-sans);
      font-size: 12px;
      font-weight: 500;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 5px;
      transition: all 180ms var(--ease-spring);
    }

    .btn-mini-copy:hover { background: #333336; }
    .btn-mini-copy:active { transform: scale(0.97); }
    .btn-mini-copy.copied { background: var(--green-fg); }

    .btn-mini-view {
      height: 30px;
      padding: 0 10px;
      border-radius: 8px;
      border: 1px solid var(--hairline-strong);
      background: #FFFFFF;
      color: var(--ink-2);
      font-family: var(--font-sans);
      font-size: 12px;
      cursor: pointer;
      transition: all 180ms var(--ease-spring);
    }

    .btn-mini-view:hover { border-color: var(--ink-1); color: var(--ink-1); }

    /* Main Workspace: 3-Column Master-Detail Workbench */
    .workbench {
      display: grid;
      grid-template-columns: 206px minmax(310px, 410px) minmax(0, 1fr);
      gap: 16px;
      align-items: start;
    }

    /* Left Category Column */
    .cat-rail {
      position: sticky;
      top: 78px;
    }

    .cat-core {
      padding: 10px;
    }

    .cat-label {
      font-size: 11px;
      font-weight: 600;
      color: var(--ink-4);
      padding: 6px 10px 6px;
      letter-spacing: 0.03em;
    }

    .cat-list {
      list-style: none;
      margin: 0;
      padding: 0;
      display: flex;
      flex-direction: column;
      gap: 2px;
    }

    .cat-btn {
      width: 100%;
      border: none;
      background: transparent;
      border-radius: 10px;
      padding: 8px 10px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      font-family: var(--font-sans);
      font-size: 13px;
      font-weight: 500;
      color: var(--ink-2);
      cursor: pointer;
      transition: all 180ms var(--ease-spring);
      text-align: left;
    }

    .cat-btn:hover { background: var(--bg-hover); color: var(--ink-1); }

    .cat-btn.active {
      background: var(--accent-soft);
      color: var(--accent);
      font-weight: 600;
    }

    .cat-btn.empty { opacity: 0.4; }

    .cat-count {
      font-family: var(--font-mono);
      font-size: 11px;
      font-variant-numeric: tabular-nums;
      padding: 1px 7px;
      border-radius: 999px;
      background: var(--bg-muted);
      color: var(--ink-3);
      flex-shrink: 0;
    }

    .cat-btn.active .cat-count {
      background: rgba(0, 113, 227, 0.14);
      color: var(--accent);
    }

    .cat-divider {
      height: 1px;
      background: var(--hairline);
      margin: 8px 6px;
    }

    /* Middle Question List */
    .list-bezel {
      position: sticky;
      top: 78px;
    }

    .list-core {
      display: flex;
      flex-direction: column;
      max-height: calc(100dvh - 106px);
      overflow: hidden;
    }

    .list-header {
      padding: 14px 16px 12px;
      border-bottom: 1px solid var(--hairline);
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      flex-shrink: 0;
    }

    .list-title {
      font-size: 13.5px;
      font-weight: 600;
      color: var(--ink-1);
    }

    .list-meta {
      font-family: var(--font-mono);
      font-size: 11.5px;
      color: var(--ink-4);
      font-variant-numeric: tabular-nums;
    }

    .q-scroll {
      overflow-y: auto;
      padding: 8px;
      display: flex;
      flex-direction: column;
      gap: 4px;
    }

    .q-scroll::-webkit-scrollbar { width: 6px; }
    .q-scroll::-webkit-scrollbar-thumb { background: rgba(15, 23, 42, 0.12); border-radius: 999px; }
    .q-scroll::-webkit-scrollbar-track { background: transparent; }

    .q-row {
      position: relative;
      width: 100%;
      border: 1px solid transparent;
      background: transparent;
      border-radius: 12px;
      padding: 11px 12px;
      text-align: left;
      cursor: pointer;
      display: flex;
      flex-direction: column;
      gap: 5px;
      font-family: var(--font-sans);
      transition: all 180ms var(--ease-spring);
    }

    .q-row:hover {
      background: var(--bg-hover);
      border-color: var(--hairline);
    }

    .q-row.selected {
      background: var(--accent-soft);
      border-color: rgba(0, 113, 227, 0.24);
    }

    .q-row-top {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
    }

    .q-row-tags {
      display: flex;
      align-items: center;
      gap: 6px;
    }

    .q-id {
      font-family: var(--font-mono);
      font-size: 11px;
      font-weight: 600;
      color: var(--ink-3);
      font-variant-numeric: tabular-nums;
    }

    .q-row.selected .q-id { color: var(--accent); }

    .q-sec-tag {
      font-size: 10.5px;
      font-weight: 500;
      color: var(--ink-4);
    }

    .q-quick-copy {
      opacity: 0;
      border: 1px solid var(--hairline-strong);
      background: #FFFFFF;
      color: var(--ink-1);
      border-radius: 7px;
      padding: 2px 8px;
      font-size: 11px;
      font-weight: 500;
      cursor: pointer;
      transition: all 160ms var(--ease-spring);
    }

    .q-row:hover .q-quick-copy,
    .q-row.selected .q-quick-copy {
      opacity: 1;
    }

    .q-quick-copy:hover {
      background: var(--accent);
      border-color: var(--accent);
      color: #FFFFFF;
    }

    .q-quick-copy.copied {
      opacity: 1;
      background: var(--green-fg);
      border-color: var(--green-fg);
      color: #FFFFFF;
    }

    .q-row-title {
      font-size: 13.5px;
      font-weight: 600;
      color: var(--ink-1);
      line-height: 1.42;
      text-wrap: pretty;
    }

    .q-row-preview {
      font-size: 12px;
      color: var(--ink-4);
      line-height: 1.45;
      display: -webkit-box;
      -webkit-line-clamp: 1;
      -webkit-box-orient: vertical;
      overflow: hidden;
    }

    /* Right Detail Stage */
    .detail-bezel {
      position: sticky;
      top: 78px;
    }

    .detail-core {
      padding: 28px 30px;
      min-height: 460px;
      display: flex;
      flex-direction: column;
      gap: 20px;
    }

    .detail-top {
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: 14px;
      padding-bottom: 18px;
      border-bottom: 1px solid var(--hairline);
    }

    .detail-eyebrow {
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
      margin-bottom: 10px;
    }

    .detail-title {
      margin: 0;
      font-size: 21px;
      font-weight: 700;
      letter-spacing: -0.025em;
      line-height: 1.32;
      color: var(--ink-1);
      text-wrap: balance;
    }

    .detail-nav-btns {
      display: flex;
      align-items: center;
      gap: 6px;
      flex-shrink: 0;
    }

    .icon-btn {
      width: 32px;
      height: 32px;
      border-radius: 999px;
      border: 1px solid var(--hairline);
      background: var(--bg-canvas);
      color: var(--ink-2);
      display: grid;
      place-items: center;
      cursor: pointer;
      transition: all 180ms var(--ease-spring);
    }

    .icon-btn:hover:not(:disabled) {
      background: #FFFFFF;
      border-color: var(--hairline-strong);
      color: var(--ink-1);
    }

    .icon-btn:disabled { opacity: 0.35; cursor: not-allowed; }

    /* Answer Script Card */
    .script-card {
      background: var(--bg-canvas);
      border: 1px solid var(--hairline);
      border-radius: 16px;
      padding: 22px 24px;
      position: relative;
    }

    .script-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      margin-bottom: 14px;
    }

    .script-label {
      font-size: 12px;
      font-weight: 600;
      color: var(--ink-3);
      display: inline-flex;
      align-items: center;
      gap: 6px;
    }

    .btn-primary-copy {
      height: 38px;
      padding: 0 8px 0 16px;
      border-radius: 999px;
      border: none;
      background: var(--accent);
      color: #FFFFFF;
      font-family: var(--font-sans);
      font-size: 13px;
      font-weight: 600;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 10px;
      box-shadow: 0 6px 18px -6px rgba(0, 113, 227, 0.55);
      transition: all 220ms var(--ease-spring);
    }

    .btn-primary-copy:hover {
      background: var(--accent-hover);
      transform: translateY(-1px);
      box-shadow: 0 10px 22px -6px rgba(0, 113, 227, 0.6);
    }

    .btn-primary-copy:active { transform: scale(0.97); }

    .btn-primary-copy.copied {
      background: var(--green-fg);
      box-shadow: 0 6px 18px -6px rgba(21, 128, 61, 0.45);
    }

    .btn-circle {
      width: 24px;
      height: 24px;
      border-radius: 999px;
      background: rgba(255, 255, 255, 0.2);
      display: grid;
      place-items: center;
      transition: transform 220ms var(--ease-spring);
    }

    .btn-primary-copy:hover .btn-circle { transform: scale(1.08); }

    .script-body {
      font-size: 15px;
      line-height: 1.78;
      color: var(--ink-1);
      max-width: 66ch;
    }

    .script-body p { margin: 0 0 12px; }
    .script-body p:last-child,
    .script-body ul:last-child,
    .script-body ol:last-child { margin-bottom: 0; }

    .script-body ul,
    .script-body ol {
      margin: 6px 0 12px;
      padding-left: 20px;
    }

    .script-body li { margin-bottom: 6px; }
    .script-body strong { color: #000000; font-weight: 600; }

    .script-body code {
      font-family: var(--font-mono);
      font-size: 13px;
      background: #FFFFFF;
      border: 1px solid var(--hairline);
      padding: 1px 6px;
      border-radius: 6px;
      color: var(--ink-1);
      word-break: break-word;
    }

    .script-body a {
      color: var(--accent);
      text-decoration: none;
      border-bottom: 1px solid rgba(0, 113, 227, 0.28);
      word-break: break-all;
      transition: border-color 160ms ease, color 160ms ease;
    }

    .script-body a:hover {
      color: var(--accent-hover);
      border-bottom-color: var(--accent-hover);
    }

    /* Internal Tip Box */
    .tip-panel {
      background: var(--amber-bg);
      border: 1px solid rgba(180, 83, 9, 0.16);
      border-radius: 14px;
      padding: 14px 18px;
      color: #78350F;
      font-size: 13.5px;
      line-height: 1.65;
    }

    .tip-head {
      font-size: 12px;
      font-weight: 700;
      color: var(--amber-fg);
      margin-bottom: 6px;
      display: flex;
      align-items: center;
      gap: 6px;
    }

    .tip-panel p { margin: 0 0 6px; }
    .tip-panel p:last-child,
    .tip-panel ol:last-child,
    .tip-panel ul:last-child { margin-bottom: 0; }
    .tip-panel ol, .tip-panel ul { margin: 4px 0 0; padding-left: 18px; }

    .sec-alert {
      background: var(--red-bg);
      border: 1px solid rgba(190, 18, 60, 0.14);
      border-radius: 12px;
      padding: 12px 16px;
      font-size: 13px;
      color: var(--red-fg);
      line-height: 1.55;
    }

    .detail-foot {
      margin-top: auto;
      padding-top: 14px;
      border-top: 1px solid var(--hairline);
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 8px;
      font-size: 12px;
      color: var(--ink-4);
    }

    /* Internal Handbook View (Matrix + Red/Black) */
    .handbook-view {
      display: flex;
      flex-direction: column;
      gap: 24px;
    }

    .hb-title {
      margin: 0 0 4px;
      font-size: 19px;
      font-weight: 700;
      color: var(--ink-1);
      letter-spacing: -0.02em;
    }

    .hb-sub {
      margin: 0 0 14px;
      font-size: 13px;
      color: var(--ink-3);
    }

    .table-box {
      overflow-x: auto;
      border-radius: 14px;
      border: 1px solid var(--hairline);
      background: #FFFFFF;
    }

    table {
      width: 100%;
      border-collapse: collapse;
      font-size: 13px;
      text-align: left;
    }

    thead th {
      background: var(--bg-canvas);
      color: var(--ink-3);
      font-size: 11.5px;
      font-weight: 600;
      padding: 11px 14px;
      border-bottom: 1px solid var(--hairline);
      white-space: nowrap;
    }

    tbody td {
      padding: 12px 14px;
      border-bottom: 1px solid var(--hairline);
      vertical-align: top;
      line-height: 1.55;
      color: var(--ink-2);
    }

    tbody tr:last-child td { border-bottom: none; }
    tbody td strong { color: var(--ink-1); }
    tbody td code {
      font-family: var(--font-mono);
      font-size: 11.5px;
      background: var(--bg-canvas);
      padding: 1px 5px;
      border-radius: 5px;
    }

    .cell-bad { color: var(--red-fg); background: #FFF8F8; }
    .cell-good { color: var(--green-fg); background: #F6FDF8; }

    /* Highlight */
    mark.hl {
      background: #FEF08A;
      color: var(--ink-1);
      padding: 0 2px;
      border-radius: 3px;
    }

    /* Hide internal guidance */
    body.hide-internal .internal-only { display: none !important; }

    /* Empty state */
    .empty-box {
      padding: 56px 20px;
      text-align: center;
      color: var(--ink-3);
    }

    .empty-box h3 {
      margin: 0 0 8px;
      font-size: 16px;
      color: var(--ink-1);
    }

    .empty-box p {
      margin: 0 0 18px;
      font-size: 13.5px;
    }

    /* Mobile inline detail (hidden on desktop) */
    .mobile-inline { display: none; }

    /* Mobile Category Rail */
    .mobile-cats {
      display: none;
      overflow-x: auto;
      gap: 6px;
      padding-bottom: 12px;
      margin-bottom: 8px;
      -webkit-overflow-scrolling: touch;
    }

    .mobile-cats::-webkit-scrollbar { display: none; }

    .m-cat-chip {
      flex-shrink: 0;
      border: 1px solid var(--hairline);
      background: #FFFFFF;
      color: var(--ink-2);
      border-radius: 999px;
      padding: 6px 13px;
      font-size: 12.5px;
      font-weight: 500;
      font-family: var(--font-sans);
      cursor: pointer;
    }

    .m-cat-chip.active {
      background: var(--ink-1);
      border-color: var(--ink-1);
      color: #FFFFFF;
    }

    /* Toast */
    .toast {
      position: fixed;
      bottom: 24px;
      left: 50%;
      transform: translateX(-50%) translateY(18px) scale(0.96);
      background: rgba(29, 29, 31, 0.92);
      backdrop-filter: blur(12px);
      -webkit-backdrop-filter: blur(12px);
      color: #FFFFFF;
      font-size: 13px;
      font-weight: 500;
      padding: 10px 18px;
      border-radius: 999px;
      box-shadow: 0 14px 32px -10px rgba(0, 0, 0, 0.35);
      opacity: 0;
      pointer-events: none;
      transition: all 240ms var(--ease-spring);
      z-index: 90;
    }

    .toast.show {
      opacity: 1;
      transform: translateX(-50%) translateY(0) scale(1);
    }

    /* Responsive Breakpoints */
    @media (max-width: 1120px) {
      .deck-top { grid-template-columns: 1fr; }
      .workbench { grid-template-columns: 184px minmax(280px, 340px) minmax(0, 1fr); }
    }

    @media (max-width: 920px) {
      .app { padding: 12px 14px 48px; }
      .nav-wrap { top: 8px; margin-bottom: 14px; }
      .nav-island { border-radius: 18px; padding: 8px 10px; gap: 8px; }
      .brand-meta, .kbd { display: none; }
      .cat-rail, .detail-bezel { display: none; }
      .mobile-cats { display: flex; }
      .workbench { grid-template-columns: 1fr; }
      .list-bezel { position: static; }
      .list-core { max-height: none; }
      .must-cards { grid-template-columns: 1fr; }
      .mobile-inline {
        display: block;
        margin-top: 10px;
        padding-top: 10px;
        border-top: 1px solid var(--hairline);
      }
      .q-row:not(.selected) .mobile-inline { display: none; }
      .q-row.selected .q-row-preview { display: none; }
    }
  </style>
</head>
<body>
  <div class="app">
    <!-- Floating Glass Island -->
    <header class="nav-wrap">
      <div class="nav-island">
        <a class="brand" href="#top" id="brandHome">
          <span class="brand-icon">QA</span>
          <span class="brand-meta">
            <span class="brand-name">代充应答工作台</span>
            <span class="brand-sub" id="brandStats">64 组全场景话术</span>
          </span>
        </a>

        <div class="search-box">
          <span class="search-ico" aria-hidden="true">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>
          </span>
          <input
            id="searchInput"
            class="search-input"
            type="search"
            placeholder="搜场景、报错或编号（降智、401、远程、家庭组、对公、Q20）"
            autocomplete="off"
          />
          <div class="search-right">
            <button id="clearBtn" class="btn-clear" type="button" aria-label="清空搜索">×</button>
            <span class="kbd">/</span>
          </div>
        </div>

        <div class="nav-actions">
          <button id="toggleInternal" class="switch-pill active" type="button" title="关闭后隐藏所有内部技巧、定责表与红黑榜，方便对外演示">
            <span class="switch-dot"></span>
            <span id="internalText">内部技巧</span>
          </button>
        </div>
      </div>
    </header>

    <!-- Top Action Deck: Shortcuts + Must-Send Cards -->
    <section class="deck-top" aria-label="快捷操作区">
      <div class="bezel">
        <div class="bezel-core shortcuts-core">
          <div class="panel-head">
            <span class="eyebrow"><span class="eyebrow-dot"></span>高频快捷短语（单击直接复制）</span>
            <span class="panel-hint">右键查看详情</span>
          </div>
          <div id="shortcutGrid" class="shortcut-grid"></div>
        </div>
      </div>

      <div class="bezel">
        <div class="bezel-core must-cards" id="mustCards"></div>
      </div>
    </section>

    <!-- Mobile Category Rail -->
    <nav id="mobileCats" class="mobile-cats" aria-label="移动端分类"></nav>

    <!-- Main Master-Detail Workbench -->
    <div class="workbench">
      <!-- Left: Categories -->
      <aside class="cat-rail" aria-label="场景分类">
        <div class="bezel">
          <div class="bezel-core cat-core">
            <div class="cat-label">问答场景</div>
            <ul id="catList" class="cat-list"></ul>
            <div class="cat-divider internal-only"></div>
            <div class="cat-label internal-only">内部参考</div>
            <ul class="cat-list internal-only">
              <li>
                <button class="cat-btn" id="handbookNavBtn" type="button" data-cat="__handbook__">
                  <span>定责矩阵 &amp; 红黑榜</span>
                  <span class="cat-count">2</span>
                </button>
              </li>
            </ul>
          </div>
        </div>
      </aside>

      <!-- Middle: Compact Question List -->
      <section class="list-bezel" aria-label="问题清单">
        <div class="bezel">
          <div class="bezel-core list-core">
            <div class="list-header">
              <span class="list-title" id="listTitle">全部场景</span>
              <span class="list-meta" id="listMeta">64 条</span>
            </div>
            <div id="qScroll" class="q-scroll"></div>
          </div>
        </div>
      </section>

      <!-- Right: Focused Detail Stage -->
      <main class="detail-bezel" aria-label="话术详情工作台">
        <div class="bezel">
          <div id="detailCore" class="bezel-core detail-core"></div>
        </div>
      </main>
    </div>
  </div>

  <div id="toast" class="toast" role="status" aria-live="polite"></div>

  <script>
    const DATA = __MANUAL_DATA_JSON__;

    const state = {
      activeCat: "all",
      query: "",
      selectedId: DATA.qaItems[0]?.id || null,
      showInternal: true
    };

    const copyMap = new Map();
    DATA.quickCards.forEach(c => copyMap.set(c.id, { text: c.copyText, label: c.title }));
    DATA.qaItems.forEach(q => copyMap.set(q.id, { text: q.copyText, label: q.id + " " + q.question }));

    const toneBadge = {
      blue: "badge-blue",
      green: "badge-green",
      red: "badge-red",
      amber: "badge-amber",
      slate: "badge-slate"
    };

    let toastTimer = null;
    function showToast(msg) {
      const el = document.getElementById("toast");
      el.textContent = msg;
      el.classList.add("show");
      clearTimeout(toastTimer);
      toastTimer = setTimeout(() => el.classList.remove("show"), 1800);
    }

    async function copyText(text, btn, label) {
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
        if (btn) {
          btn.classList.add("copied");
          const span = btn.querySelector("[data-copy-label]");
          if (span) {
            if (!span.dataset.orig) span.dataset.orig = span.textContent;
            span.textContent = "已复制";
          }
          clearTimeout(btn._t);
          btn._t = setTimeout(() => {
            btn.classList.remove("copied");
            if (span && span.dataset.orig) span.textContent = span.dataset.orig;
          }, 1400);
        }
        showToast("已复制：" + label);
      } catch (e) {
        showToast("复制失败，请手动选中复制");
      }
    }

    function escapeRegex(s) {
      return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    }

    function highlight(htmlStr, query) {
      if (!query) return htmlStr;
      const toks = query.trim().split(/\s+/).filter(Boolean);
      if (!toks.length) return htmlStr;
      const re = new RegExp("(" + toks.map(escapeRegex).join("|") + ")", "gi");
      return htmlStr.replace(/(<[^>]+>)|([^<]+)/g, (m, tag, txt) =>
        tag ? tag : txt.replace(re, '<mark class="hl">$1</mark>')
      );
    }

    function matches(item, query) {
      if (!query) return true;
      const toks = query.trim().toLowerCase().split(/\s+/).filter(Boolean);
      return toks.every(t => item.searchIndex.includes(t));
    }

    function getFilteredItems() {
      const q = state.query.trim();
      const matched = DATA.qaItems.filter(it => matches(it, q));
      if (state.activeCat === "all" || state.activeCat === "__handbook__") return matched;
      return matched.filter(it => it.sectionId === state.activeCat);
    }

    function renderShortcuts() {
      const grid = document.getElementById("shortcutGrid");
      grid.innerHTML = DATA.shortcuts.map(s => `
        <button class="sc-chip" type="button" data-target="${s.target || ""}" title="单击直接复制：${s.detail.replace(/"/g, "&quot;")}">
          <span class="sc-cmd">${s.cmd}</span>
          <span>${s.desc}</span>
        </button>
      `).join("");

      grid.querySelectorAll(".sc-chip").forEach(btn => {
        btn.addEventListener("click", () => {
          const id = btn.dataset.target;
          const entry = copyMap.get(id);
          if (entry) copyText(entry.text, btn, btn.querySelector(".sc-cmd").textContent);
        });
        btn.addEventListener("contextmenu", e => {
          e.preventDefault();
          const id = btn.dataset.target;
          if (id) jumpToItem(id);
        });
      });
    }

    function renderMustCards() {
      const wrap = document.getElementById("mustCards");
      wrap.innerHTML = DATA.quickCards.map(c => `
        <div class="must-card">
          <div>
            <div class="must-top">
              <span class="badge ${c.id === "card-a" ? "badge-red" : "badge-green"}">${c.badge}</span>
              <span class="kbd">${c.code}</span>
            </div>
            <h2 class="must-title">${c.title}</h2>
            <p class="must-desc">${c.subtitle}</p>
          </div>
          <div class="must-actions">
            <button class="btn-mini-copy" type="button" data-card-copy="${c.id}">
              <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><rect width="14" height="14" x="8" y="8" rx="2"/><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/></svg>
              <span data-copy-label>一键复制</span>
            </button>
            <button class="btn-mini-view" type="button" data-card-view="${c.id}">看全文</button>
          </div>
        </div>
      `).join("");

      wrap.querySelectorAll("[data-card-copy]").forEach(btn => {
        btn.addEventListener("click", () => {
          const entry = copyMap.get(btn.dataset.cardCopy);
          if (entry) copyText(entry.text, btn, entry.label);
        });
      });

      wrap.querySelectorAll("[data-card-view]").forEach(btn => {
        btn.addEventListener("click", () => {
          state.selectedId = btn.dataset.cardView;
          if (state.activeCat === "__handbook__") state.activeCat = "all";
          render();
          if (window.innerWidth <= 920) {
            showToast("请点右侧「一键复制」或横屏查看全文");
          }
        });
      });
    }

    function jumpToItem(id) {
      state.query = "";
      document.getElementById("searchInput").value = "";
      document.getElementById("clearBtn").classList.remove("visible");
      state.activeCat = "all";
      state.selectedId = id;
      render();
      const row = document.querySelector(`.q-row[data-qid="${id}"]`);
      if (row) row.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }

    function renderCategories() {
      const q = state.query.trim();
      const allMatched = DATA.qaItems.filter(it => matches(it, q));
      const counts = {};
      DATA.sections.forEach(s => { counts[s.id] = 0; });
      allMatched.forEach(it => { counts[it.sectionId]++; });

      const items = [
        { id: "all", label: "全部场景", count: allMatched.length },
        ...DATA.sections.map(s => ({ id: s.id, label: s.shortName, count: counts[s.id] || 0 }))
      ];

      document.getElementById("catList").innerHTML = items.map(it => `
        <li>
          <button
            class="cat-btn ${state.activeCat === it.id ? "active" : ""} ${it.count === 0 && it.id !== "all" ? "empty" : ""}"
            type="button"
            data-cat="${it.id}"
          >
            <span>${it.label}</span>
            <span class="cat-count">${it.count}</span>
          </button>
        </li>
      `).join("");

      const hbBtn = document.getElementById("handbookNavBtn");
      hbBtn.classList.toggle("active", state.activeCat === "__handbook__");

      const mobileCats = [
        ...items,
        ...(state.showInternal ? [{ id: "__handbook__", label: "定责 & 红黑榜", count: 2 }] : [])
      ];
      document.getElementById("mobileCats").innerHTML = mobileCats.map(it => `
        <button class="m-cat-chip ${state.activeCat === it.id ? "active" : ""}" type="button" data-cat="${it.id}">
          ${it.label} · ${it.count}
        </button>
      `).join("");

      document.querySelectorAll("[data-cat]").forEach(btn => {
        btn.addEventListener("click", () => {
          state.activeCat = btn.dataset.cat;
          if (state.activeCat !== "__handbook__") {
            const list = getFilteredItems();
            if (list.length && !list.some(x => x.id === state.selectedId)) {
              state.selectedId = list[0].id;
            }
          }
          render();
        });
      });
    }

    function renderHandbookHTML() {
      const statusBadge = {
        pass: "badge-green",
        deny: "badge-red",
        check: "badge-amber",
        neutral: "badge-slate"
      };
      return `
        <div class="handbook-view">
          <div id="hb-matrix">
            <span class="badge badge-amber" style="margin-bottom:10px">仅内部客服参考</span>
            <h2 class="hb-title">一眼定责矩阵</h2>
            <p class="hb-sub">遇到售后先判归属类别，不乱背锅也不错拒。</p>
            <div class="table-box">
              <table>
                <thead>
                  <tr>
                    <th>客户反馈现象</th>
                    <th>常见真实原因</th>
                    <th>质保界定</th>
                    <th>标准处理动作</th>
                  </tr>
                </thead>
                <tbody>
                  ${DATA.matrixRows.map(r => `
                    <tr>
                      <td><strong>${r.symptom}</strong></td>
                      <td>${r.cause}</td>
                      <td><span class="badge ${statusBadge[r.statusType] || 'badge-slate'}">${r.statusLabel}</span></td>
                      <td>${r.action}</td>
                    </tr>
                  `).join("")}
                </tbody>
              </table>
            </div>
          </div>

          <div id="hb-redblack">
            <h2 class="hb-title">客服沟通红黑榜</h2>
            <p class="hb-sub">踩雷词直接拉爆纠纷率，统一按推荐口径回复。</p>
            <div class="table-box">
              <table>
                <thead>
                  <tr>
                    <th>绝对不要说</th>
                    <th>推荐改成这样说</th>
                    <th>原因说明</th>
                  </tr>
                </thead>
                <tbody>
                  ${DATA.redblackRows.map(r => `
                    <tr>
                      <td class="cell-bad">${r.bad}</td>
                      <td class="cell-good">${r.good}</td>
                      <td>${r.reason}</td>
                    </tr>
                  `).join("")}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      `;
    }

    function renderListAndDetail() {
      const listEl = document.getElementById("qScroll");
      const detailEl = document.getElementById("detailCore");
      const listTitle = document.getElementById("listTitle");
      const listMeta = document.getElementById("listMeta");
      const q = state.query.trim();

      if (state.activeCat === "__handbook__") {
        listTitle.textContent = "内部心法";
        listMeta.textContent = "2 项";
        listEl.innerHTML = `
          <div class="q-row selected" data-hb-jump="hb-matrix" role="button" tabindex="0">
            <div class="q-row-top"><span class="q-id">01</span><span class="q-sec-tag">售后判定</span></div>
            <div class="q-row-title">一眼定责矩阵</div>
            <div class="q-row-preview">区分掉订阅、封号、主动退款资金到账与网络问题</div>
          </div>
          <div class="q-row" data-hb-jump="hb-redblack" role="button" tabindex="0">
            <div class="q-row-top"><span class="q-id">02</span><span class="q-sec-tag">话术规范</span></div>
            <div class="q-row-title">客服沟通红黑榜</div>
            <div class="q-row-preview">禁止承诺绝对不封号、禁止甩锅语气与合规边界</div>
          </div>
          <div class="mobile-inline" style="padding:12px 4px">${renderHandbookHTML()}</div>
        `;
        detailEl.innerHTML = renderHandbookHTML();
        listEl.querySelectorAll("[data-hb-jump]").forEach(row => {
          row.addEventListener("click", () => {
            listEl.querySelectorAll("[data-hb-jump]").forEach(r => r.classList.remove("selected"));
            row.classList.add("selected");
            const target = document.getElementById(row.dataset.hbJump);
            if (target) target.scrollIntoView({ behavior: "smooth", block: "start" });
          });
        });
        return;
      }

      const items = getFilteredItems();
      const secObj = DATA.sections.find(s => s.id === state.activeCat);
      listTitle.textContent = secObj ? secObj.shortName : (q ? "搜索结果" : "全部场景");
      listMeta.textContent = items.length + " 条";

      const isQuickCardSelected = DATA.quickCards.some(c => c.id === state.selectedId);
      if (!isQuickCardSelected && items.length && !items.some(it => it.id === state.selectedId)) {
        state.selectedId = items[0].id;
      }

      if (!items.length) {
        listEl.innerHTML = `
          <div class="empty-box">
            <h3>没找到匹配的话术</h3>
            <p>试试更短的关键词，如：负载、降智、401、远程、家庭组、对公、自退</p>
            <button class="btn-mini-view" id="resetEmpty" type="button">查看全部话术</button>
          </div>
        `;
        listEl.querySelector("#resetEmpty").addEventListener("click", () => {
          state.query = "";
          state.activeCat = "all";
          document.getElementById("searchInput").value = "";
          document.getElementById("clearBtn").classList.remove("visible");
          render();
        });
        detailEl.innerHTML = `
          <div class="empty-box" style="margin:auto">
            <h3>暂无选中话术</h3>
            <p>清空搜索关键词即可回到全部 ${DATA.qaItems.length} 组客服问答。</p>
          </div>
        `;
        return;
      }

      listEl.innerHTML = items.map(it => {
        const isSel = it.id === state.selectedId;
        return `
          <div class="q-row ${isSel ? "selected" : ""}" data-qid="${it.id}" role="button" tabindex="0">
            <div class="q-row-top">
              <div class="q-row-tags">
                <span class="q-id">${it.id}</span>
                <span class="q-sec-tag">${it.sectionShort}</span>
              </div>
              <button class="q-quick-copy" type="button" data-quick-copy="${it.id}">
                <span data-copy-label>复制</span>
              </button>
            </div>
            <div class="q-row-title">${highlight(it.question, q)}</div>
            <div class="q-row-preview">${highlight(it.preview, q)}</div>

            <!-- Mobile inline expanded content -->
            <div class="mobile-inline">
              <div class="script-card" style="padding:14px 16px;margin-bottom:10px">
                <div class="script-body" style="font-size:14px">${highlight(it.answerHtml, q)}</div>
              </div>
              ${it.tipHtml ? `<div class="tip-panel internal-only" style="margin-bottom:10px"><div class="tip-head">内部技巧</div>${it.tipHtml}</div>` : ""}
              <button class="btn-primary-copy" style="width:100%;justify-content:center" type="button" data-quick-copy="${it.id}">
                <span data-copy-label>一键复制发送给客户</span>
              </button>
            </div>
          </div>
        `;
      }).join("");

      listEl.querySelectorAll(".q-row").forEach(row => {
        row.addEventListener("click", e => {
          if (e.target.closest("[data-quick-copy]")) return;
          state.selectedId = row.dataset.qid;
          renderListAndDetail();
        });
      });

      listEl.querySelectorAll("[data-quick-copy]").forEach(btn => {
        btn.addEventListener("click", e => {
          e.stopPropagation();
          const entry = copyMap.get(btn.dataset.quickCopy);
          if (entry) copyText(entry.text, btn, entry.label);
        });
      });

      // Render Right Detail Stage
      if (isQuickCardSelected) {
        const card = DATA.quickCards.find(c => c.id === state.selectedId);
        detailEl.innerHTML = `
          <div class="detail-top">
            <div>
              <div class="detail-eyebrow">
                <span class="badge ${card.id === "card-a" ? "badge-red" : "badge-green"}">${card.badge}</span>
                <span class="kbd">${card.code}</span>
              </div>
              <h1 class="detail-title">${card.title}</h1>
            </div>
          </div>
          <div class="script-card">
            <div class="script-head">
              <span class="script-label">直接发送给客户的完整文案</span>
              <button class="btn-primary-copy" type="button" id="stageCopyBtn">
                <span data-copy-label>一键复制话术</span>
                <span class="btn-circle">
                  <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><rect width="14" height="14" x="8" y="8" rx="2"/><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/></svg>
                </span>
              </button>
            </div>
            <div class="script-body">${card.html}</div>
          </div>
          <div class="detail-foot">
            <span>建议在微信 / 企业微信中设为快捷短语 ${card.code}</span>
            <span>自动输出干净纯文本</span>
          </div>
        `;
        detailEl.querySelector("#stageCopyBtn").addEventListener("click", function () {
          copyText(card.copyText, this, card.title);
        });
        return;
      }

      const curIdx = items.findIndex(it => it.id === state.selectedId);
      const cur = items[curIdx] || items[0];
      const prevItem = curIdx > 0 ? items[curIdx - 1] : null;
      const nextItem = curIdx < items.length - 1 ? items[curIdx + 1] : null;

      detailEl.innerHTML = `
        <div class="detail-top">
          <div>
            <div class="detail-eyebrow">
              <span class="badge ${toneBadge[cur.tone] || "badge-slate"}">${cur.sectionShort}</span>
              <span class="kbd">${cur.id}</span>
            </div>
            <h1 class="detail-title">${highlight(cur.question, q)}</h1>
          </div>
          <div class="detail-nav-btns">
            <button class="icon-btn" id="prevBtn" type="button" title="上一条 (↑)" ${prevItem ? "" : "disabled"}>
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m18 15-6-6-6 6"/></svg>
            </button>
            <button class="icon-btn" id="nextBtn" type="button" title="下一条 (↓)" ${nextItem ? "" : "disabled"}>
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m6 9 6 6 6-6"/></svg>
            </button>
          </div>
        </div>

        ${cur.secTip ? `<div class="sec-alert internal-only"><strong>专题提醒：</strong>${cur.secTip}</div>` : ""}

        <div class="script-card">
          <div class="script-head">
            <span class="script-label">可直接发送给客户</span>
            <button class="btn-primary-copy" type="button" id="stageCopyBtn">
              <span data-copy-label>复制话术</span>
              <span class="btn-circle">
                <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><rect width="14" height="14" x="8" y="8" rx="2"/><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/></svg>
              </span>
            </button>
          </div>
          <div class="script-body">${highlight(cur.answerHtml, q)}</div>
        </div>

        ${cur.tipHtml ? `
          <div class="tip-panel internal-only">
            <div class="tip-head">客服内部技巧（不要发给客户）</div>
            ${highlight(cur.tipHtml, q)}
          </div>
        ` : ""}

        <div class="detail-foot">
          <span>支持键盘 <span class="kbd">↑</span> <span class="kbd">↓</span> 切换条目 · <span class="kbd">/</span> 快速搜词</span>
          <span>${curIdx + 1} / ${items.length}</span>
        </div>
      `;

      detailEl.querySelector("#stageCopyBtn").addEventListener("click", function () {
        copyText(cur.copyText, this, cur.id + " " + cur.question);
      });

      if (prevItem) {
        detailEl.querySelector("#prevBtn").addEventListener("click", () => {
          state.selectedId = prevItem.id;
          renderListAndDetail();
          const row = document.querySelector(`.q-row[data-qid="${prevItem.id}"]`);
          if (row) row.scrollIntoView({ behavior: "smooth", block: "nearest" });
        });
      }
      if (nextItem) {
        detailEl.querySelector("#nextBtn").addEventListener("click", () => {
          state.selectedId = nextItem.id;
          renderListAndDetail();
          const row = document.querySelector(`.q-row[data-qid="${nextItem.id}"]`);
          if (row) row.scrollIntoView({ behavior: "smooth", block: "nearest" });
        });
      }
    }

    function render() {
      renderCategories();
      renderListAndDetail();
    }

    // Bind controls
    const searchInput = document.getElementById("searchInput");
    const clearBtn = document.getElementById("clearBtn");

    searchInput.addEventListener("input", () => {
      state.query = searchInput.value;
      clearBtn.classList.toggle("visible", state.query.length > 0);
      if (state.activeCat === "__handbook__" && state.query.trim()) {
        state.activeCat = "all";
      }
      render();
    });

    clearBtn.addEventListener("click", () => {
      state.query = "";
      searchInput.value = "";
      clearBtn.classList.remove("visible");
      searchInput.focus();
      render();
    });

    document.getElementById("brandHome").addEventListener("click", e => {
      e.preventDefault();
      state.query = "";
      state.activeCat = "all";
      state.selectedId = DATA.qaItems[0]?.id || null;
      searchInput.value = "";
      clearBtn.classList.remove("visible");
      render();
    });

    const toggleInternal = document.getElementById("toggleInternal");
    toggleInternal.addEventListener("click", () => {
      state.showInternal = !state.showInternal;
      document.body.classList.toggle("hide-internal", !state.showInternal);
      toggleInternal.classList.toggle("active", state.showInternal);
      if (!state.showInternal && state.activeCat === "__handbook__") {
        state.activeCat = "all";
      }
      render();
      showToast(state.showInternal ? "已开启内部技巧视图" : "已隐藏内部技巧（可安心向客户展示）");
    });

    // Keyboard workflow
    document.addEventListener("keydown", e => {
      const inInput = document.activeElement === searchInput;
      if ((e.key === "/" && !inInput) || ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k")) {
        e.preventDefault();
        searchInput.focus();
        searchInput.select();
        return;
      }
      if (e.key === "Escape" && inInput) {
        if (searchInput.value) {
          state.query = "";
          searchInput.value = "";
          clearBtn.classList.remove("visible");
          render();
        } else {
          searchInput.blur();
        }
        return;
      }
      if (!inInput && (e.key === "ArrowDown" || e.key === "ArrowUp") && state.activeCat !== "__handbook__") {
        const items = getFilteredItems();
        if (!items.length) return;
        e.preventDefault();
        const idx = items.findIndex(it => it.id === state.selectedId);
        const nextIdx = e.key === "ArrowDown"
          ? Math.min(items.length - 1, idx + 1)
          : Math.max(0, idx - 1);
        state.selectedId = items[nextIdx].id;
        renderListAndDetail();
        const row = document.querySelector(`.q-row[data-qid="${state.selectedId}"]`);
        if (row) row.scrollIntoView({ behavior: "smooth", block: "nearest" });
      }
    });

    // Init
    document.getElementById("brandStats").textContent = DATA.qaItems.length + " 组全场景话术";
    renderShortcuts();
    renderMustCards();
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

    json_str = json.dumps(data, ensure_ascii=False).replace("</script>", "<\\/script>")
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
