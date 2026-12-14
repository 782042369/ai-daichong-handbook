#!/usr/bin/env python3
"""
将 AI代充客服一问一答手册.md 构建为单文件零依赖 Liquid Glass 液态玻璃客服应答工作台 index.html。
复刻 open-motion/21-liquid-glass-widgets 的核心材质与物理微交互：
- SVG #lg-glass Metaball 粘滞液桥滤镜（搜索胶囊吐热词标签 + 右上角工具菜单液态流下）
- CSS .glass 厚玻璃四层光影（1.25px 白色高光外缘 + 内缘折射压暗 + 远投影 + 1px 接触阴影）
- 真实欠阻尼弹簧曲线（spring 11% 过冲 / soft 5% 过冲）驱动列表与分类滑动高亮块
- 随场景动态染色的环境光晕 (.halo) 与彩色玻璃投影
- 切题瞬间的微沉回弹动效与液态叠卡必发话术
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


def make_preview(text: str, limit: int = 54) -> str:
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
            "color": "#ff3b30" if code == "A" else "#34c759",
            "title": clean_title,
            "subtitle": "新客成交前必发，提前同步质保边界" if code == "A" else "充完随手发出，附网络与防封提醒",
            "copyText": body,
            "preview": make_preview(body, 64),
            "html": render_block_md(body),
        })

    # 2. 切分二级标题（一～八）
    sec_pattern = re.compile(r"^## ([一二三四五六七八九])、([^\n]+)$", re.M)
    sec_matches = list(sec_pattern.finditer(md))

    sections = []
    qa_items = []
    matrix_rows = []
    redblack_rows = []
    shortcut_items = []

    # 每个场景对应的液态玻璃环境光晕主题色（对齐 Demo 04 取色器色板）
    color_map = {
        "一": ("blue", "#0a84ff"),
        "二": ("blue", "#0a84ff"),
        "三": ("green", "#34c759"),
        "四": ("red", "#f0185a"),
        "五": ("amber", "#ff9500"),
        "六": ("purple", "#b04fdc"),
        "七": ("red", "#ff3b30"),
    }

    short_names = {
        "一": "售前咨询",
        "二": "自助充值",
        "三": "ChatGPT",
        "四": "Claude 风控",
        "五": "Gemini",
        "六": "网络与合规",
        "七": "售后与纠纷",
    }

    for idx, sm in enumerate(sec_matches):
        cn_num = sm.group(1)
        sec_title = sm.group(2).strip()
        start = sm.end()
        end = sec_matches[idx + 1].start() if idx + 1 < len(sec_matches) else len(md)
        body = md[start:end].strip()

        if cn_num == "八":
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
        tone, hex_color = color_map.get(cn_num, ("blue", "#0a84ff"))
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
            "tone": tone,
            "accent": hex_color,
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
                "tone": tone,
                "accent": hex_color,
                "question": q_title,
                "preview": make_preview(copy_text, 50),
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
  <title>AI 代充客服应答工作台 · Liquid Glass</title>
  <meta name="description" content="ChatGPT、Claude、Gemini 全场景客服一问一答话术库，Liquid Glass 液态玻璃交互体验。" />
  <link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='18' fill='%230a84ff'/%3E%3Ccircle cx='32' cy='32' r='12' fill='white' fill-opacity='0.92'/%3E%3C/svg%3E" />
  <style>
    :root {
      --ink: #16181d;
      --ink-2: #3c4049;
      --muted: #8a8f99;
      --blue: #0a84ff;
      --red: #ff3b30;
      --green: #34c759;
      --amber: #ff9500;
      --purple: #b04fdc;
      --mist: #efeff3;
      --paper: #ffffff;
      --glass-top: #fcfcfd;
      --glass-bot: #f6f7f9;
      --hl-bg: #e3eefc;
      --accent-rgb: 10, 132, 255;

      --col-left: 208px;
      --col-mid: clamp(310px, 28vw, 408px);
      --grid-gap: 16px;
      --card-r: 24px;
      --wb-height: clamp(540px, calc(100dvh - 108px), 820px);

      --font: "SF Pro Text", "SF Pro Display", -apple-system, BlinkMacSystemFont, "PingFang SC", "Hiragino Sans GB", system-ui, sans-serif;
      --mono: "SF Mono", "JetBrains Mono", ui-monospace, Menlo, Consolas, monospace;
      --ease-out: cubic-bezier(0.22, 1, 0.36, 1);
    }

    * { box-sizing: border-box; }

    html, body {
      margin: 0;
      padding: 0;
      min-height: 100dvh;
      font-family: var(--font);
      color: var(--ink);
      background: var(--mist);
      -webkit-font-smoothing: antialiased;
      letter-spacing: -0.01em;
    }

    /* 复刻 Demo 04 动态染色环境光晕 (.halo) */
    .ambient-halo {
      position: fixed;
      inset: 0;
      pointer-events: none;
      z-index: 0;
      background:
        radial-gradient(46% 42% at 72% 18%, rgba(var(--accent-rgb), 0.14), transparent 72%),
        radial-gradient(38% 36% at 22% 10%, rgba(196, 212, 245, 0.55), transparent 72%);
      transition: background 600ms var(--ease-out);
    }

    /* 复刻 Demo 原版 CSS 液态厚玻璃 (.glass) */
    .lg-glass {
      background: linear-gradient(180deg, var(--glass-top), var(--glass-bot));
      box-shadow:
        inset 0 0 0 1.25px rgba(255, 255, 255, 0.96),
        inset 0 0 7px 1px rgba(132, 141, 160, 0.22),
        0 9px 22px -6px rgba(28, 37, 54, 0.16),
        0 1px 3px rgba(28, 37, 54, 0.07);
    }

    /* SVG Metaball 粘滞层（专用于搜索吐胶囊 + 液态操作菜单） */
    .goo-layer {
      position: absolute;
      inset: 0;
      filter: url(#lg-glass);
      pointer-events: none;
    }

    .goo-blob {
      position: absolute;
      background: #000;
      will-change: left, top, width, height, border-radius;
    }

    .app {
      position: relative;
      z-index: 1;
      max-width: 1380px;
      margin: 0 auto;
      padding: 18px 24px 56px;
    }

    /* ================= 顶部液态玻璃导航栏 ================= */
    .top-bar {
      position: sticky;
      top: 14px;
      z-index: 50;
      display: grid;
      grid-template-columns: var(--col-left) minmax(0, 1fr) var(--col-left);
      align-items: center;
      gap: var(--grid-gap);
      margin-bottom: 18px;
      height: 58px;
    }

    /* 左侧品牌液态胶囊 */
    .brand-pill {
      display: inline-flex;
      align-items: center;
      gap: 11px;
      height: 50px;
      padding: 0 18px 0 10px;
      border-radius: 25px;
      text-decoration: none;
      color: var(--ink);
      justify-self: start;
      transition: transform 220ms var(--ease-out);
    }

    .brand-pill:active { transform: scale(0.97); }

    .app-orb {
      width: 30px;
      height: 30px;
      border-radius: 10px;
      display: grid;
      place-items: center;
      position: relative;
      flex: none;
      background: linear-gradient(135deg, #0a84ff, #5e5ce6);
      box-shadow: 0 3px 8px -2px rgba(10, 132, 255, 0.45);
    }

    .app-orb::after {
      content: "";
      width: 10px;
      height: 10px;
      border-radius: 50%;
      background: #ffffff;
      opacity: 0.94;
    }

    .brand-text {
      display: flex;
      flex-direction: column;
      line-height: 1.18;
    }

    .brand-title {
      font-size: 14px;
      font-weight: 600;
      color: var(--ink);
      white-space: nowrap;
    }

    .brand-sub {
      font-size: 11px;
      font-weight: 500;
      color: var(--muted);
      font-variant-numeric: tabular-nums;
    }

    /* 中间：复刻 Demo 01 液态搜索胶囊（聚焦时拖着真实液桥吐出 3 枚筛选胶囊） */
    .liquid-search-stage {
      position: relative;
      width: 100%;
      max-width: 640px;
      height: 58px;
      margin: 0 auto;
    }

    .search-ui-layer {
      position: absolute;
      inset: 0;
    }

    .search-shell-ui {
      position: absolute;
      display: flex;
      align-items: center;
      gap: 9px;
      padding: 0 14px 0 17px;
      color: #6e7380;
    }

    .search-shell-ui svg {
      width: 18px;
      height: 18px;
      flex: none;
      stroke: currentColor;
      fill: none;
      stroke-width: 2;
      stroke-linecap: round;
      stroke-linejoin: round;
    }

    .search-input {
      width: 100%;
      height: 100%;
      border: 0;
      background: transparent;
      font: 500 14px/1 var(--font);
      color: var(--ink);
      outline: none;
      caret-color: #4a9bff;
    }

    .search-input::placeholder {
      color: #8b909a;
      font-weight: 500;
    }

    .search-clear {
      display: none;
      border: 0;
      width: 22px;
      height: 22px;
      border-radius: 50%;
      background: rgba(22, 24, 29, 0.08);
      color: var(--ink-2);
      font-size: 13px;
      cursor: pointer;
      align-items: center;
      justify-content: center;
      flex: none;
      transition: background 160ms ease, transform 160ms ease;
    }

    .search-clear.visible { display: inline-flex; }
    .search-clear:hover { background: rgba(22, 24, 29, 0.14); }
    .search-clear:active { transform: scale(0.92); }

    .kbd-key {
      font-family: var(--mono);
      font-size: 11px;
      color: var(--muted);
      background: rgba(22, 24, 29, 0.05);
      border-radius: 6px;
      padding: 2px 6px;
      flex: none;
      user-select: none;
    }

    /* 吐出来的液态热词胶囊文字层 */
    .goo-chip-btn {
      position: absolute;
      border: 0;
      background: transparent;
      font: 600 13px/1 var(--font);
      color: var(--ink);
      display: grid;
      place-items: center;
      cursor: pointer;
      white-space: nowrap;
      user-select: none;
      padding: 0;
      transition: color 180ms ease;
    }

    .goo-chip-btn:hover,
    .goo-chip-btn.active { color: var(--blue); }

    /* 右侧：复刻 Demo 02 液态操作菜单按钮（严格贴齐最右侧网格线） */
    .liquid-menu-stage {
      position: relative;
      width: 100%;
      height: 58px;
      justify-self: end;
    }

    .menu-goo-wrap {
      position: absolute;
      top: 0;
      right: 0;
      width: 230px;
      height: 280px;
      pointer-events: none;
    }

    .menu-ui-wrap {
      position: absolute;
      top: 0;
      right: 0;
      width: 230px;
      height: 280px;
      pointer-events: none;
    }

    .menu-trigger-btn {
      position: absolute;
      border: 0;
      background: transparent;
      font: 600 14px/1 var(--font);
      color: var(--ink);
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 7px;
      cursor: pointer;
      pointer-events: auto;
      user-select: none;
      padding: 0;
    }

    .menu-dot {
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background: var(--green);
      box-shadow: 0 0 0 3px rgba(52, 199, 89, 0.2);
      transition: background 220ms ease, box-shadow 220ms ease;
    }

    .menu-trigger-btn.client-safe .menu-dot {
      background: #9aa0aa;
      box-shadow: none;
    }

    .menu-dropdown-ui {
      position: absolute;
      overflow: hidden;
      pointer-events: auto;
    }

    .menu-hl {
      position: absolute;
      left: 7px;
      border-radius: 11px;
      background: var(--hl-bg);
      pointer-events: none;
    }

    .menu-opt {
      position: relative;
      z-index: 1;
      width: 100%;
      height: 38px;
      border: 0;
      background: transparent;
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 0 16px;
      font: 500 13.5px/1 var(--font);
      color: var(--ink);
      cursor: pointer;
      text-align: left;
      transition: color 160ms ease;
    }

    .menu-opt.active { color: var(--blue); font-weight: 600; }

    .menu-opt svg {
      width: 15px;
      height: 15px;
      fill: none;
      stroke: currentColor;
      stroke-width: 2.4;
      stroke-linecap: round;
      stroke-linejoin: round;
    }

    /* ================= 顶部快捷区：与下方三栏共享完全一致的 3 列网格轴线 ================= */
    .top-deck {
      display: grid;
      grid-template-columns: var(--col-left) var(--col-mid) minmax(0, 1fr);
      gap: var(--grid-gap);
      margin-bottom: var(--grid-gap);
      align-items: stretch;
    }

    .deck-card {
      grid-column: 1 / 3;
      border-radius: var(--card-r);
      padding: 16px 20px;
      position: relative;
      overflow: hidden;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
    }

    .deck-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      margin-bottom: 12px;
    }

    .deck-title {
      font-size: 13px;
      font-weight: 600;
      color: var(--ink);
      display: inline-flex;
      align-items: center;
      gap: 8px;
    }

    .deck-title i {
      width: 7px;
      height: 7px;
      border-radius: 50%;
      background: rgb(var(--accent-rgb));
      transition: background 400ms ease;
    }

    .deck-hint {
      font-size: 11.5px;
      color: var(--muted);
    }

    .sc-grid {
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 7px;
    }

    .sc-pill {
      display: inline-flex;
      align-items: center;
      justify-content: flex-start;
      gap: 5px;
      padding: 7px 10px;
      border-radius: 11px;
      border: 0;
      background: rgba(255, 255, 255, 0.85);
      box-shadow:
        inset 0 0 0 1px rgba(255, 255, 255, 0.95),
        0 2px 6px -2px rgba(28, 37, 54, 0.12),
        0 1px 2px rgba(28, 37, 54, 0.05);
      color: var(--ink);
      font: 500 12px/1 var(--font);
      cursor: pointer;
      white-space: nowrap;
      overflow: hidden;
      transition: transform 240ms var(--ease-out), background 180ms ease, color 180ms ease, box-shadow 220ms ease;
    }

    .sc-pill:hover {
      background: #ffffff;
      transform: translateY(-2px);
      box-shadow:
        inset 0 0 0 1px #ffffff,
        0 8px 16px -6px rgba(10, 132, 255, 0.28),
        0 1px 2px rgba(28, 37, 54, 0.06);
    }

    .sc-pill:active { transform: scale(0.94); }

    .sc-cmd {
      font-family: var(--mono);
      font-size: 11.5px;
      font-weight: 600;
      color: var(--blue);
    }

    .sc-pill.press {
      background: #dcebfd;
      color: var(--blue);
    }

    .sc-pill.copied {
      background: #e2f7e8;
      color: #15803d;
    }

    .sc-pill.copied .sc-cmd { color: #15803d; }

    /* 复刻 Demo 03 通知堆叠风：严格对齐第三列，高度与左侧快捷卡严丝合缝平齐 */
    .stack-deck {
      grid-column: 3 / 4;
      display: flex;
      flex-direction: column;
      height: 100%;
    }

    .note-stack {
      display: flex;
      flex-direction: column;
      gap: 12px;
      height: 100%;
    }

    .note-card {
      flex: 1;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      padding: 14px 16px;
      border-radius: 20px;
      cursor: pointer;
      transition: transform 320ms var(--ease-out), box-shadow 280ms var(--ease-out);
    }

    .note-card:hover {
      transform: translateY(-2px) scale(1.008);
      box-shadow:
        inset 0 0 0 1.25px rgba(255, 255, 255, 1),
        inset 0 0 7px 1px rgba(132, 141, 160, 0.24),
        0 14px 28px -8px rgba(28, 37, 54, 0.22),
        0 2px 5px rgba(28, 37, 54, 0.08);
    }

    .note-card:active { transform: scale(0.985); }

    .note-left {
      display: flex;
      align-items: center;
      gap: 12px;
      min-width: 0;
    }

    .note-ico {
      width: 34px;
      height: 34px;
      border-radius: 10px;
      display: grid;
      place-items: center;
      flex: none;
    }

    .note-ico::after {
      content: "";
      width: 11px;
      height: 11px;
      border-radius: 50%;
      background: #ffffff;
      opacity: 0.92;
    }

    .note-txt {
      display: grid;
      gap: 3px;
      min-width: 0;
    }

    .note-title {
      font-size: 14px;
      font-weight: 600;
      color: var(--ink);
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }

    .note-sub {
      font-size: 12px;
      font-weight: 500;
      color: var(--muted);
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }

    .note-actions {
      display: flex;
      align-items: center;
      gap: 6px;
      flex: none;
    }

    .ctl-pill {
      height: 30px;
      padding: 0 12px;
      border-radius: 15px;
      border: 0;
      background: #e3eefc;
      color: var(--blue);
      font: 600 12px/1 var(--font);
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 5px;
      transition: transform 180ms var(--ease-out), background 180ms ease, color 180ms ease;
    }

    .ctl-pill:hover { background: var(--blue); color: #ffffff; }
    .ctl-pill:active { transform: scale(0.94); }
    .ctl-pill.copied { background: var(--green); color: #ffffff; }

    .ctl-sub {
      height: 30px;
      padding: 0 10px;
      border-radius: 15px;
      border: 0;
      background: rgba(22, 24, 29, 0.06);
      color: var(--ink-2);
      font: 500 12px/1 var(--font);
      cursor: pointer;
      transition: background 160ms ease, transform 160ms ease;
    }

    .ctl-sub:hover { background: rgba(22, 24, 29, 0.11); color: var(--ink); }
    .ctl-sub:active { transform: scale(0.94); }

    /* ================= 主三栏液态玻璃工作台（三栏等高齐平、统一圆角） ================= */
    .workbench {
      display: grid;
      grid-template-columns: var(--col-left) var(--col-mid) minmax(0, 1fr);
      gap: var(--grid-gap);
      align-items: stretch;
    }

    /* 左栏：与中右栏严格等高，底部放置内部参考与状态说明 */
    .cat-card {
      position: sticky;
      top: 84px;
      height: var(--wb-height);
      border-radius: var(--card-r);
      padding: 14px 10px;
      display: flex;
      flex-direction: column;
      overflow-y: auto;
    }

    .cat-card::-webkit-scrollbar { width: 4px; }
    .cat-card::-webkit-scrollbar-thumb { background: rgba(28, 37, 54, 0.12); border-radius: 99px; }

    .cat-foot-note {
      margin-top: auto;
      padding: 12px 10px 4px;
      border-top: 1px solid rgba(20, 30, 50, 0.06);
      font-size: 11.5px;
      line-height: 1.55;
      color: var(--muted);
    }

    .cat-foot-note strong {
      display: block;
      color: var(--ink-2);
      font-weight: 600;
      margin-bottom: 2px;
    }

    .cat-group-label {
      font-size: 11px;
      font-weight: 600;
      color: var(--muted);
      padding: 4px 12px 8px;
    }

    .cat-list-wrap {
      position: relative;
    }

    /* 复刻 Demo 01/02 的浅蓝圆角滑动高亮块 */
    .spring-hl {
      position: absolute;
      left: 0;
      right: 0;
      border-radius: 12px;
      background: var(--hl-bg);
      pointer-events: none;
      z-index: 0;
      opacity: 0;
      will-change: transform, height;
    }

    .cat-btn {
      position: relative;
      z-index: 1;
      width: 100%;
      height: 38px;
      border: 0;
      background: transparent;
      border-radius: 12px;
      padding: 0 12px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      font: 500 13.5px/1 var(--font);
      color: var(--ink-2);
      cursor: pointer;
      text-align: left;
      transition: color 180ms ease;
    }

    .cat-btn:hover { color: var(--ink); }
    .cat-btn.active { color: var(--blue); font-weight: 600; }
    .cat-btn.empty { opacity: 0.38; }

    .cat-left {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      min-width: 0;
    }

    .cat-dot {
      width: 7px;
      height: 7px;
      border-radius: 50%;
      flex: none;
    }

    .cat-count {
      font-family: var(--mono);
      font-size: 11px;
      font-variant-numeric: tabular-nums;
      color: var(--muted);
      background: rgba(22, 24, 29, 0.05);
      padding: 2px 7px;
      border-radius: 99px;
      flex: none;
    }

    .cat-btn.active .cat-count {
      background: rgba(10, 132, 255, 0.14);
      color: var(--blue);
    }

    .cat-sep {
      height: 1px;
      background: rgba(20, 30, 50, 0.06);
      margin: 8px 8px;
    }

    /* 中栏：与左右栏严格等高，内部独立滚动 */
    .list-card {
      position: sticky;
      top: 84px;
      height: var(--wb-height);
      border-radius: var(--card-r);
      display: flex;
      flex-direction: column;
      overflow: hidden;
    }

    .list-head {
      padding: 15px 18px 12px;
      border-bottom: 1px solid rgba(20, 30, 50, 0.06);
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex: none;
    }

    .list-head-title {
      font-size: 14px;
      font-weight: 600;
      color: var(--ink);
    }

    .list-head-count {
      font-family: var(--mono);
      font-size: 11.5px;
      color: var(--muted);
      font-variant-numeric: tabular-nums;
    }

    .q-scroll {
      position: relative;
      overflow-y: auto;
      padding: 8px;
    }

    .q-scroll::-webkit-scrollbar { width: 5px; }
    .q-scroll::-webkit-scrollbar-thumb { background: rgba(28, 37, 54, 0.14); border-radius: 99px; }

    .q-list-inner {
      position: relative;
      display: flex;
      flex-direction: column;
      gap: 3px;
    }

    .q-row {
      position: relative;
      z-index: 1;
      border-radius: 14px;
      padding: 11px 13px;
      cursor: pointer;
      display: flex;
      flex-direction: column;
      gap: 4px;
      transition: background 160ms ease;
    }

    .q-row:hover:not(.selected) {
      background: rgba(22, 24, 29, 0.032);
    }

    .q-row-top {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
    }

    .q-meta {
      display: inline-flex;
      align-items: center;
      gap: 7px;
    }

    .q-id {
      font-family: var(--mono);
      font-size: 11px;
      font-weight: 600;
      color: var(--muted);
      font-variant-numeric: tabular-nums;
    }

    .q-row.selected .q-id { color: var(--blue); }

    .q-sec {
      font-size: 11px;
      color: var(--muted);
    }

    .q-copy-mini {
      opacity: 0;
      border: 0;
      background: rgba(255, 255, 255, 0.92);
      box-shadow: 0 2px 6px rgba(28, 37, 54, 0.12);
      color: var(--ink);
      border-radius: 8px;
      padding: 3px 9px;
      font: 600 11px/1.2 var(--font);
      cursor: pointer;
      transition: opacity 160ms ease, background 160ms ease, color 160ms ease, transform 160ms ease;
    }

    .q-row:hover .q-copy-mini,
    .q-row.selected .q-copy-mini { opacity: 1; }

    .q-copy-mini:hover { background: var(--blue); color: #ffffff; }
    .q-copy-mini:active { transform: scale(0.92); }
    .q-copy-mini.copied { opacity: 1; background: var(--green); color: #ffffff; }

    .q-title {
      font-size: 13.5px;
      font-weight: 600;
      color: var(--ink);
      line-height: 1.42;
    }

    .q-preview {
      font-size: 12px;
      color: var(--muted);
      line-height: 1.45;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }

    /* 右栏：与左中栏严格等高，内容独立滚动，底栏稳钉最底边 */
    .detail-card {
      position: sticky;
      top: 84px;
      height: var(--wb-height);
      border-radius: var(--card-r);
      padding: 24px 28px 18px;
      display: flex;
      flex-direction: column;
      overflow: hidden;
      transition: box-shadow 450ms var(--ease-out);
      box-shadow:
        inset 0 0 0 1.25px rgba(255, 255, 255, 0.96),
        inset 0 0 7px 1px rgba(132, 141, 160, 0.22),
        0 14px 34px -8px rgba(var(--accent-rgb), 0.16),
        0 1px 3px rgba(28, 37, 54, 0.07);
    }

    /* 复刻 Demo 04 右上角玻璃染色微光 tint */
    .detail-tint {
      position: absolute;
      inset: 0;
      pointer-events: none;
      background: radial-gradient(120% 85% at 88% 10%, rgba(var(--accent-rgb), 0.08), transparent 58%);
      transition: background 500ms var(--ease-out);
    }

    .detail-inner {
      position: relative;
      z-index: 1;
      display: flex;
      flex-direction: column;
      flex: 1;
      min-height: 0;
      will-change: transform, opacity;
    }

    .detail-scroll {
      flex: 1;
      min-height: 0;
      overflow-y: auto;
      display: flex;
      flex-direction: column;
      gap: 18px;
      padding: 18px 2px 14px 0;
    }

    .detail-scroll::-webkit-scrollbar { width: 5px; }
    .detail-scroll::-webkit-scrollbar-thumb { background: rgba(28, 37, 54, 0.14); border-radius: 99px; }

    .detail-head {
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: 14px;
      padding-bottom: 16px;
      border-bottom: 1px solid rgba(20, 30, 50, 0.06);
      flex: none;
    }

    .detail-badges {
      display: flex;
      align-items: center;
      gap: 8px;
      margin-bottom: 10px;
    }

    .tag-pill {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      font-size: 11.5px;
      font-weight: 600;
      padding: 4px 10px;
      border-radius: 99px;
      background: rgba(var(--accent-rgb), 0.11);
      color: rgb(var(--accent-rgb));
    }

    .tag-pill-muted {
      font-family: var(--mono);
      font-size: 11.5px;
      font-weight: 600;
      padding: 3px 9px;
      border-radius: 99px;
      background: rgba(22, 24, 29, 0.06);
      color: var(--ink-2);
    }

    .detail-title {
      margin: 0;
      font-size: 21px;
      font-weight: 700;
      line-height: 1.32;
      letter-spacing: -0.02em;
      color: var(--ink);
    }

    /* 复刻 Demo 06 圆形按压控制键 (.ctl) */
    .ctl-group {
      display: flex;
      align-items: center;
      gap: 6px;
      flex: none;
    }

    .ctl-btn {
      width: 34px;
      height: 34px;
      border-radius: 50%;
      border: 0;
      background: rgba(22, 24, 29, 0.05);
      color: var(--ink);
      display: grid;
      place-items: center;
      cursor: pointer;
      transition: background 160ms ease, color 160ms ease, transform 160ms var(--ease-out);
    }

    .ctl-btn:hover:not(:disabled) { background: #dcebfd; color: var(--blue); }
    .ctl-btn:active:not(:disabled) { transform: scale(0.9); }
    .ctl-btn:disabled { opacity: 0.3; cursor: not-allowed; }

    /* 话术正文玻璃内框 */
    .script-well {
      background: rgba(255, 255, 255, 0.78);
      border-radius: 20px;
      padding: 22px 24px;
      box-shadow:
        inset 0 0 0 1px rgba(255, 255, 255, 0.95),
        inset 0 1px 6px rgba(28, 37, 54, 0.05);
    }

    .script-bar {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      margin-bottom: 14px;
    }

    .script-bar-label {
      font-size: 12px;
      font-weight: 600;
      color: var(--muted);
    }

    .copy-cta {
      height: 38px;
      padding: 0 8px 0 16px;
      border-radius: 99px;
      border: 0;
      background: var(--blue);
      color: #ffffff;
      font: 600 13px/1 var(--font);
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 10px;
      box-shadow: 0 8px 20px -6px rgba(10, 132, 255, 0.55);
      transition: transform 220ms var(--ease-out), background 200ms ease, box-shadow 220ms ease;
    }

    .copy-cta:hover {
      transform: translateY(-1px);
      box-shadow: 0 12px 24px -6px rgba(10, 132, 255, 0.62);
    }

    .copy-cta:active { transform: scale(0.95); }

    .copy-cta.copied {
      background: var(--green);
      box-shadow: 0 8px 20px -6px rgba(52, 199, 89, 0.55);
    }

    .copy-cta-orb {
      width: 24px;
      height: 24px;
      border-radius: 50%;
      background: rgba(255, 255, 255, 0.22);
      display: grid;
      place-items: center;
    }

    .script-body {
      font-size: 15px;
      line-height: 1.78;
      color: var(--ink);
      max-width: 66ch;
    }

    .script-body p { margin: 0 0 12px; }
    .script-body p:last-child,
    .script-body ul:last-child,
    .script-body ol:last-child { margin-bottom: 0; }
    .script-body ul, .script-body ol { margin: 6px 0 12px; padding-left: 20px; }
    .script-body li { margin-bottom: 6px; }
    .script-body strong { font-weight: 600; color: #0b0c0f; }

    .script-body code {
      font-family: var(--mono);
      font-size: 12.5px;
      background: rgba(22, 24, 29, 0.055);
      padding: 2px 6px;
      border-radius: 6px;
      word-break: break-word;
    }

    .script-body a {
      color: var(--blue);
      text-decoration: none;
      border-bottom: 1px solid rgba(10, 132, 255, 0.3);
      word-break: break-all;
    }

    .script-body a:hover { border-bottom-color: var(--blue); }

    .sec-alert {
      background: rgba(255, 59, 48, 0.08);
      border-radius: 14px;
      padding: 12px 16px;
      font-size: 13px;
      color: #c81e1e;
      line-height: 1.55;
    }

    .tip-well {
      background: rgba(255, 149, 0, 0.09);
      border-radius: 16px;
      padding: 14px 18px;
      font-size: 13.5px;
      color: #7c3f00;
      line-height: 1.65;
    }

    .tip-well-head {
      font-size: 12px;
      font-weight: 700;
      color: #b45309;
      margin-bottom: 6px;
    }

    .tip-well p { margin: 0 0 6px; }
    .tip-well p:last-child, .tip-well ol:last-child, .tip-well ul:last-child { margin-bottom: 0; }
    .tip-well ol, .tip-well ul { margin: 4px 0 0; padding-left: 18px; }

    .detail-foot {
      margin-top: auto;
      padding-top: 14px;
      border-top: 1px solid rgba(20, 30, 50, 0.06);
      display: flex;
      align-items: center;
      justify-content: space-between;
      font-size: 12px;
      color: var(--muted);
    }

    /* 内部心法与定责表格 */
    .hb-stack { display: flex; flex-direction: column; gap: 24px; }
    .hb-h2 { margin: 0 0 4px; font-size: 19px; font-weight: 700; color: var(--ink); }
    .hb-sub { margin: 0 0 14px; font-size: 13px; color: var(--muted); }
    .hb-table-wrap {
      overflow-x: auto;
      border-radius: 16px;
      background: rgba(255, 255, 255, 0.82);
      box-shadow: inset 0 0 0 1px rgba(20, 30, 50, 0.07);
    }
    table { width: 100%; border-collapse: collapse; font-size: 13px; text-align: left; }
    thead th {
      padding: 11px 14px;
      font-size: 11.5px;
      font-weight: 600;
      color: var(--muted);
      background: rgba(239, 239, 243, 0.65);
      border-bottom: 1px solid rgba(20, 30, 50, 0.06);
      white-space: nowrap;
    }
    tbody td {
      padding: 12px 14px;
      border-bottom: 1px solid rgba(20, 30, 50, 0.05);
      vertical-align: top;
      line-height: 1.55;
      color: var(--ink-2);
    }
    tbody tr:last-child td { border-bottom: 0; }
    tbody td strong { color: var(--ink); }
    tbody td code { font-family: var(--mono); font-size: 11.5px; background: rgba(22, 24, 29, 0.06); padding: 1px 5px; border-radius: 5px; }
    .cell-bad { color: #be123c; background: rgba(255, 59, 48, 0.045); }
    .cell-good { color: #15803d; background: rgba(52, 199, 89, 0.055); }
    .st-pill { display: inline-flex; padding: 2px 8px; border-radius: 99px; font-size: 11px; font-weight: 600; white-space: nowrap; }
    .st-pass { background: #e2f7e8; color: #15803d; }
    .st-deny { background: #fee2e2; color: #be123c; }
    .st-check { background: #fef3c7; color: #b45309; }
    .st-neutral { background: rgba(22, 24, 29, 0.07); color: var(--ink-2); }

    mark.hl { background: #fef08a; color: var(--ink); padding: 0 2px; border-radius: 3px; }
    body.hide-internal .internal-only { display: none !important; }

    .empty-state { padding: 54px 20px; text-align: center; color: var(--muted); }
    .empty-state h3 { margin: 0 0 8px; font-size: 16px; color: var(--ink); }

    /* 复刻 Demo 03 模糊浮入/滑出的液态玻璃 Toast */
    .lg-toast {
      position: fixed;
      left: 50%;
      bottom: 24px;
      z-index: 90;
      display: flex;
      align-items: center;
      gap: 10px;
      padding: 11px 18px 11px 13px;
      border-radius: 22px;
      font: 600 13.5px/1.2 var(--font);
      color: var(--ink);
      pointer-events: none;
      opacity: 0;
      filter: blur(6px);
      transform: translate(-50%, 16px) scale(0.94);
      transition: transform 360ms var(--ease-out), opacity 260ms ease, filter 280ms ease;
    }

    .lg-toast.show {
      opacity: 1;
      filter: blur(0px);
      transform: translate(-50%, 0) scale(1);
    }

    .lg-toast-dot {
      width: 22px;
      height: 22px;
      border-radius: 7px;
      background: var(--green);
      display: grid;
      place-items: center;
      color: #ffffff;
    }

    .mobile-cats { display: none; }
    .mobile-inline { display: none; }

    @media (max-width: 1120px) {
      :root { --col-left: 188px; --col-mid: 310px; }
      .top-deck { grid-template-columns: 1fr; }
      .deck-card, .stack-deck { grid-column: auto; }
      .note-stack { flex-direction: row; }
    }

    @media (max-width: 920px) {
      .app { padding: 12px 14px 48px; }
      .top-bar {
        grid-template-columns: auto minmax(0, 1fr) auto;
        gap: 8px;
        top: 8px;
        margin-bottom: 14px;
      }
      .brand-pill { padding: 0 10px; }
      .brand-text { display: none; }
      .liquid-menu-stage { width: 122px; }
      .sc-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      .note-stack { flex-direction: column; }
      .cat-card, .detail-card { display: none; }
      .mobile-cats {
        display: flex;
        overflow-x: auto;
        gap: 7px;
        padding: 2px 0 12px;
        -webkit-overflow-scrolling: touch;
      }
      .mobile-cats::-webkit-scrollbar { display: none; }
      .m-cat-btn {
        flex: none;
        border: 0;
        border-radius: 99px;
        padding: 7px 14px;
        font: 600 12.5px/1 var(--font);
        color: var(--ink-2);
        cursor: pointer;
      }
      .m-cat-btn.active { background: var(--blue); color: #ffffff; box-shadow: 0 6px 14px -4px rgba(10, 132, 255, 0.45); }
      .workbench { grid-template-columns: 1fr; }
      .list-card { position: static; height: auto; max-height: none; }
      .mobile-inline {
        display: block;
        margin-top: 10px;
        padding-top: 10px;
        border-top: 1px solid rgba(20, 30, 50, 0.06);
      }
      .q-row:not(.selected) .mobile-inline { display: none; }
      .q-row.selected .q-preview { display: none; }
    }
  </style>
</head>
<body>
  <!-- 复刻 open-motion 21-liquid-glass-widgets 原版 SVG Metaball 液态玻璃材质滤镜 -->
  <svg width="0" height="0" style="position:absolute" aria-hidden="true" focusable="false">
    <filter id="lg-glass" x="-18%" y="-20%" width="136%" height="150%" color-interpolation-filters="sRGB">
      <feGaussianBlur in="SourceAlpha" stdDeviation="6" result="blur"/>
      <feColorMatrix in="blur" type="matrix" values="0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0 0 0 20 -8" result="shape"/>
      <feFlood flood-color="#f9fafc"/>
      <feComposite in2="shape" operator="in" result="body"/>
      <feGaussianBlur in="shape" stdDeviation="3.5" result="soft"/>
      <feComposite in="shape" in2="soft" operator="arithmetic" k2="1" k3="-1" result="edge"/>
      <feFlood flood-color="#7d879c" flood-opacity="0.5"/>
      <feComposite in2="edge" operator="in" result="shade"/>
      <feMorphology in="shape" operator="erode" radius="1.2" result="core"/>
      <feComposite in="shape" in2="core" operator="out" result="rim"/>
      <feOffset in="shape" dy="8" result="drop"/>
      <feGaussianBlur in="drop" stdDeviation="10" result="dropBlur"/>
      <feFlood flood-color="#1c2536" flood-opacity="0.18"/>
      <feComposite in2="dropBlur" operator="in" result="shadow"/>
      <feOffset in="shape" dy="1" result="near"/>
      <feGaussianBlur in="near" stdDeviation="1.2" result="nearBlur"/>
      <feFlood flood-color="#1c2536" flood-opacity="0.08"/>
      <feComposite in2="nearBlur" operator="in" result="contact"/>
      <feMerge>
        <feMergeNode in="shadow"/>
        <feMergeNode in="contact"/>
        <feMergeNode in="body"/>
        <feMergeNode in="shade"/>
        <feMergeNode in="rim"/>
      </feMerge>
    </filter>
  </svg>

  <div class="ambient-halo" aria-hidden="true"></div>

  <div class="app">
    <!-- 顶部栏：品牌胶囊 + SVG Metaball 液态搜索 + SVG Metaball 液态操作菜单 -->
    <header class="top-bar">
      <a class="brand-pill lg-glass" href="#top" id="brandHome">
        <span class="app-orb" aria-hidden="true"></span>
        <span class="brand-text">
          <span class="brand-title">代充应答工作台</span>
          <span class="brand-sub" id="brandStats">66 组话术</span>
        </span>
      </a>

      <!-- 复刻 Demo 01：聚焦时拖着真实液桥吐出 3 枚常用热词胶囊 -->
      <div class="liquid-search-stage" id="searchStage">
        <div class="goo-layer" id="searchGoo">
          <div class="goo-blob" id="searchPillBlob"></div>
          <div class="goo-blob" id="searchChipBlob0"></div>
          <div class="goo-blob" id="searchChipBlob1"></div>
          <div class="goo-blob" id="searchChipBlob2"></div>
        </div>
        <div class="search-ui-layer">
          <div class="search-shell-ui" id="searchUiBox">
            <svg viewBox="0 0 24 24"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5 20 20"/></svg>
            <input
              id="searchInput"
              class="search-input"
              type="search"
              placeholder="搜索话术、报错词或编号（如 select、负载、分流）"
              autocomplete="off"
            />
            <button id="clearBtn" class="search-clear" type="button" aria-label="清空">×</button>
            <span class="kbd-key">/</span>
          </div>
          <button class="goo-chip-btn" id="searchChipBtn0" type="button" data-hot="负载">负载</button>
          <button class="goo-chip-btn" id="searchChipBtn1" type="button" data-hot="select">select</button>
          <button class="goo-chip-btn" id="searchChipBtn2" type="button" data-hot="分流">分流</button>
        </div>
      </div>

      <!-- 复刻 Demo 02：点击拖着真实液桥流下液态玻璃操作菜单 -->
      <div class="liquid-menu-stage" id="menuStage">
        <div class="menu-goo-wrap goo-layer" id="menuGoo">
          <div class="goo-blob" id="menuBtnBlob"></div>
          <div class="goo-blob" id="menuPanelBlob"></div>
        </div>
        <div class="menu-ui-wrap">
          <button class="menu-trigger-btn" id="menuTriggerBtn" type="button" aria-expanded="false">
            <span class="menu-dot"></span>
            <span id="menuTriggerLabel">工作台</span>
          </button>
          <div class="menu-dropdown-ui" id="menuDropdownUi" style="visibility:hidden;opacity:0">
            <div class="menu-hl" id="menuHl"></div>
            <button class="menu-opt active" type="button" data-menu-act="internal" data-idx="0">
              <span>显示内部技巧</span>
              <svg id="menuCheckInternal" viewBox="0 0 24 24"><path d="M5 12.5l4.5 4.5L19 7"/></svg>
            </button>
            <button class="menu-opt" type="button" data-menu-act="handbook" data-idx="1">
              <span>定责矩阵 &amp; 红黑榜</span>
              <svg viewBox="0 0 24 24"><path d="M9 5l7 7-7 7"/></svg>
            </button>
            <button class="menu-opt" type="button" data-menu-act="copy-a" data-idx="2">
              <span>复制下单须知</span>
              <svg viewBox="0 0 24 24"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>
            </button>
            <button class="menu-opt" type="button" data-menu-act="copy-b" data-idx="3">
              <span>复制结单提醒</span>
              <svg viewBox="0 0 24 24"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>
            </button>
          </div>
        </div>
      </div>
    </header>

    <!-- 顶部快捷操作区：高频短语 + Demo 03 通知风必发叠卡 -->
    <section class="top-deck">
      <div class="deck-card lg-glass">
        <div class="deck-head">
          <span class="deck-title"><i></i>高频快捷短语（单击秒复制）</span>
          <span class="deck-hint">右键跳转到对应话术</span>
        </div>
        <div id="shortcutGrid" class="sc-grid"></div>
      </div>

      <div class="stack-deck">
        <div id="mustStack" class="note-stack"></div>
      </div>
    </section>

    <!-- 移动端横向场景条 -->
    <nav id="mobileCats" class="mobile-cats" aria-label="场景分类"></nav>

    <!-- 三栏液态工作台 -->
    <div class="workbench">
      <!-- 左栏：场景分类（弹簧滑动高亮块） -->
      <aside class="cat-card lg-glass" aria-label="场景分类">
        <div class="cat-group-label">问答场景</div>
        <div class="cat-list-wrap" id="catListWrap">
          <div class="spring-hl" id="catSpringHl"></div>
          <div id="catList"></div>
        </div>
        <div class="cat-sep internal-only"></div>
        <div class="cat-group-label internal-only">内部参考</div>
        <div class="cat-list-wrap internal-only" id="hbNavWrap">
          <button class="cat-btn" id="hbNavBtn" type="button" data-cat="__handbook__">
            <span class="cat-left"><span class="cat-dot" style="background:#ff9500"></span><span>定责 &amp; 红黑榜</span></span>
            <span class="cat-count">2</span>
          </button>
        </div>
        <div class="cat-foot-note">
          <strong>快捷操作提示</strong>
          按 / 唤起液态搜索<br />
          ↑ ↓ 切题 · 右上角切换视图
        </div>
      </aside>

      <!-- 中栏：问题清单（弹簧滑动高亮块 + 悬停快捷复制） -->
      <section class="list-card lg-glass" aria-label="问题清单">
        <div class="list-head">
          <span class="list-head-title" id="listTitle">全部场景</span>
          <span class="list-head-count" id="listCount">66 条</span>
        </div>
        <div class="q-scroll" id="qScroll">
          <div class="q-list-inner" id="qListInner">
            <div class="spring-hl" id="qSpringHl"></div>
            <div id="qRows"></div>
          </div>
        </div>
      </section>

      <!-- 右栏：动态染色液态玻璃详情工作台 -->
      <main class="detail-card lg-glass" id="detailCard" aria-label="话术详情">
        <div class="detail-tint" aria-hidden="true"></div>
        <div class="detail-inner" id="detailInner"></div>
      </main>
    </div>
  </div>

  <!-- 液态玻璃模糊浮入 Toast -->
  <div id="lgToast" class="lg-toast lg-glass" role="status" aria-live="polite">
    <span class="lg-toast-dot">
      <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12.5l4.5 4.5L19 7"/></svg>
    </span>
    <span id="lgToastMsg"></span>
  </div>

  <script>
    const DATA = __MANUAL_DATA_JSON__;

    /* ================= 复刻 motion.js 核心弹簧物理引擎 ================= */
    const Motion = (() => {
      const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
      const lerp = (a, b, t) => a + (b - a) * t;
      const ease = {
        out: t => 1 - Math.pow(1 - t, 3),
        inOut: t => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2),
        // 欠阻尼弹簧：约 11% 过冲（液体吐出/弹回）
        spring: t => (t >= 1 ? 1 : 1 - Math.exp(-6.5 * t) * Math.cos(9.5 * t)),
        // 柔和弹簧：约 5% 过冲（大面积形变与高亮滑块）
        soft: t => (t >= 1 ? 1 : 1 - Math.exp(-7.5 * t) * Math.cos(7.2 * t)),
      };
      const mixRect = (a, b, p) => ({
        x: lerp(a.x, b.x, p),
        y: lerp(a.y, b.y, p),
        w: Math.max(0, lerp(a.w, b.w, p)),
        h: Math.max(0, lerp(a.h, b.h, p)),
        r: Math.max(0, lerp(a.r, b.r, p)),
      });
      const place = (el, r) => {
        const s = el.style;
        s.left = r.x.toFixed(2) + "px";
        s.top = r.y.toFixed(2) + "px";
        s.width = r.w.toFixed(2) + "px";
        s.height = r.h.toFixed(2) + "px";
        if (r.r != null) s.borderRadius = r.r.toFixed(2) + "px";
      };
      const hexToRgb = hex => {
        const n = parseInt(hex.slice(1), 16);
        return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
      };
      return { clamp, lerp, ease, mixRect, place, hexToRgb };
    })();

    const state = {
      activeCat: "all",
      query: "",
      selectedId: DATA.qaItems[0]?.id || null,
      showInternal: true,
      searchExpanded: false,
      menuOpen: false,
      menuHoverIdx: 0,
    };

    const copyMap = new Map();
    DATA.quickCards.forEach(c => copyMap.set(c.id, { text: c.copyText, label: c.title }));
    DATA.qaItems.forEach(q => copyMap.set(q.id, { text: q.copyText, label: q.id + " " + q.question }));

    /* ================= 动态环境光晕染色（Demo 04） ================= */
    function setAccentHex(hex) {
      const [r, g, b] = Motion.hexToRgb(hex || "#0a84ff");
      document.documentElement.style.setProperty("--accent-rgb", `${r}, ${g}, ${b}`);
    }

    /* ================= 液态 Toast（Demo 03 模糊浮入） ================= */
    let toastTimer = null;
    function showToast(msg) {
      const box = document.getElementById("lgToast");
      document.getElementById("lgToastMsg").textContent = msg;
      box.classList.add("show");
      clearTimeout(toastTimer);
      toastTimer = setTimeout(() => box.classList.remove("show"), 1850);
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
          const sp = btn.querySelector("[data-copy-label]");
          if (sp) {
            if (!sp.dataset.orig) sp.dataset.orig = sp.textContent;
            sp.textContent = "已复制";
          }
          clearTimeout(btn._ct);
          btn._ct = setTimeout(() => {
            btn.classList.remove("copied");
            if (sp && sp.dataset.orig) sp.textContent = sp.dataset.orig;
          }, 1400);
        }
        showToast("已复制：" + label);
      } catch (e) {
        showToast("复制失败，请手动选中复制");
      }
    }

    /* ================= Demo 01 液态搜索胶囊（真实 SVG Metaball 液桥） ================= */
    const LiquidSearch = (() => {
      const stage = document.getElementById("searchStage");
      const pillBlob = document.getElementById("searchPillBlob");
      const uiBox = document.getElementById("searchUiBox");
      const chipBlobs = [0, 1, 2].map(i => document.getElementById("searchChipBlob" + i));
      const chipBtns = [0, 1, 2].map(i => document.getElementById("searchChipBtn" + i));

      let pCur = 0; // 0 = 完整大搜索胶囊, 1 = 吐出 3 枚液态热词胶囊
      let pTarget = 0;
      let animStart = 0;
      let animFrom = 0;
      let rafId = null;
      const DUR = 560;

      function getLayout() {
        const W = stage.clientWidth || 560;
        const compact = W < 440;
        const chipW = 58;
        const chipGap = 10;
        const chipsTotal = compact ? 0 : (chipW * 3 + chipGap * 2 + 12);
        const closedW = W;
        const openW = Math.max(220, W - chipsTotal);
        return {
          compact,
          CLOSED: { x: 0, y: 4, w: closedW, h: 50, r: 25 },
          OPEN: { x: 0, y: 4, w: openW, h: 50, r: 25 },
          CHIPS: [0, 1, 2].map(i => ({
            x: openW + 12 + i * (chipW + chipGap),
            y: 7,
            w: chipW,
            h: 44,
            r: 22,
          })),
        };
      }

      function paint(progress, opening) {
        const L = getLayout();
        if (L.compact) {
          Motion.place(pillBlob, L.CLOSED);
          Motion.place(uiBox, L.CLOSED);
          chipBlobs.forEach((b, i) => {
            Motion.place(b, { x: L.CLOSED.w - 48, y: 9, w: 40, h: 40, r: 20 });
            chipBtns[i].style.opacity = 0;
            chipBtns[i].style.pointerEvents = "none";
          });
          return;
        }

        const pr = Motion.mixRect(L.CLOSED, L.OPEN, Motion.ease.soft(progress));
        Motion.place(pillBlob, pr);
        Motion.place(uiBox, pr);

        let prev = pr;
        chipBlobs.forEach((blob, i) => {
          const btn = chipBtns[i];
          let r, op;
          if (opening) {
            const delay = i * 0.14;
            const localT = Motion.clamp((progress - delay) / (1 - delay * 0.85));
            const a = Motion.ease.spring(localT);
            const start = { x: prev.x + prev.w - 44, y: 7, w: 44, h: 44, r: 22 };
            r = Motion.mixRect(start, L.CHIPS[i], a);
            op = Motion.clamp((a - 0.42) / 0.45);
          } else {
            const delay = (2 - i) * 0.08;
            const localT = Motion.clamp((1 - progress - delay) / (1 - delay));
            const b = Motion.ease.inOut(localT);
            const end = { x: pr.x + pr.w - 46, y: 9, w: 40, h: 40, r: 20 };
            r = Motion.mixRect(L.CHIPS[i], end, b);
            op = 1 - Motion.clamp(b * 2.6);
          }
          Motion.place(blob, r);
          Motion.place(btn, r);
          btn.style.opacity = op.toFixed(3);
          btn.style.pointerEvents = op > 0.5 ? "auto" : "none";
          prev = r;
        });
      }

      function setOpen(open) {
        const next = open ? 1 : 0;
        if (next === pTarget && !rafId) {
          paint(pCur, open);
          return;
        }
        pTarget = next;
        animFrom = pCur;
        animStart = performance.now();
        if (rafId) cancelAnimationFrame(rafId);

        const tick = now => {
          const raw = Motion.clamp((now - animStart) / DUR);
          pCur = Motion.lerp(animFrom, pTarget, raw);
          paint(pCur, pTarget === 1);
          if (raw < 1) {
            rafId = requestAnimationFrame(tick);
          } else {
            pCur = pTarget;
            paint(pCur, pTarget === 1);
            rafId = null;
          }
        };
        rafId = requestAnimationFrame(tick);
      }

      addEventListener("resize", () => paint(pCur, pTarget === 1));
      paint(0, false);

      return { setOpen };
    })();

    /* ================= Demo 02 液态操作菜单（真实 SVG Metaball 液桥流下） ================= */
    const LiquidMenu = (() => {
      const btnBlob = document.getElementById("menuBtnBlob");
      const panelBlob = document.getElementById("menuPanelBlob");
      const triggerBtn = document.getElementById("menuTriggerBtn");
      const dropdownUi = document.getElementById("menuDropdownUi");
      const menuHl = document.getElementById("menuHl");
      const opts = [...dropdownUi.querySelectorAll(".menu-opt")];

      const BTN = { x: 108, y: 4, w: 122, h: 50, r: 25 };
      const BTN_OPEN = { x: 108, y: 4, w: 122, h: 46, r: 23 };
      const PANEL = { x: 36, y: 62, w: 194, h: 168, r: 22 };
      const INSIDE = { x: 120, y: 10, w: 98, h: 36, r: 18 };

      let pCur = 0;
      let pTarget = 0;
      let animFrom = 0;
      let animStart = 0;
      let rafId = null;
      const DUR = 460;

      // 菜单内滑块弹簧动画
      let hlY = 8;
      let hlTarget = 8;
      let hlRaf = null;
      function moveMenuHl(idx) {
        hlTarget = 8 + idx * 38;
        const from = hlY;
        const t0 = performance.now();
        if (hlRaf) cancelAnimationFrame(hlRaf);
        const step = now => {
          const k = Motion.clamp((now - t0) / 280);
          hlY = Motion.lerp(from, hlTarget, Motion.ease.soft(k));
          Motion.place(menuHl, { x: 7, y: hlY, w: PANEL.w - 14, h: 38, r: 11 });
          if (k < 1) hlRaf = requestAnimationFrame(step);
          else hlRaf = null;
        };
        hlRaf = requestAnimationFrame(step);
      }

      function paint(progress, opening) {
        const b = Motion.mixRect(BTN, BTN_OPEN, Motion.ease.soft(progress));
        const mEase = opening ? Motion.ease.soft(progress) : Motion.ease.inOut(progress);
        const m = Motion.mixRect(INSIDE, PANEL, mEase);
        Motion.place(btnBlob, b);
        Motion.place(triggerBtn, b);
        Motion.place(panelBlob, m);
        Motion.place(dropdownUi, m);

        const op = opening
          ? Motion.clamp((progress - 0.35) / 0.45)
          : Motion.clamp((progress - 0.5) / 0.45);
        dropdownUi.style.opacity = op.toFixed(3);
        dropdownUi.style.visibility = op <= 0.01 ? "hidden" : "visible";
      }

      function setOpen(open) {
        state.menuOpen = open;
        triggerBtn.setAttribute("aria-expanded", String(open));
        pTarget = open ? 1 : 0;
        animFrom = pCur;
        animStart = performance.now();
        if (rafId) cancelAnimationFrame(rafId);

        const tick = now => {
          const raw = Motion.clamp((now - animStart) / DUR);
          pCur = Motion.lerp(animFrom, pTarget, raw);
          paint(pCur, pTarget === 1);
          if (raw < 1) rafId = requestAnimationFrame(tick);
          else {
            pCur = pTarget;
            paint(pCur, pTarget === 1);
            rafId = null;
          }
        };
        rafId = requestAnimationFrame(tick);
      }

      opts.forEach((opt, i) => {
        opt.style.position = "absolute";
        opt.style.top = (8 + i * 38) + "px";
        opt.style.left = "0";
        opt.addEventListener("mouseenter", () => moveMenuHl(i));
      });
      Motion.place(menuHl, { x: 7, y: 8, w: PANEL.w - 14, h: 38, r: 11 });
      paint(0, false);

      triggerBtn.addEventListener("click", e => {
        e.stopPropagation();
        setOpen(!state.menuOpen);
      });

      document.addEventListener("click", e => {
        if (state.menuOpen && !e.target.closest("#menuStage")) setOpen(false);
      });

      return { setOpen };
    })();

    /* ================= 弹簧滑动高亮块工厂（用于左栏分类 & 中栏问题列表） ================= */
    function createSpringHighlight(hlEl) {
      let curTop = 0, curH = 38, curOp = 0;
      let rafId = null;
      return function moveTo(targetEl, immediate = false) {
        if (!targetEl) {
          hlEl.style.opacity = "0";
          curOp = 0;
          return;
        }
        const toTop = targetEl.offsetTop;
        const toH = targetEl.offsetHeight;
        if (immediate || curOp === 0) {
          curTop = toTop;
          curH = toH;
          curOp = 1;
          hlEl.style.opacity = "1";
          hlEl.style.transform = `translateY(${curTop}px)`;
          hlEl.style.height = curH + "px";
          return;
        }
        const fromTop = curTop;
        const fromH = curH;
        const t0 = performance.now();
        if (rafId) cancelAnimationFrame(rafId);
        const step = now => {
          const k = Motion.clamp((now - t0) / 340);
          const p = Motion.ease.soft(k);
          curTop = Motion.lerp(fromTop, toTop, p);
          curH = Motion.lerp(fromH, toH, p);
          hlEl.style.opacity = "1";
          hlEl.style.transform = `translateY(${curTop.toFixed(2)}px)`;
          hlEl.style.height = curH.toFixed(2) + "px";
          if (k < 1) rafId = requestAnimationFrame(step);
          else rafId = null;
        };
        rafId = requestAnimationFrame(step);
      };
    }

    const moveCatHl = createSpringHighlight(document.getElementById("catSpringHl"));
    const moveQListHl = createSpringHighlight(document.getElementById("qSpringHl"));

    /* ================= 切题高斯微沉回弹动效（Demo 06 切歌同款） ================= */
    let bumpRaf = null;
    function playDetailBump() {
      const inner = document.getElementById("detailInner");
      const t0 = performance.now();
      if (bumpRaf) cancelAnimationFrame(bumpRaf);
      const step = now => {
        const dt = (now - t0) / 1000;
        const bump = Math.exp(-Math.pow((dt - 0.04) / 0.09, 2));
        inner.style.transform = `translateY(${(4 * bump).toFixed(2)}px) scale(${(1 - 0.016 * bump).toFixed(4)})`;
        inner.style.opacity = (1 - 0.25 * bump).toFixed(3);
        if (dt < 0.34) {
          bumpRaf = requestAnimationFrame(step);
        } else {
          inner.style.transform = "";
          inner.style.opacity = "1";
          bumpRaf = null;
        }
      };
      bumpRaf = requestAnimationFrame(step);
    }

    /* ================= 数据检索与渲染 ================= */
    function escapeRegex(s) { return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"); }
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
      return query.trim().toLowerCase().split(/\s+/).filter(Boolean).every(t => item.searchIndex.includes(t));
    }
    function getFilteredItems() {
      const matched = DATA.qaItems.filter(it => matches(it, state.query));
      if (state.activeCat === "all" || state.activeCat === "__handbook__") return matched;
      return matched.filter(it => it.sectionId === state.activeCat);
    }

    function renderShortcuts() {
      const grid = document.getElementById("shortcutGrid");
      grid.innerHTML = DATA.shortcuts.map(s => `
        <button class="sc-pill" type="button" data-target="${s.target || ""}" title="单击复制 · 右键看详情：${s.detail.replace(/"/g, "&quot;")}">
          <span class="sc-cmd">${s.cmd}</span>
          <span>${s.desc}</span>
        </button>
      `).join("");

      grid.querySelectorAll(".sc-pill").forEach(btn => {
        btn.addEventListener("click", () => {
          const id = btn.dataset.target;
          const entry = copyMap.get(id);
          if (entry) copyText(entry.text, btn, btn.querySelector(".sc-cmd").textContent);
        });
        btn.addEventListener("contextmenu", e => {
          e.preventDefault();
          if (btn.dataset.target) jumpToItem(btn.dataset.target);
        });
      });
    }

    function renderMustStack() {
      const wrap = document.getElementById("mustStack");
      wrap.innerHTML = DATA.quickCards.map(c => `
        <div class="note-card lg-glass" data-card-row="${c.id}">
          <div class="note-left">
            <span class="note-ico" style="background:${c.color}"></span>
            <span class="note-txt">
              <span class="note-title">${c.title}</span>
              <span class="note-sub">${c.subtitle}</span>
            </span>
          </div>
          <div class="note-actions">
            <button class="ctl-pill" type="button" data-card-copy="${c.id}">
              <span data-copy-label>复制</span>
            </button>
            <button class="ctl-sub" type="button" data-card-view="${c.id}">全文</button>
          </div>
        </div>
      `).join("");

      wrap.querySelectorAll("[data-card-copy]").forEach(btn => {
        btn.addEventListener("click", e => {
          e.stopPropagation();
          const entry = copyMap.get(btn.dataset.cardCopy);
          if (entry) copyText(entry.text, btn, entry.label);
        });
      });

      wrap.querySelectorAll("[data-card-view], [data-card-row]").forEach(el => {
        el.addEventListener("click", e => {
          if (e.target.closest("[data-card-copy]")) return;
          const id = el.dataset.cardView || el.dataset.cardRow;
          state.selectedId = id;
          if (state.activeCat === "__handbook__") state.activeCat = "all";
          render(true);
        });
      });
    }

    function jumpToItem(id) {
      state.query = "";
      document.getElementById("searchInput").value = "";
      document.getElementById("clearBtn").classList.remove("visible");
      state.activeCat = "all";
      state.selectedId = id;
      render(true);
      const row = document.querySelector(`.q-row[data-qid="${id}"]`);
      if (row) row.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }

    function renderCategories() {
      const allMatched = DATA.qaItems.filter(it => matches(it, state.query));
      const counts = {};
      DATA.sections.forEach(s => { counts[s.id] = 0; });
      allMatched.forEach(it => { counts[it.sectionId]++; });

      const items = [
        { id: "all", label: "全部场景", count: allMatched.length, accent: "#0a84ff" },
        ...DATA.sections.map(s => ({ id: s.id, label: s.shortName, count: counts[s.id] || 0, accent: s.accent }))
      ];

      const catList = document.getElementById("catList");
      catList.innerHTML = items.map(it => `
        <button class="cat-btn ${state.activeCat === it.id ? "active" : ""} ${it.count === 0 && it.id !== "all" ? "empty" : ""}" type="button" data-cat="${it.id}">
          <span class="cat-left"><span class="cat-dot" style="background:${it.accent}"></span><span>${it.label}</span></span>
          <span class="cat-count">${it.count}</span>
        </button>
      `).join("");

      const hbBtn = document.getElementById("hbNavBtn");
      hbBtn.classList.toggle("active", state.activeCat === "__handbook__");
      hbBtn.style.background = state.activeCat === "__handbook__" ? "var(--hl-bg)" : "";

      const mobileItems = [
        ...items,
        ...(state.showInternal ? [{ id: "__handbook__", label: "定责 & 红黑榜", count: 2 }] : [])
      ];
      document.getElementById("mobileCats").innerHTML = mobileItems.map(it => `
        <button class="m-cat-btn lg-glass ${state.activeCat === it.id ? "active" : ""}" type="button" data-cat="${it.id}">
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
          render(true);
        });
      });

      const activeBtn = catList.querySelector(".cat-btn.active");
      moveCatHl(activeBtn);
    }

    function renderHandbookHTML() {
      const stCls = { pass: "st-pass", deny: "st-deny", check: "st-check", neutral: "st-neutral" };
      return `
        <div class="hb-stack">
          <div id="hb-matrix">
            <h2 class="hb-h2">一眼定责矩阵</h2>
            <p class="hb-sub">遇到售后先判归属类别，不乱背锅也不错拒。</p>
            <div class="hb-table-wrap">
              <table>
                <thead><tr><th>客户反馈现象</th><th>常见真实原因</th><th>质保界定</th><th>标准动作</th></tr></thead>
                <tbody>
                  ${DATA.matrixRows.map(r => `
                    <tr>
                      <td><strong>${r.symptom}</strong></td>
                      <td>${r.cause}</td>
                      <td><span class="st-pill ${stCls[r.statusType] || 'st-neutral'}">${r.statusLabel}</span></td>
                      <td>${r.action}</td>
                    </tr>
                  `).join("")}
                </tbody>
              </table>
            </div>
          </div>
          <div id="hb-redblack">
            <h2 class="hb-h2">客服沟通红黑榜</h2>
            <p class="hb-sub">避开高危踩雷表达，统一按推荐口径沟通。</p>
            <div class="hb-table-wrap">
              <table>
                <thead><tr><th>绝对不要说</th><th>推荐改成这样说</th><th>原因</th></tr></thead>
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

    function renderListAndDetail(shouldBump = false) {
      const rowsEl = document.getElementById("qRows");
      const detailEl = document.getElementById("detailInner");
      const listTitle = document.getElementById("listTitle");
      const listCount = document.getElementById("listCount");
      const q = state.query.trim();

      if (state.activeCat === "__handbook__") {
        setAccentHex("#ff9500");
        listTitle.textContent = "内部心法";
        listCount.textContent = "2 项";
        rowsEl.innerHTML = `
          <div class="q-row selected" data-hb="hb-matrix">
            <div class="q-row-top"><span class="q-id">01</span><span class="q-sec">售后判定</span></div>
            <div class="q-title">一眼定责矩阵</div>
            <div class="q-preview">掉订阅、封号、主动退款资金到账与网络问题定责</div>
          </div>
          <div class="q-row" data-hb="hb-redblack">
            <div class="q-row-top"><span class="q-id">02</span><span class="q-sec">话术规范</span></div>
            <div class="q-title">客服沟通红黑榜</div>
            <div class="q-preview">严禁承诺绝不封号、严禁收账号密码与甩锅语气</div>
          </div>
          <div class="mobile-inline">${renderHandbookHTML()}</div>
        `;
        detailEl.innerHTML = `<div class="detail-scroll" style="padding-top:2px">${renderHandbookHTML()}</div>`;
        moveQListHl(rowsEl.querySelector(".q-row.selected"), true);
        rowsEl.querySelectorAll("[data-hb]").forEach(row => {
          row.addEventListener("click", () => {
            rowsEl.querySelectorAll("[data-hb]").forEach(r => r.classList.remove("selected"));
            row.classList.add("selected");
            moveQListHl(row);
            const t = document.getElementById(row.dataset.hb);
            if (t) t.scrollIntoView({ behavior: "smooth", block: "start" });
          });
        });
        if (shouldBump) playDetailBump();
        return;
      }

      const items = getFilteredItems();
      const secObj = DATA.sections.find(s => s.id === state.activeCat);
      listTitle.textContent = secObj ? secObj.shortName : (q ? "搜索结果" : "全部场景");
      listCount.textContent = items.length + " 条";

      const isQuickCard = DATA.quickCards.some(c => c.id === state.selectedId);
      if (!isQuickCard && items.length && !items.some(it => it.id === state.selectedId)) {
        state.selectedId = items[0].id;
      }

      if (!items.length) {
        moveQListHl(null);
        rowsEl.innerHTML = `
          <div class="empty-state">
            <h3>没找到匹配的话术</h3>
            <p>换个更短的词试试：负载、select、分流、远程、家庭组、对公、自退</p>
            <button class="ctl-pill" id="resetEmpty" type="button">查看全部话术</button>
          </div>
        `;
        rowsEl.querySelector("#resetEmpty").addEventListener("click", resetFilters);
        detailEl.innerHTML = `<div class="empty-state" style="margin:auto"><h3>暂无选中话术</h3><p>清空搜索关键词即可回到全部 ${DATA.qaItems.length} 组问答。</p></div>`;
        return;
      }

      rowsEl.innerHTML = items.map(it => {
        const sel = it.id === state.selectedId;
        return `
          <div class="q-row ${sel ? "selected" : ""}" data-qid="${it.id}" role="button" tabindex="0">
            <div class="q-row-top">
              <span class="q-meta">
                <span class="q-id">${it.id}</span>
                <span class="q-sec">${it.sectionShort}</span>
              </span>
              <button class="q-copy-mini" type="button" data-qcopy="${it.id}"><span data-copy-label>复制</span></button>
            </div>
            <div class="q-title">${highlight(it.question, q)}</div>
            <div class="q-preview">${highlight(it.preview, q)}</div>
            <div class="mobile-inline">
              <div class="script-well" style="padding:14px 16px;margin-bottom:10px">
                <div class="script-body" style="font-size:14px">${highlight(it.answerHtml, q)}</div>
              </div>
              ${it.tipHtml ? `<div class="tip-well internal-only" style="margin-bottom:10px"><div class="tip-well-head">内部技巧</div>${it.tipHtml}</div>` : ""}
              <button class="copy-cta" style="width:100%;justify-content:center" type="button" data-qcopy="${it.id}"><span data-copy-label>一键复制发给客户</span></button>
            </div>
          </div>
        `;
      }).join("");

      rowsEl.querySelectorAll(".q-row").forEach(row => {
        row.addEventListener("click", e => {
          if (e.target.closest("[data-qcopy]")) return;
          if (state.selectedId === row.dataset.qid) return;
          state.selectedId = row.dataset.qid;
          rowsEl.querySelectorAll(".q-row").forEach(r => r.classList.toggle("selected", r.dataset.qid === state.selectedId));
          moveQListHl(row);
          renderDetailOnly(items, true);
        });
      });

      rowsEl.querySelectorAll("[data-qcopy]").forEach(btn => {
        btn.addEventListener("click", e => {
          e.stopPropagation();
          const entry = copyMap.get(btn.dataset.qcopy);
          if (entry) copyText(entry.text, btn, entry.label);
        });
      });

      const selRow = rowsEl.querySelector(".q-row.selected");
      moveQListHl(selRow, !shouldBump);
      renderDetailOnly(items, shouldBump);
    }

    function renderDetailOnly(items, shouldBump) {
      const detailEl = document.getElementById("detailInner");
      const q = state.query.trim();
      const quickCard = DATA.quickCards.find(c => c.id === state.selectedId);

      if (quickCard) {
        setAccentHex(quickCard.color);
        detailEl.innerHTML = `
          <div class="detail-head">
            <div>
              <div class="detail-badges">
                <span class="tag-pill">${quickCard.badge}</span>
                <span class="tag-pill-muted">${quickCard.code}</span>
              </div>
              <h1 class="detail-title">${quickCard.title}</h1>
            </div>
          </div>
          <div class="detail-scroll">
            <div class="script-well">
              <div class="script-bar">
                <span class="script-bar-label">直接发送给客户的完整文案</span>
                <button class="copy-cta" id="stageCopy" type="button">
                  <span data-copy-label>一键复制话术</span>
                  <span class="copy-cta-orb"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg></span>
                </button>
              </div>
              <div class="script-body">${quickCard.html}</div>
            </div>
          </div>
          <div class="detail-foot">
            <span>建议在微信 / 企微存为快捷短语 ${quickCard.code}</span>
            <span>自动复制为干净纯文本</span>
          </div>
        `;
        detailEl.querySelector("#stageCopy").addEventListener("click", function () {
          copyText(quickCard.copyText, this, quickCard.title);
        });
        if (shouldBump) playDetailBump();
        return;
      }

      const curIdx = items.findIndex(it => it.id === state.selectedId);
      const cur = items[curIdx] || items[0];
      const prev = curIdx > 0 ? items[curIdx - 1] : null;
      const next = curIdx < items.length - 1 ? items[curIdx + 1] : null;
      setAccentHex(cur.accent);

      detailEl.innerHTML = `
        <div class="detail-head">
          <div>
            <div class="detail-badges">
              <span class="tag-pill">${cur.sectionShort}</span>
              <span class="tag-pill-muted">${cur.id}</span>
            </div>
            <h1 class="detail-title">${highlight(cur.question, q)}</h1>
          </div>
          <div class="ctl-group">
            <button class="ctl-btn" id="prevBtn" type="button" title="上一条 (↑)" ${prev ? "" : "disabled"}>
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="m18 15-6-6-6 6"/></svg>
            </button>
            <button class="ctl-btn" id="nextBtn" type="button" title="下一条 (↓)" ${next ? "" : "disabled"}>
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="m6 9 6 6 6-6"/></svg>
            </button>
          </div>
        </div>

        <div class="detail-scroll">
          ${cur.secTip ? `<div class="sec-alert internal-only"><strong>专题提醒：</strong>${cur.secTip}</div>` : ""}

          <div class="script-well">
            <div class="script-bar">
              <span class="script-bar-label">可直接发送给客户</span>
              <button class="copy-cta" id="stageCopy" type="button">
                <span data-copy-label>复制话术</span>
                <span class="copy-cta-orb"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg></span>
              </button>
            </div>
            <div class="script-body">${highlight(cur.answerHtml, q)}</div>
          </div>

          ${cur.tipHtml ? `<div class="tip-well internal-only"><div class="tip-well-head">客服内部技巧（不要发给客户）</div>${highlight(cur.tipHtml, q)}</div>` : ""}
        </div>

        <div class="detail-foot">
          <span>键盘 ↑ ↓ 切题 · / 唤起液态搜索</span>
          <span>${curIdx + 1} / ${items.length}</span>
        </div>
      `;

      detailEl.querySelector("#stageCopy").addEventListener("click", function () {
        copyText(cur.copyText, this, cur.id + " " + cur.question);
      });
      if (prev) detailEl.querySelector("#prevBtn").addEventListener("click", () => selectById(prev.id));
      if (next) detailEl.querySelector("#nextBtn").addEventListener("click", () => selectById(next.id));
      if (shouldBump) playDetailBump();
    }

    function selectById(id) {
      state.selectedId = id;
      const items = getFilteredItems();
      const rowsEl = document.getElementById("qRows");
      rowsEl.querySelectorAll(".q-row").forEach(r => r.classList.toggle("selected", r.dataset.qid === id));
      const row = rowsEl.querySelector(`.q-row[data-qid="${id}"]`);
      if (row) {
        moveQListHl(row);
        row.scrollIntoView({ behavior: "smooth", block: "nearest" });
      }
      renderDetailOnly(items, true);
    }

    function resetFilters() {
      state.query = "";
      state.activeCat = "all";
      state.selectedId = DATA.qaItems[0]?.id || null;
      document.getElementById("searchInput").value = "";
      document.getElementById("clearBtn").classList.remove("visible");
      LiquidSearch.setOpen(false);
      render(true);
    }

    function render(shouldBump = false) {
      renderCategories();
      renderListAndDetail(shouldBump);
    }

    /* ================= 交互事件绑定 ================= */
    const searchInput = document.getElementById("searchInput");
    const clearBtn = document.getElementById("clearBtn");

    searchInput.addEventListener("focus", () => LiquidSearch.setOpen(true));
    document.addEventListener("click", e => {
      if (!e.target.closest("#searchStage") && !searchInput.value.trim()) {
        LiquidSearch.setOpen(false);
      }
    });

    searchInput.addEventListener("input", () => {
      state.query = searchInput.value;
      clearBtn.classList.toggle("visible", state.query.length > 0);
      if (state.activeCat === "__handbook__" && state.query.trim()) state.activeCat = "all";
      render(false);
    });

    clearBtn.addEventListener("click", () => {
      state.query = "";
      searchInput.value = "";
      clearBtn.classList.remove("visible");
      searchInput.focus();
      render(false);
    });

    // 吐出来的 3 枚液态热词胶囊点击直接搜词
    document.querySelectorAll(".goo-chip-btn").forEach(btn => {
      btn.addEventListener("click", () => {
        const hot = btn.dataset.hot;
        searchInput.value = hot;
        state.query = hot;
        clearBtn.classList.add("visible");
        if (state.activeCat === "__handbook__") state.activeCat = "all";
        document.querySelectorAll(".goo-chip-btn").forEach(b => b.classList.toggle("active", b === btn));
        render(true);
      });
    });

    // 液态操作菜单选项
    document.querySelectorAll("[data-menu-act]").forEach(btn => {
      btn.addEventListener("click", () => {
        const act = btn.dataset.menuAct;
        if (act === "internal") {
          state.showInternal = !state.showInternal;
          document.body.classList.toggle("hide-internal", !state.showInternal);
          document.getElementById("menuCheckInternal").style.opacity = state.showInternal ? "1" : "0.15";
          document.getElementById("menuTriggerBtn").classList.toggle("client-safe", !state.showInternal);
          btn.classList.toggle("active", state.showInternal);
          if (!state.showInternal && state.activeCat === "__handbook__") state.activeCat = "all";
          render(false);
          showToast(state.showInternal ? "已开启内部技巧视图" : "已隐藏内部技巧（对外展示安全）");
        } else if (act === "handbook") {
          if (!state.showInternal) {
            state.showInternal = true;
            document.body.classList.remove("hide-internal");
            document.getElementById("menuCheckInternal").style.opacity = "1";
            document.getElementById("menuTriggerBtn").classList.remove("client-safe");
          }
          state.activeCat = "__handbook__";
          render(true);
        } else if (act === "copy-a") {
          const e = copyMap.get("card-a");
          if (e) copyText(e.text, null, e.label);
        } else if (act === "copy-b") {
          const e = copyMap.get("card-b");
          if (e) copyText(e.text, null, e.label);
        }
        LiquidMenu.setOpen(false);
      });
    });

    document.getElementById("brandHome").addEventListener("click", e => {
      e.preventDefault();
      resetFilters();
    });

    document.addEventListener("keydown", e => {
      const inInput = document.activeElement === searchInput;
      if ((e.key === "/" && !inInput) || ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k")) {
        e.preventDefault();
        searchInput.focus();
        searchInput.select();
        LiquidSearch.setOpen(true);
        return;
      }
      if (e.key === "Escape") {
        if (state.menuOpen) LiquidMenu.setOpen(false);
        if (inInput) {
          if (searchInput.value) {
            state.query = "";
            searchInput.value = "";
            clearBtn.classList.remove("visible");
            render(false);
          } else {
            searchInput.blur();
            LiquidSearch.setOpen(false);
          }
        }
        return;
      }
      if (!inInput && (e.key === "ArrowDown" || e.key === "ArrowUp") && state.activeCat !== "__handbook__") {
        const items = getFilteredItems();
        if (!items.length) return;
        e.preventDefault();
        const idx = items.findIndex(it => it.id === state.selectedId);
        const nextIdx = e.key === "ArrowDown" ? Math.min(items.length - 1, idx + 1) : Math.max(0, idx - 1);
        selectById(items[nextIdx].id);
      }
    });

    // Init
    document.getElementById("brandStats").textContent = DATA.qaItems.length + " 组话术";
    renderShortcuts();
    renderMustStack();
    render(false);
  </script>
</body>
</html>
"""


def main():
    md = MD_PATH.read_text(encoding="utf-8")
    data = parse_markdown(md)
    assert len(data["quickCards"]) == 2, f"Expected 2 quickCards, got {len(data['quickCards'])}"
    assert len(data["sections"]) == 7, f"Expected 7 sections, got {len(data['sections'])}"
    assert len(data["qaItems"]) >= 60, f"Expected >=60 qaItems, got {len(data['qaItems'])}"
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
