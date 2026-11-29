"""Serve the live SDLC chat transcript as a browser window.

``scripts/notes_sdlc_agent.py`` appends one JSON object per event to a JSONL
file while it works. This serves that file as a chat window so the run can be
watched, screenshotted, and asserted by Playwright: the page long-polls the log
and renders user turns, approval replies typed as user input, assistant reports, and
tool calls as chat bubbles.

The page is served over HTTP rather than opened from ``file://`` because
browser automation cannot fetch sibling files from a ``file://`` origin.
"""

from __future__ import annotations

import argparse
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Self
from urllib.parse import parse_qs, urlparse

HEADINGS = (
    "Stage",
    "Feature",
    "Outcome",
    "Evidence",
    "Artifact",
    "Remaining Decisions",
    "Next Stage",
    "Stop Reason",
)

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>__TITLE__</title>
<style>
:root { color-scheme: dark; }
* { box-sizing: border-box; }
body {
  margin: 0; background: #0d1117; color: #c9d1d9; height: 100vh;
  display: flex; flex-direction: column; overflow: hidden;
  font: 15px/1.6 ui-sans-serif, -apple-system, "Segoe UI", system-ui, sans-serif;
}
header {
  flex: none; display: flex; gap: 14px;
  align-items: center; flex-wrap: wrap;
  padding: 12px 22px; background: #0b0f14; border-bottom: 1px solid #21262d;
}
header h1 { margin: 0; font-size: 15px; color: #e6edf3; font-weight: 600; }
.pill {
  padding: 2px 9px; border-radius: 999px; font-size: 12px; font-weight: 600;
  background: #161b22; color: #8b949e; border: 1px solid #21262d;
}
.pill[data-status="running"] { color: #e3b341; border-color: #9e6a03; }
.pill[data-status="done"] { color: #3fb950; border-color: #238636; }
.pill[data-status="failed"] { color: #f85149; border-color: #da3633; }
main { flex: 1; min-height: 0; width: 100%; max-width: 900px; margin: 0 auto;
  padding: 24px 22px; display: flex; flex-direction: column; gap: 14px;
  overflow-y: auto; scrollbar-width: auto; scrollbar-color: #30363d #0d1117; }
main::-webkit-scrollbar { width: 12px; }
main::-webkit-scrollbar-track { background: #0d1117; }
main::-webkit-scrollbar-thumb { background: #30363d; border-radius: 6px; border: 3px solid #0d1117; }
main::-webkit-scrollbar-thumb:hover { background: #484f58; }
.bubble {
  border: 1px solid #21262d; border-radius: 12px; padding: 12px 16px;
  background: #11161d; max-width: 88%;
}
.bubble[data-role="user"] { align-self: flex-end; background: #10243a;
  border-color: #1f4b78; max-width: 78%; }
.bubble[data-role="tool"] { background: #0f141a; border-style: dashed; }
.bubble[data-kind="gate"] { background: #2a2110; border-color: #9e6a03; }
.bubble[data-kind="error"] { background: #2b1416; border-color: #da3633; }
.meta { display: flex; gap: 8px; align-items: center; font-size: 11px;
  color: #8b949e; margin-bottom: 6px; text-transform: uppercase;
  letter-spacing: .06em; font-family: ui-monospace, Menlo, monospace; }
.badge { padding: 1px 7px; border-radius: 999px; font-size: 10px;
  background: #9e6a03; color: #0d1117; font-weight: 700; }
.bubble p { margin: 0 0 8px; }
.bubble p:last-child { margin-bottom: 0; }
.bubble h4 { margin: 12px 0 4px; font-size: 13px; color: #e6edf3;
  font-family: ui-monospace, Menlo, monospace; }
.bubble h4:first-child { margin-top: 0; }
.bubble ul { margin: 4px 0 8px; padding-left: 20px; }
.bubble pre { margin: 8px 0; padding: 10px 12px; border-radius: 8px;
  background: #0b0f14; border: 1px solid #21262d; overflow-x: auto;
  font-size: 12.5px; }
code { font-family: ui-monospace, Menlo, monospace; font-size: .88em;
  background: #161b22; padding: 1px 5px; border-radius: 4px; }
pre code { background: none; padding: 0; }
.gate-tag { color: #d29922; font-weight: 700; }
#empty { color: #6e7681; font-style: italic; }
.typing .body::after { content: "▍"; color: #58a6ff; }
#composer { flex: none; display: flex; gap: 10px;
  padding: 10px 22px; background: #0d1117; border-top: 1px solid #30363d; }
#composer[hidden] { display: none; }
#reply { flex: 1; background: #010409; color: #e6edf3; border: 1px solid #30363d;
  border-radius: 6px; padding: 8px 10px; font: inherit; }
#approve { background: #238636; color: #fff; border: 1px solid #2ea043; border-radius: 6px;
  padding: 8px 16px; font: inherit; font-weight: 600; cursor: pointer; }
footer { flex: none; padding: 8px 22px;
  background: #0b0f14; border-top: 1px solid #21262d; font-size: 12px;
  color: #8b949e; font-family: ui-monospace, Menlo, monospace; }
</style>
</head>
<body>
<header>
  <h1>__TITLE__</h1>
  <span class="pill" id="status" data-status="pending">pending</span>
  <span class="pill" id="stage">step 0</span>
  <span class="pill" id="engine">engine ?</span>
  <span class="pill" id="gates">0 gates</span>
</header>
<main id="log"><p id="empty">waiting for the first event…</p></main>
<div id="composer" hidden>
  <input id="reply" type="text" aria-label="Approval reply" autocomplete="off">
  <button id="approve" type="button">Approve</button>
</div>
<footer id="footer">elapsed 0s · 0 events · waiting</footer>
<script>
const HEADINGS = __HEADINGS__;
const log = document.getElementById("log");
const seen = new Set();
let last = 0;
let awaitingKey = null;
let pinned = true;

log.addEventListener("scroll", () => {
  pinned = log.scrollHeight - log.scrollTop - log.clientHeight < 40;
});
function follow() {
  if (pinned) log.scrollTop = log.scrollHeight;
}

document.getElementById("approve").addEventListener("click", async () => {
  const text = document.getElementById("reply").value;
  await fetch("/api/approve", { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text }) });
  tick();
});

function esc(text) {
  return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}
function inline(text) {
  return esc(text)
    .replace(/\\*\\*([^*]+)\\*\\*/g, "<strong>$1</strong>")
    .replace(/`([^`]+)`/g, "<code>$1</code>");
}
function md(text) {
  const out = [];
  const list = [];
  let fenced = false;
  const flush = () => {
    if (list.length) { out.push("<ul>" + list.map(i => "<li>" + i + "</li>").join("") + "</ul>"); list.length = 0; }
  };
  for (const raw of text.split("\\n")) {
    if (raw.trimStart().startsWith("```")) {
      if (fenced) { out.push("</pre>"); fenced = false; }
      else { flush(); out.push("<pre>"); fenced = true; }
      continue;
    }
    if (fenced) { out.push(esc(raw)); continue; }
    const head = raw.match(/^#{2,4}\\s+(.*)$/);
    if (head) { flush(); out.push('<h4 data-heading="' + esc(head[1]) + '">' + esc(head[1]) + "</h4>"); continue; }
    const item = raw.match(/^\\s*[-*]\\s+(.*)$/);
    if (item) { list.push(inline(item[1])); continue; }
    if (!raw.trim()) { flush(); continue; }
    flush();
    out.push("<p>" + inline(raw) + "</p>");
  }
  flush();
  if (fenced) out.push("</pre>");
  return out.join("\\n");
}
function markHeadings(article) {
  const found = [...article.querySelectorAll("[data-heading]")].map(n => n.dataset.heading);
  if (found.length) article.dataset.headings = found.join("|");
}
function bubble(event, stream) {
  const article = document.createElement("article");
  article.className = "bubble";
  article.dataset.seq = event.seq;
  article.dataset.step = event.step;
  article.dataset.stage = event.stage || "";
  article.dataset.role = event.role;
  article.dataset.kind = event.kind;
  if (event.gate) article.dataset.gate = event.gate;
  const meta = document.createElement("div");
  meta.className = "meta";
  meta.innerHTML = '<span>step ' + event.step + " · " + esc(event.stage || "run") + "</span>" +
    "<span>" + esc(event.role) + "</span>";
  const body = document.createElement("div");
  body.className = "body";
  article.append(meta, body);
  if (stream) {
    typeOut(article, event.text || "");
  } else {
    body.innerHTML = md(event.text || "");
    markHeadings(article);
  }
  return article;
}
const TYPE_CHARS = 48;
const TYPE_MS = 16;
function typeOut(article, text) {
  const body = article.querySelector(".body");
  let shown = 0;
  article.classList.add("typing");
  const timer = setInterval(() => {
    shown = Math.min(text.length, shown + TYPE_CHARS);
    body.innerHTML = md(text.slice(0, shown));
    follow();
    if (shown >= text.length) {
      clearInterval(timer);
      article.classList.remove("typing");
      markHeadings(article);
    }
  }, TYPE_MS);
}
async function tick() {
  try {
    const response = await fetch("/api/events?after=" + last, { cache: "no-store" });
    const payload = await response.json();
    for (const event of payload.events) {
      if (seen.has(event.seq)) continue;
      seen.add(event.seq);
      last = Math.max(last, event.seq);
      const empty = document.getElementById("empty");
      if (empty) empty.remove();
      const stream = event.role === "assistant" && event.kind === "message";
      log.append(bubble(event, stream));
      follow();
    }
    const state = payload.state || {};
    const status = document.getElementById("status");
    status.textContent = state.status || "pending";
    status.dataset.status = state.status || "pending";
    document.getElementById("stage").textContent = "step " + (state.step ?? 0);
    document.getElementById("engine").textContent = "engine " + (state.engine || "?");
    const awaiting = state.awaiting || null;
    const key = awaiting ? JSON.stringify(awaiting) : null;
    if (key !== awaitingKey) {
      awaitingKey = key;
      document.getElementById("composer").hidden = !awaiting;
      document.getElementById("reply").value = "";
      if (awaiting) document.getElementById("approve").textContent = "Approve · " + (awaiting.gate || "gate");
    }
    const gates = document.querySelectorAll('[data-kind="gate"]').length;
    document.getElementById("gates").textContent = gates + " gate" + (gates === 1 ? "" : "s");
    document.getElementById("footer").textContent =
      "elapsed " + (state.elapsed ?? 0) + "s · " + last + " events · " + (state.status || "pending");
  } catch (error) {
    document.getElementById("footer").textContent = "log unavailable: " + error;
  }
}
tick();
setInterval(tick, 400);
</script>
</body>
</html>
"""


def read_events(path: Path, after: int) -> list[dict]:
    """Return log events whose ``seq`` is greater than ``after``."""
    if not path.is_file():
        return []
    events: list[dict] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("seq", 0) > after:
            events.append(event)
    return events


def read_state(path: Path) -> dict:
    """Return the runner's sibling ``.state.json`` payload, or ``{}``."""
    state_path = path.with_suffix(".state.json")
    try:
        return json.loads(state_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def build_page(title: str) -> str:
    return PAGE.replace("__TITLE__", title).replace(
        "__HEADINGS__", json.dumps(list(HEADINGS))
    )


class ChatServer:
    """A threading HTTP server exposing one chat log as a live page."""

    def __init__(self, log: Path, port: int = 0, title: str | None = None) -> None:
        self.log = log
        self.title = title or f"SDLC chat · {log.stem}"
        handler = self._handler()
        self.httpd = ThreadingHTTPServer(("127.0.0.1", port), handler)
        self.httpd.daemon_threads = True
        self.thread: threading.Thread | None = None

    def _handler(self) -> type[BaseHTTPRequestHandler]:
        server = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_GET(self) -> None:
                parsed = urlparse(self.path)
                if parsed.path == "/":
                    self._send(build_page(server.title), "text/html; charset=utf-8")
                elif parsed.path == "/api/events":
                    after = int(parse_qs(parsed.query).get("after", ["0"])[0] or 0)
                    payload = {
                        "events": read_events(server.log, after),
                        "state": read_state(server.log),
                    }
                    self._send(json.dumps(payload), "application/json")
                elif parsed.path == "/api/state":
                    self._send(json.dumps(read_state(server.log)), "application/json")
                else:
                    self._send("not found", "text/plain; charset=utf-8", status=404)

            def do_POST(self) -> None:
                if urlparse(self.path).path != "/api/approve":
                    self._send("not found", "text/plain; charset=utf-8", status=404)
                    return
                length = int(self.headers.get("Content-Length", "0"))
                text = json.loads(self.rfile.read(length) or b"{}").get("text", "")
                event = server.approve(text)
                if event is None:
                    self._send(
                        '{"error": "no gate is waiting"}',
                        "application/json",
                        status=409,
                    )
                else:
                    self._send(json.dumps(event), "application/json")

            def _send(self, body: str, content_type: str, status: int = 200) -> None:
                data = body.encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args: object) -> None:
                return

        return Handler

    def approve(self, text: str) -> dict | None:
        """Append the gate event the page is waiting for, typed as the user's reply."""
        state = read_state(self.log)
        awaiting = state.pop("awaiting", None)
        if not awaiting:
            return None
        seq = (
            max((event.get("seq", 0) for event in read_events(self.log, 0)), default=0)
            + 1
        )
        event = {
            "seq": seq,
            "step": awaiting.get("step", 0),
            "stage": awaiting.get("stage", ""),
            "role": "user",
            "kind": "gate",
            "text": text,
            "gate": awaiting.get("gate", ""),
        }
        with self.log.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event) + "\n")
        self.log.with_suffix(".state.json").write_text(
            json.dumps(state), encoding="utf-8"
        )
        return event

    @property
    def port(self) -> int:
        return int(self.httpd.server_address[1])

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/"

    def start(self) -> ChatServer:
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        return self

    def stop(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
        if self.thread:
            self.thread.join(timeout=5)

    def __enter__(self) -> Self:
        return self.start()

    def __exit__(self, *exc: object) -> None:
        self.stop()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log", type=Path, required=True, help="runner JSONL log")
    parser.add_argument("--port", type=int, default=8770)
    parser.add_argument("--title", default=None)
    args = parser.parse_args()
    if not args.log.parent.is_dir():
        print(f"log directory missing: {args.log.parent}", file=sys.stderr)
        return 2
    server = ChatServer(args.log, args.port, args.title)
    print(f"chat view: {server.url}  (log: {args.log})", flush=True)
    try:
        server.httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.httpd.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
