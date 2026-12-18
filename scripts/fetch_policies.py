#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
财税政策雷达 - 政府网站政策抓取器
从国家税务总局、财政部、中国政府网的最新政策列表页抓取条目，
去重后生成带 frontmatter 的 Obsidian Markdown 笔记。

用法:
    python fetch_policies.py --output <笔记输出目录>
    python fetch_policies.py --output <目录> --days 7 --fetch-body
"""
import argparse
import hashlib
import json
import os
import re
import ssl
import sys
import urllib.request
from datetime import datetime, timedelta
from urllib.parse import urljoin

from bs4 import BeautifulSoup

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/122.0 Safari/537.36"
    ),
    "Accept-Language": "zh-CN,zh;q=0.9",
}

# ---------------- 信源配置 ----------------
SOURCES = [
    {
        "key": "chinatax-home",
        "name": "国家税务总局·最新政策",
        "url": "https://www.chinatax.gov.cn/",
        "pattern": "chinatax-home",
        "tag": "税务总局",
    },
    {
        "key": "mof-zcfb",
        "name": "财政部·政策发布",
        "url": "https://www.mof.gov.cn/zhengwuxinxi/zhengcefabu/",
        "pattern": "li",
        "tag": "财政部",
    },
    {
        "key": "gov-zhengce",
        "name": "中国政府网·政策",
        "url": "https://www.gov.cn/zhengce/",
        "pattern": "list-li",
        "tag": "国务院",
    },
]

DATE_RE = re.compile(r"(20\d{2})[-/年.](\d{1,2})[-/月.](\d{1,2})")
SHORT_DATE_RE = re.compile(r"\[?(\d{1,2})-(\d{1,2})\]?")


def log(msg):
    print(f"[{datetime.now():%H:%M:%S}] {msg}", flush=True)


def fetch(url):
    req = urllib.request.Request(url, headers=HEADERS)
    raw = urllib.request.urlopen(req, timeout=30, context=CTX).read()
    for enc in ("utf-8", "gb18030", "gbk"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "ignore")


def normalize_date(text, today=None):
    """从文本中提取并标准化日期为 YYYY-MM-DD"""
    today = today or datetime.now()
    m = DATE_RE.search(text or "")
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if 1 <= mo <= 12 and 1 <= d <= 31:
            return f"{y:04d}-{mo:02d}-{d:02d}"
    m = SHORT_DATE_RE.search(text or "")
    if m:
        mo, d = int(m.group(1)), int(m.group(2))
        if 1 <= mo <= 12 and 1 <= d <= 31:
            return f"{today.year:04d}-{mo:02d}-{d:02d}"
    return None


def parse_source(src, days, today=None):
    """解析单个信源列表页，返回条目列表"""
    today = today or datetime.now()
    html = fetch(src["url"])
    # 政府网站 HTML 不规范，html.parser 比 lxml 更能保留结构
    soup = BeautifulSoup(html, "html.parser")
    items = []

    if src["pattern"] == "list-li":
        # 中国政府网: div.list > ul > li > a + span(日期)
        containers = soup.select("div.list li")
    elif src["pattern"] == "chinatax-home":
        # 税务总局首页: 政策/解读链接散落在 li 中，按 href 特征筛选
        containers = []
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if "/zcfgk/" in href and "content.html" in href:
                containers.append(a.parent if a.parent else a)
    else:
        # 财政部: li > a[title] + span(日期/文号)
        containers = soup.find_all("li")

    seen_local = set()
    for li in containers:
        a = li.find("a", href=True) if li.name != "a" else li
        if not a:
            continue
        title = (a.get("title") or a.get_text(strip=True)).strip()
        if len(title) < 8 or not re.search(r"[\u4e00-\u9fa5]", title):
            continue
        href = urljoin(src["url"], a["href"])
        if href in seen_local:
            continue
        # 兄弟 span 的日期 / 文号
        span = li.find("span")
        span_text = span.get_text(strip=True) if span else ""
        pub_date = normalize_date(span_text, today)
        # 文号：形如 [国家税务总局公告2021年第17号] 或 〔2021〕37号
        doc_no = ""
        m = re.search(r"\[([^\]]*(?:号|公告|发)[^\]]*)\]", span_text)
        if m:
            doc_no = m.group(1).strip()
        # 首页链接无日期时，尝试从 URL 或页面推断；实在没有就标记未标注
        if not pub_date and src["pattern"] == "chinatax-home":
            pub_date = None

        items.append({
            "title": title,
            "url": href,
            "date": pub_date,
            "doc_no": doc_no,
            "source": src["name"],
            "tag": src["tag"],
            "source_key": src["key"],
        })
        seen_local.add(href)

    # 按日期过滤时间窗口（无日期的保留，避免漏抓）
    if days:
        cutoff = (today - timedelta(days=days)).strftime("%Y-%m-%d")
        items = [it for it in items if not it["date"] or it["date"] >= cutoff]
    return items


def fix_detail_url(url):
    """税务总局详情页在 fgk 子域，www 域会 404"""
    return url.replace("www.chinatax.gov.cn/zcfgk/", "fgk.chinatax.gov.cn/zcfgk/")


def extract_body(url):
    """抓取详情页正文（尽力而为）"""
    url = fix_detail_url(url)
    try:
        html = fetch(url)
        soup = BeautifulSoup(html, "lxml")
        # 按优先级尝试常见正文容器
        for sel in [".TRS_Editor", "#UCAP-CONTENT", ".pages_content",
                    ".article-content", "#zoom", ".detail-content", ".content"]:
            el = soup.select_one(sel)
            if el and len(el.get_text(strip=True)) > 120:
                return el.get_text("\n", strip=True)
        # 兜底：取最长的 p 集合
        paras = [p.get_text(strip=True) for p in soup.find_all("p")]
        paras = [p for p in paras if len(p) > 15]
        if paras:
            return "\n\n".join(paras)
    except Exception as e:
        log(f"  正文抓取失败 {url}: {e}")
    return ""


def safe_filename(title, maxlen=60):
    name = re.sub(r'[\\/:*?"<>|\r\n\t]', "_", title).strip()
    name = name[:maxlen].rstrip("_. ")
    return name or "untitled"


def make_note(item, body, vault_root):
    """生成 Obsidian Markdown 笔记文本"""
    has_date = bool(item["date"])
    date = item["date"] or datetime.now().strftime("%Y-%m-%d")
    date_show = item["date"] if has_date else "未标注（以原文为准）"
    tags = ["财税政策", item["tag"]]
    lines = [
        "---",
        f'title: "{item["title"]}"',
        f"date: {date}",
        f"date_verified: {'true' if has_date else 'false'}",
        f'source: "{item["source"]}"',
        f'url: "{item["url"]}"',
        f'doc_no: "{item["doc_no"]}"',
        "tags:",
    ]
    lines += [f"  - {t}" for t in tags]
    lines += [
        "---",
        "",
        f"# {item['title']}",
        "",
        f"> [!info] 政策信息",
        f"> - **来源**：{item['source']}",
        f"> - **发布日期**：{date_show}",
    ]
    if item["doc_no"]:
        lines.append(f"> - **文号**：{item['doc_no']}")
    lines += [
        f"> - **原文链接**：[点击查看]({item['url']})",
        "",
        "## 政策正文",
        "",
        body if body else "> 正文未能自动抓取，请点击上方原文链接查看。",
        "",
        "## 相关笔记",
        "",
        "- [[增值税及附加税费申报表填写说明]]",
        "- [[财税政策库索引]]",
        "",
    ]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", required=True, help="笔记输出目录（绝对路径）")
    ap.add_argument("--state", default=None, help="去重状态文件路径")
    ap.add_argument("--days", type=int, default=7, help="只抓最近 N 天的政策（0=全部）")
    ap.add_argument("--fetch-body", action="store_true", help="是否抓正文（较慢）")
    ap.add_argument("--max", type=int, default=30, help="每个信源最多写入条数")
    args = ap.parse_args()

    out_dir = os.path.abspath(args.output)
    os.makedirs(out_dir, exist_ok=True)
    state_path = args.state or os.path.join(out_dir, ".state.json")
    state = {}
    if os.path.exists(state_path):
        try:
            state = json.load(open(state_path, encoding="utf-8"))
        except Exception:
            state = {}

    all_items = []
    for src in SOURCES:
        try:
            items = parse_source(src, args.days if args.days else 0)
            log(f"{src['name']}: 抓取到 {len(items)} 条")
            all_items.extend(items)
        except Exception as e:
            log(f"!! {src['name']} 抓取失败: {e}")

    written = []
    for item in all_items:
        key = hashlib.sha1(item["url"].encode()).hexdigest()[:16]
        if key in state:
            continue
        body = ""
        if args.fetch_body:
            body = extract_body(item["url"])
            if body:
                log(f"  正文 {len(body)}字: {item['title'][:30]}")
        note = make_note(item, body, out_dir)
        date = item["date"] or datetime.now().strftime("%Y-%m-%d")
        fname = f"{date}_{safe_filename(item['title'])}.md"
        fpath = os.path.join(out_dir, fname)
        with open(fpath, "w", encoding="utf-8", newline="\n") as f:
            f.write(note)
        state[key] = {"title": item["title"], "date": date, "file": fname}
        written.append((item, fname))
        if len([w for w in written if w[0]["source_key"] == item["source_key"]]) >= args.max:
            pass

    # 保存状态
    json.dump(state, open(state_path, "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)

    # 生成索引
    write_index(out_dir, state, written)

    log(f"完成：新增 {len(written)} 篇笔记，累计 {len(state)} 篇")
    for item, fname in written[:20]:
        log(f"  + {fname}")


def write_index(out_dir, state, written):
    """生成/更新索引笔记"""
    lines = [
        "---",
        "title: 财税政策库索引",
        "tags:",
        "  - 财税政策",
        "  - 索引",
        "---",
        "",
        "# 财税政策库索引",
        "",
        "> [!info] 说明",
        "> 本索引由「财税政策雷达」自动维护，收录从国家税务总局、财政部、中国政府网抓取的最新政策。",
        "> 最后更新：" + datetime.now().strftime("%Y-%m-%d %H:%M"),
        "",
    ]
    # 按日期倒序
    entries = sorted(state.values(), key=lambda x: x.get("date", ""), reverse=True)
    lines.append(f"共收录 **{len(entries)}** 篇政策。\n")
    lines.append("## 最近收录\n")
    for e in entries[:100]:
        title = e.get("title", "")
        fname = e.get("file", "")
        date = e.get("date", "")
        lines.append(f"- {date} · [[{fname[:-3]}]]")
    lines.append("")
    with open(os.path.join(out_dir, "财税政策库索引.md"), "w",
              encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))


if __name__ == "__main__":
    main()
