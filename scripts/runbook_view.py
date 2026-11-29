"""Render a runbook to a standalone HTML page.

The runbooks are the deliverable, so they should be readable as a page and
verifiable in a browser, not only as raw Markdown in an editor. This turns one
runbook into a self-contained HTML file with a step sidebar, stable
``#step-N`` anchors, and STOP gates highlighted.
"""

from __future__ import annotations

import argparse
import html
import re
import sys
from pathlib import Path

from markdown_it import MarkdownIt

HEADING = re.compile(r"<h([23])>(.*?)</h\1>", re.DOTALL)
TAGS = re.compile(r"<[^>]+>")
STEP = re.compile(r"^Step (\d+) ·")
GATE = re.compile(r"<strong>STOP — (.*?)</strong>")

STYLE = """
:root { color-scheme: dark; }
* { box-sizing: border-box; }
body {
  margin: 0; background: #0d1117; color: #c9d1d9;
  font: 15px/1.65 ui-sans-serif, -apple-system, "Segoe UI", system-ui, sans-serif;
  display: grid; grid-template-columns: 280px minmax(0, 1fr); min-height: 100vh;
}
nav {
  position: sticky; top: 0; align-self: start; height: 100vh; overflow-y: auto;
  padding: 24px 18px; border-right: 1px solid #21262d; background: #0b0f14;
}
nav .brand { margin: 0 0 14px; font-size: 13px; font-weight: 600;
  text-transform: uppercase; letter-spacing: .08em; color: #8b949e; }
nav ol { list-style: none; margin: 0; padding: 0; }
nav a { display: block; padding: 5px 8px; border-radius: 6px; color: #8b949e;
  text-decoration: none; font-size: 13px; }
nav a:hover { background: #161b22; color: #e6edf3; }
nav a.sec { color: #c9d1d9; margin-top: 10px; font-weight: 600; }
main { padding: 36px 44px 96px; max-width: 960px; }
h1 { font-size: 28px; color: #e6edf3; margin: 0 0 8px; }
h2 { font-size: 20px; color: #e6edf3; margin: 34px 0 10px;
  padding-bottom: 6px; border-bottom: 1px solid #21262d; }
h3 { font-size: 16px; color: #e6edf3; margin: 26px 0 8px;
  font-family: ui-monospace, "SF Mono", Menlo, monospace; }
.step { border-left: 3px solid #388bfd; padding-left: 10px; }
blockquote { margin: 10px 0; padding: 8px 14px; border-left: 3px solid #30363d;
  background: #11161d; color: #adbac7; border-radius: 0 6px 6px 0; }
blockquote p { margin: 0; }
code { font-family: ui-monospace, "SF Mono", Menlo, monospace; font-size: .88em;
  background: #161b22; padding: 1px 5px; border-radius: 4px; }
pre { background: #11161d; border: 1px solid #21262d; border-radius: 8px;
  padding: 12px 14px; overflow-x: auto; }
pre code { background: none; padding: 0; }
table { border-collapse: collapse; width: 100%; margin: 12px 0; font-size: 14px; }
th, td { border: 1px solid #21262d; padding: 7px 10px; text-align: left;
  vertical-align: top; }
th { background: #11161d; color: #e6edf3; font-weight: 600; }
tr:nth-child(even) td { background: #0f141a; }
strong.gate { color: #f0883e; }
a { color: #58a6ff; }
ul, ol { padding-left: 22px; }
hr { border: none; border-top: 1px solid #21262d; margin: 28px 0; }
"""


def slug_of(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def annotate(rendered: str) -> tuple[str, list[tuple[int, str, str]]]:
    """Add ids to h2/h3 headings and return the navigation entries."""
    entries: list[tuple[int, str, str]] = []

    def replace(match: re.Match[str]) -> str:
        level, inner = int(match.group(1)), match.group(2)
        text = html.unescape(TAGS.sub("", inner)).strip()
        step = STEP.match(text)
        anchor = f"step-{step.group(1)}" if step else slug_of(text)
        css = ' class="step"' if step else ""
        entries.append((level, anchor, text))
        return f'<h{level} id="{anchor}"{css}>{inner}</h{level}>'

    return HEADING.sub(replace, rendered), entries


def build(body: str, entries: list[tuple[int, str, str]], title: str) -> str:
    items = []
    for level, anchor, text in entries:
        css = ' class="sec"' if level == 2 else ""
        items.append(f'<li><a{css} href="#{anchor}">{html.escape(text)}</a></li>')
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<style>{STYLE}</style>
</head>
<body>
<nav aria-label="Runbook contents">
<p class="brand">{html.escape(title)}</p>
<ol>{"".join(items)}</ol>
</nav>
<main id="runbook">{"".join(body)}</main>
</body>
</html>
"""


def title_of(text: str, fallback: str) -> str:
    for line in text.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return fallback


def render(runbook: Path) -> str:
    text = runbook.read_text(encoding="utf-8")
    md = MarkdownIt("commonmark", {"html": False}).enable("table")
    body, entries = annotate(md.render(text))
    body = GATE.sub(r'<strong class="gate">STOP — \1</strong>', body)
    return build(body, entries, title_of(text, runbook.stem.replace("-", " ").title()))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runbook", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if not args.runbook.is_file():
        print(f"runbook not found: {args.runbook}", file=sys.stderr)
        return 2
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(render(args.runbook), encoding="utf-8")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
