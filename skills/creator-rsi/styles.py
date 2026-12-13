"""Local reference notebook. One directory per technique, no remote requests."""
from __future__ import annotations

import argparse
from datetime import date
from html import escape
from pathlib import Path
import re
import sys
from urllib.parse import parse_qsl, urlsplit

LINK = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)")
IMAGE = re.compile(r"!\[([^\]]+)\]\(([\w.-]+\.(?:jpe?g|png|webp))\)", re.I)
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
MARK = "<!-- CreatorRSI generated index -->"


def public(url):
    parsed = urlsplit(url)
    if (parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username is not None
            or re.search(r"[\s()<>\\]", url) or any(re.search(
                r"token|signature|password|credential|secret|api[_-]?key|^sign$", k, re.I
            ) for k, _ in parse_qsl(parsed.query, keep_blank_values=True))):
        raise ValueError("请改用不含凭据的公开链接，空格和括号需 URL 编码")
    return url


def read_notes(folder):
    for path in sorted(folder.glob("*/style.md")):
        if not SLUG.fullmatch(path.parent.name) or path.is_symlink() or path.parent.is_symlink():
            raise ValueError(f"需要有效的卡片目录，不能是软链接 {path}")
        yield path, path.read_text(encoding="utf-8")


def save(folder, args):
    if not SLUG.fullmatch(args.id) or re.fullmatch(r"con|prn|aux|nul|(?:com|lpt)\d", args.id):
        raise ValueError("目录名只用小写英文、数字和连字符")
    if not args.title.strip() or any(len(s.splitlines()) > 1 for s in [args.title, args.note, *args.tags]):
        raise ValueError("请用一行标题和一句摘要")
    if args.source or args.tutorial:
        urls = {public(u) for u in (args.source, args.tutorial) if u}
        for path, text in read_notes(folder):
            if urls.intersection(u for _, u in LINK.findall(text)):
                raise ValueError(f"链接已收录，补到原笔记即可 {path}")
    card = folder / args.id
    card.mkdir(parents=True, exist_ok=False)
    lines = [f"# {args.title}", "", f"> {args.note}" if args.note else "",
             "", f"- 收录 {date.today()}", "- 进度 待拆解", "- 标签 " + " ".join(args.tags), "", "## 参考"]
    if args.source:
        lines += ["", f"[原始参考]({args.source})（待核对）"]
    lines += ["", "## 拆解", "", "## 教程"]
    if args.tutorial:
        lines += ["", f"[教程线索]({args.tutorial})（待核对）"]
    lines += ["", "## 练习", "", "## 复用"]
    with (card / "style.md").open("x", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(card / "style.md")


def inline(line):
    chunks, start = [], 0
    for link in LINK.finditer(line):
        chunks.append(escape(line[start:link.start()]))
        label, url = link.groups()
        chunks.append(f'<a href="{escape(public(url))}" target="_blank" rel="noreferrer">{escape(label)} ↗</a>')
        start = link.end()
    chunks.append(escape(line[start:]))
    return "".join(chunks)


def render(path, text):
    title, *body = text.splitlines()
    slug = path.parent.name
    if not title.startswith("# "):
        raise ValueError(f"{path} 首行需要 # 标题")
    photos, lines = [], []
    heading = ""
    for raw in body:
        line = raw.strip()
        if not line:
            continue
        if line.startswith("## "):
            heading = f"<h3>{escape(line[3:])}</h3>"
            continue
        if line.startswith("!["):
            match = IMAGE.fullmatch(line)
            if not match:
                raise ValueError("图片应和笔记同目录，每行一张，例如 ![第 2 秒](02.jpg)")
            time, file = match.groups()
            frame = path.parent / file
            if frame.is_symlink() or not frame.is_file():
                raise ValueError(f"找不到关键帧 {frame}")
            photos.append(f'<figure><img alt="{escape(time)}" src="{slug}/{escape(file)}"><figcaption>{escape(time)}</figcaption></figure>')
            continue
        if heading:
            lines.append(heading)
            heading = ""
        lines.append("<p>" + inline(line.removeprefix("> ").removeprefix("- ")) + "</p>")
    return (f'<article id="{slug}"><h2>{escape(title[2:])}</h2><div>{"".join(photos)}</div>'
            f'{"".join(lines)}<a href="{slug}/style.md">原始笔记 ↗</a></article>')


def build(folder):
    target = folder / "index.html"
    if target.is_symlink() or (target.exists() and MARK not in target.read_text(encoding="utf-8")[:100]):
        raise ValueError(f"已有其他网页，保留原文件 {target}")
    template = Path(__file__).with_name("styles.html").read_text(encoding="utf-8")
    cards = [render(path, text) for path, text in read_notes(folder)]
    folder.mkdir(parents=True, exist_ok=True)
    target.write_text(template.replace("<!-- cards -->", "\n".join(cards)), encoding="utf-8")
    print(f"{len(cards)} 条参考 · {target}")


def main():
    parser = argparse.ArgumentParser(description="收录和检索视频风格、关键帧和教程")
    parser.add_argument("--library", type=Path, default=Path(".creator-rsi/styles"))
    commands = parser.add_subparsers(dest="command", required=True)
    new = commands.add_parser("save")
    new.add_argument("id")
    new.add_argument("title")
    new.add_argument("--note", default="")
    new.add_argument("--tags", nargs="+", default=["未分类"])
    new.add_argument("--source")
    new.add_argument("--tutorial")
    commands.add_parser("find").add_argument("terms", nargs="*")
    commands.add_parser("build")
    args = parser.parse_args()
    try:
        if args.command == "find":
            for path, text in read_notes(args.library):
                if all(q.casefold() in (path.parent.name + " " + text).casefold() for q in args.terms):
                    print(text.partition("\n")[0].removeprefix("# "), path)
        else:
            if args.command == "save":
                save(args.library, args)
            build(args.library)
    except (OSError, ValueError) as exc:
        sys.exit(f"无法更新风格库 — {exc}")


if __name__ == "__main__":
    main()
