"""Replay a recorded Copilot CLI session as a chat UI with Playwright.

Unlike ``playwright_todo_sdlc.py``, which re-executes checks, this script
replays the *actual transcript* of a run: user prompts, assistant messages,
and every tool call with its arguments and result, read from the session's
``events.jsonl``. Nothing is invented or re-run, so the replay shows exactly
what the agent did.

Secrets are redacted before rendering.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from playwright.sync_api import Page, sync_playwright

REDACTIONS = [
    (re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"), "gh*_<redacted>"),
    (re.compile(r"github_pat_[A-Za-z0-9_]{20,}"), "github_pat_<redacted>"),
    (re.compile(r"sk-[A-Za-z0-9]{16,}"), "sk-<redacted>"),
    (re.compile(r"AKIA[0-9A-Z]{16}"), "AKIA<redacted>"),
    (re.compile(r"xox[abpr]-[A-Za-z0-9-]{10,}"), "xox<redacted>"),
    (re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._-]{16,}"), r"\1<redacted>"),
    (re.compile(r"(?i)(password|secret|api[_-]?key)\s*[=:]\s*\S+"), r"\1=<redacted>"),
]

SKIP_USER_SOURCES = {"memory"}
KEEP_TYPES = {
    "user.message",
    "assistant.message",
    "tool.execution_start",
    "tool.execution_complete",
}


@dataclass
class ChatItem:
    kind: str
    text: str = ""
    meta: str = ""
    tool_id: str = ""
    tool_name: str = ""
    tool_title: str = ""
    success: bool | None = None
    timestamp: str = ""


@dataclass
class Replay:
    session_id: str = ""
    cwd: str = ""
    repository: str = ""
    branch: str = ""
    started: str = ""
    total_events: int = 0
    items: list[ChatItem] = field(default_factory=list)
    stages: dict[int, dict[str, str]] = field(default_factory=dict)


def redact(value: str) -> str:
    for pattern, replacement in REDACTIONS:
        value = pattern.sub(replacement, value)
    return value


def clip(value: str, limit: int) -> str:
    value = redact(value).strip()
    if len(value) <= limit:
        return value
    return value[:limit].rstrip() + f"\n… [{len(value) - limit} more characters]"


def parse_timestamp(value: str) -> datetime | None:
    value = value.strip()
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def within_window(
    timestamp: str, since: datetime | None, until: datetime | None
) -> bool:
    if since is None and until is None:
        return True
    moment = parse_timestamp(timestamp)
    if moment is None:
        return True
    if since is not None and moment < since:
        return False
    return until is None or moment <= until


def events_path(target: Path) -> Path:
    if target.is_dir():
        candidate = target / "events.jsonl"
        if not candidate.is_file():
            raise SystemExit(f"No events.jsonl in {target}")
        return candidate
    return target


def load_replay(
    target: Path,
    grep: str | None,
    offset: int,
    limit: int,
    since: str | None = None,
    until: str | None = None,
) -> Replay:
    path = events_path(target)
    replay = Replay()
    if grep:
        offset = 0
    since_at = parse_timestamp(since) if since else None
    until_at = parse_timestamp(until) if until else None
    if since and since_at is None:
        raise SystemExit(f"Unsupported --since value {since!r}; use ISO 8601")
    if until and until_at is None:
        raise SystemExit(f"Unsupported --until value {until!r}; use ISO 8601")
    entries: list[ChatItem] = []
    with path.open(encoding="utf-8", errors="replace") as handle:
        for line in handle:
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            replay.total_events += 1
            etype = event.get("type", "")
            data = event.get("data", {}) or {}
            timestamp = str(event.get("timestamp", ""))
            if etype == "session.start":
                context = data.get("context") or {}
                replay.session_id = str(data.get("sessionId", ""))
                replay.cwd = str(context.get("cwd", ""))
                replay.repository = str(context.get("repository", ""))
                replay.branch = str(context.get("branch", ""))
                replay.started = str(data.get("startTime", ""))
                continue
            if etype not in KEEP_TYPES:
                continue
            if etype == "user.message":
                if data.get("source") in SKIP_USER_SOURCES:
                    continue
                content = str(data.get("content") or "").strip()
                if not content:
                    continue
                entries.append(
                    ChatItem("user", text=clip(content, 4000), timestamp=timestamp)
                )
            elif etype == "assistant.message":
                content = str(data.get("content") or "").strip()
                if not content:
                    continue
                entries.append(
                    ChatItem(
                        "assistant",
                        text=clip(content, 4000),
                        meta=str(data.get("model", "")),
                        timestamp=timestamp,
                    )
                )
            elif etype == "tool.execution_start":
                entries.append(
                    ChatItem(
                        "tool",
                        tool_id=str(data.get("toolCallId", "")),
                        tool_name=str(data.get("toolName", "")),
                        tool_title=str(data.get("toolTitle", "")),
                        text=clip(str(data.get("arguments") or ""), 600),
                        timestamp=timestamp,
                    )
                )
            elif etype == "tool.execution_complete":
                entries.append(
                    ChatItem(
                        "tool_result",
                        tool_id=str(data.get("toolCallId", "")),
                        success=str(data.get("success", "")).lower() == "true",
                        text=clip(str(data.get("result") or ""), 900),
                        timestamp=timestamp,
                    )
                )
    replay.items = [
        item for item in entries if within_window(item.timestamp, since_at, until_at)
    ]
    if grep:
        pattern = re.compile(grep, re.IGNORECASE)
        for index, item in enumerate(replay.items):
            haystack = f"{item.text}\n{item.tool_name}\n{item.tool_title}"
            if pattern.search(haystack):
                offset = index
                break
        else:
            raise SystemExit(f"No chat item matches {grep!r}")
    replay.items = replay.items[offset : offset + limit]
    return replay


def load_stage_specs(path: Path) -> list[dict[str, Any]]:
    """Read stage narration that is anchored to evidence or to a fixed index.

    Each entry needs a ``stage`` plus either an ``index`` (non-negative integer,
    or ``"end"`` to append after the last chat item) or a ``match`` regex that
    selects the first chat item mentioning that evidence. Anchors survive a
    re-run whose tool-call count differs, which a hand-counted index does not.
    """
    try:
        entries = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise SystemExit(f"Cannot read --stages {path}: {error}") from error
    if not isinstance(entries, list):
        raise SystemExit("--stages file must contain a JSON list")
    specs: list[dict[str, Any]] = []
    for entry in entries:
        if not isinstance(entry, dict):
            raise SystemExit(f"--stages entry must be a JSON object: {entry}")
        stage = entry.get("stage")
        if not isinstance(stage, str) or not stage.strip():
            raise SystemExit(f"--stages entry needs a non-empty stage: {entry}")
        index = entry.get("index")
        match = entry.get("match")
        if match is not None:
            if index is not None:
                raise SystemExit(
                    f"--stages entry takes index or match, not both: {entry}"
                )
            if not isinstance(match, str) or not match.strip():
                raise SystemExit(f"--stages match must be a non-empty string: {entry}")
        elif index == "end":
            pass
        elif not isinstance(index, int) or isinstance(index, bool) or index < 0:
            raise SystemExit(
                f"--stages entry needs a non-negative integer index, "
                f'"end", or a match anchor: {entry}'
            )
        specs.append(
            {
                "stage": stage,
                "detail": str(entry.get("detail", "")),
                "index": index,
                "match": match,
            }
        )
    return specs


def resolve_stages(
    specs: list[dict[str, Any]], items: list[ChatItem]
) -> dict[int, dict[str, str]]:
    """Map each stage to the chat item it narrates, resolving anchors by evidence.

    Anchors are searched in manifest order, each one starting after the item the
    previous anchor resolved to, so a single patch that lists several files
    cannot anchor two stages to the same chat item.
    """
    stages: dict[int, dict[str, str]] = {}
    trailing = len(items)
    cursor = 0
    for spec in specs:
        payload = {"stage": spec["stage"], "detail": spec["detail"]}
        if spec["match"] is not None:
            pattern = re.compile(spec["match"], re.IGNORECASE)
            for index in range(cursor, len(items)):
                item = items[index]
                haystack = (
                    f"{item.text}\n{item.meta}\n{item.tool_name}\n{item.tool_title}"
                )
                if pattern.search(haystack):
                    key = index
                    cursor = index + 1
                    break
            else:
                raise SystemExit(
                    f"--stages match found nothing: {spec['match']!r} ({spec['stage']})"
                )
        elif spec["index"] == "end":
            key = trailing
            trailing += 1
        else:
            key = spec["index"]
        if key in stages:
            raise SystemExit(f"--stages entries collide at the same chat item: {key}")
        stages[key] = payload
    return stages


def script_json(value: Any) -> str:
    """Serialize for an inline <script> without letting data close the element."""
    return json.dumps(value).replace("</", r"<\/")


def chat_html(replay: Replay, live: bool = False) -> str:
    header = {
        "session": replay.session_id,
        "repository": replay.repository,
        "branch": replay.branch,
        "started": replay.started,
        "cwd": replay.cwd,
        "events": replay.total_events,
        "shown": len(replay.items),
    }
    items = [
        {
            "stage": replay.stages.get(index),
            "kind": item.kind,
            "text": item.text,
            "meta": item.meta,
            "tool_id": item.tool_id,
            "tool_name": item.tool_name,
            "tool_title": item.tool_title,
            "success": bool(item.success),
        }
        for index, item in enumerate(replay.items)
    ]
    for trailing in sorted(
        index for index in replay.stages if index >= len(replay.items)
    ):
        items.append({"kind": "stage", "stage": replay.stages[trailing]})
    return (
        """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>SDLC run replay</title>
  <style>
    :root { color-scheme: dark; font-family: ui-sans-serif, system-ui, sans-serif; }
    body { margin: 0; background: #0b1220; color: #e6edf7; }
    header { position: sticky; top: 0; background: #0b1220ee; backdrop-filter: blur(6px);
             border-bottom: 1px solid #1e2b45; padding: 14px 24px; }
    header h1 { margin: 0; font-size: 18px; }
    .meta { color: #8fa3bf; font-size: 12px; margin-top: 6px; font-family: ui-monospace; }
    main { max-width: 980px; margin: 0 auto; padding: 22px 20px 80px; display: flex;
           flex-direction: column; gap: 12px; }
    .row { display: flex; }
    .row.user { justify-content: flex-end; }
    .bubble { max-width: 78%; border-radius: 14px; padding: 11px 14px; white-space: pre-wrap;
              font-size: 13.5px; line-height: 1.5; overflow-wrap: anywhere; }
    .user .bubble { background: #1d4ed8; }
    .assistant .bubble { background: #16233a; border: 1px solid #24314d; }
    .who { font-size: 11px; color: #8fa3bf; margin-bottom: 4px; font-family: ui-monospace; }
    .tool { align-self: flex-start; width: 78%; border: 1px solid #2a3550; border-radius: 10px;
            background: #0f1829; font-family: ui-monospace; font-size: 12px; }
    .tool summary { cursor: pointer; padding: 8px 11px; color: #7dd3fc; }
    .tool .args { padding: 0 11px 9px; color: #a8b8d0; white-space: pre-wrap; overflow-wrap: anywhere; }
    .tool .result { border-top: 1px dashed #24314d; padding: 8px 11px; color: #94a3b8;
                    white-space: pre-wrap; overflow-wrap: anywhere; max-height: 220px; overflow: auto; }
    .ok { color: #4ade80; } .bad { color: #f87171; }
    .assistant .bubble.stage { background: #0d1b2e; border-left: 3px solid #38bdf8; }
    .bubble.stage .who { color: #7dd3fc; }
    .ghost { opacity: 0; transform: translateY(6px); animation: in .28s ease forwards; }
    @keyframes in { to { opacity: 1; transform: none; } }
    footer { position: fixed; bottom: 0; left: 0; right: 0; background: #0b1220f0;
             border-top: 1px solid #1e2b45; padding: 9px 24px; color: #8fa3bf; font-size: 12px;
             font-family: ui-monospace; }
  </style>
</head>
<body>
  <header>
    <h1>Copilot CLI session replay</h1>
    <div class="meta" id="meta"></div>
  </header>
  <main id="stream"></main>
  <footer id="progress">ready</footer>
  <script>
    const header = __HEADER__;
    const items = __ITEMS__;
    document.querySelector("#meta").textContent =
      `${header.repository || "unknown repo"} · ${header.branch || "?"} · ` +
      `session ${header.session.slice(0, 8)} · started ${header.started} · ` +
      `${header.shown}/${header.events} events`;
    const stream = document.querySelector("#stream");
    const progress = document.querySelector("#progress");
    let shown = 0;
    function scroll() { window.scrollTo(0, document.body.scrollHeight); }
    function text(tag, cls, value) {
      const node = document.createElement(tag);
      if (cls) node.className = cls;
      node.textContent = value;
      return node;
    }
    function addUser(value) {
      const row = text("div", "row user ghost");
      const box = text("div", "bubble");
      box.appendChild(text("div", "who", "you"));
      box.appendChild(text("div", "", value));
      row.appendChild(box);
      stream.appendChild(row); shown++; tick(); scroll();
    }
    function addAssistant(value, model) {
      const row = text("div", "row assistant ghost");
      const box = text("div", "bubble");
      box.appendChild(text("div", "who", "assistant" + (model ? ` · ${model}` : "")));
      box.appendChild(text("div", "", value));
      row.appendChild(box);
      stream.appendChild(row); shown++; tick(); scroll();
    }
    function addStage(stage, detail) {
      const row = text("div", "row assistant ghost");
      const box = text("div", "bubble stage");
      box.appendChild(text("div", "who", "assistant · " + stage));
      box.appendChild(text("div", "", detail));
      row.appendChild(box);
      stream.appendChild(row); shown++; tick(); scroll();
    }
    function addTool(id, name, title, args) {
      const card = text("details", "tool ghost");
      card.id = "tool-" + id.replace(/[^a-zA-Z0-9_-]/g, "");
      card.open = true;
      card.appendChild(text("summary", "", `⚙ ${name}${title ? " · " + title : ""}`));
      card.appendChild(text("div", "args", args));
      const result = text("div", "result", "…");
      result.id = card.id + "-result";
      card.appendChild(result);
      stream.appendChild(card); shown++; tick(); scroll();
    }
    function setToolResult(id, ok, value) {
      const target = document.querySelector("#tool-" + id.replace(/[^a-zA-Z0-9_-]/g, "") + "-result");
      if (!target) { addTool(id, "tool", "(result only)", ""); }
      const result = document.querySelector("#tool-" + id.replace(/[^a-zA-Z0-9_-]/g, "") + "-result");
      if (result) {
        result.textContent = value;
        result.className = "result " + (ok ? "ok" : "bad");
      }
      tick(); scroll();
    }
    function tick() { progress.textContent = `${shown} chat items rendered`; }
    window.addUser = addUser; window.addAssistant = addAssistant;
    window.addTool = addTool; window.setToolResult = setToolResult;
    function renderItem(item) {
      if (item.kind === "stage") { addStage(item.stage.stage, item.stage.detail); return; }
      if (item.stage) addStage(item.stage.stage, item.stage.detail);
      if (item.kind === "user") addUser(item.text);
      else if (item.kind === "assistant") addAssistant(item.text, item.meta);
      else if (item.kind === "tool") addTool(item.tool_id, item.tool_name, item.tool_title, item.text);
      else setToolResult(item.tool_id, item.success, item.text);
    }
    // When the page is driven by the replay script the stream arrives via
    // window.add*, so only self-render the saved HTML opened on its own.
    if (!__LIVE__) items.forEach(renderItem);
  </script>
</body>
</html>
""".replace("__HEADER__", script_json(header))
        .replace("__ITEMS__", script_json(items))
        .replace("__LIVE__", "true" if live else "false")
    )


def stream(page: Page, replay: Replay, speed: float) -> None:
    pause = 0.35 / speed
    for index in range(len(replay.items)):
        stage = replay.stages.get(index)
        if stage:
            page.evaluate(
                "([s, d]) => window.addStage(s, d)",
                [stage.get("stage", ""), stage.get("detail", "")],
            )
            page.wait_for_timeout(int(pause * 1000))
        item = replay.items[index]
        if item.kind == "user":
            page.evaluate("(v) => window.addUser(v)", item.text)
        elif item.kind == "assistant":
            page.evaluate(
                "([v, m]) => window.addAssistant(v, m)", [item.text, item.meta]
            )
        elif item.kind == "tool":
            page.evaluate(
                "([i, n, t, a]) => window.addTool(i, n, t, a)",
                [item.tool_id, item.tool_name, item.tool_title, item.text],
            )
        else:
            page.evaluate(
                "([i, ok, v]) => window.setToolResult(i, ok, v)",
                [item.tool_id, bool(item.success), item.text],
            )
        page.wait_for_timeout(int(pause * 1000))
    for index in sorted(i for i in replay.stages if i >= len(replay.items)):
        stage = replay.stages[index]
        page.evaluate(
            "([s, d]) => window.addStage(s, d)",
            [stage.get("stage", ""), stage.get("detail", "")],
        )
        page.wait_for_timeout(int(pause * 1000))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--session",
        type=Path,
        required=True,
        help="Session directory or events.jsonl path",
    )
    parser.add_argument(
        "--grep", help="Start at the first chat item matching this regex"
    )
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--limit", type=int, default=80)
    parser.add_argument(
        "--since",
        help="Keep items at or after this ISO 8601 timestamp, e.g. 2026-11-28T06:55:14Z",
    )
    parser.add_argument(
        "--until",
        help="Keep items at or before this ISO 8601 timestamp, e.g. 2026-11-28T07:16:14Z",
    )
    parser.add_argument(
        "--stages",
        type=Path,
        help=(
            "JSON list of {stage, detail, index|match} narration messages; "
            'index is an integer or "end", match is an evidence regex'
        ),
    )
    parser.add_argument("--speed", type=float, default=1.0)
    parser.add_argument("--out", type=Path, help="Write the static chat HTML here")
    parser.add_argument("--record-video-dir", type=Path)
    parser.add_argument("--screenshot", type=Path)
    parser.add_argument("--hold-ms", type=int, default=1500)
    args = parser.parse_args()

    replay = load_replay(
        args.session, args.grep, args.offset, args.limit, args.since, args.until
    )
    if args.stages:
        replay.stages = resolve_stages(load_stage_specs(args.stages), replay.items)
        limit = len(replay.items) + 20
        unknown = sorted(index for index in replay.stages if index > limit)
        if unknown:
            raise SystemExit(f"--stages indexes beyond the replay: {unknown}")
    html = chat_html(replay)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(html, encoding="utf-8")

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        context_args: dict[str, Any] = {"viewport": {"width": 1280, "height": 900}}
        if args.record_video_dir:
            args.record_video_dir.mkdir(parents=True, exist_ok=True)
            context_args["record_video_dir"] = str(args.record_video_dir)
            context_args["record_video_size"] = {"width": 1280, "height": 900}
        context = browser.new_context(**context_args)
        page = context.new_page()
        page.set_content(chat_html(replay, live=True), wait_until="domcontentloaded")
        page.wait_for_timeout(600)
        stream(page, replay, max(args.speed, 0.1))
        page.wait_for_timeout(args.hold_ms)
        rendered = page.evaluate(
            """() => ({
                user: document.querySelectorAll(".row.user").length,
                assistant: document.querySelectorAll(".row.assistant").length,
                tools: document.querySelectorAll(".tool").length,
                stages: document.querySelectorAll(".stage").length,
                progress: document.querySelector("#progress").textContent,
                last: (document.querySelector("#stream").lastElementChild || {}).innerText || "",
            })"""
        )
        if args.screenshot:
            args.screenshot.parent.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(args.screenshot), full_page=False)
        context.close()
        browser.close()

    summary = {
        "session": replay.session_id,
        "repository": replay.repository,
        "branch": replay.branch,
        "total_events": replay.total_events,
        "window": {"since": args.since, "until": args.until},
        "replayed_items": len(replay.items),
        "stage_bands": len(replay.stages),
        "html": str(args.out) if args.out else None,
        "video_dir": str(args.record_video_dir) if args.record_video_dir else None,
        "rendered": rendered,
    }
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
