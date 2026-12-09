#!/usr/bin/env python3
"""mdshine - preview markdown in the browser, with live reload.

Copyright (C) 2026 Shamil Habeeb Nelli

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
GNU General Public License for more details.
"""

import argparse
import html
import os
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

VERSION = "1.0.0"

# ---------------------------------------------------------------- renderer


def escape(text):
    return html.escape(text, quote=False)


def render_inline(text):
    """Inline markdown: code, bold, italic, images, links. Input is raw
    (unescaped) markdown for one span; output is safe HTML."""
    out = []
    i = 0
    n = len(text)
    while i < n:
        # inline code: `code`
        if text[i] == "`":
            j = text.find("`", i + 1)
            if j != -1:
                out.append("<code>" + escape(text[i + 1:j]) + "</code>")
                i = j + 1
                continue
        # image: ![alt](src)
        if text.startswith("![", i):
            m = re.match(r"!\[([^\]]*)\]\(([^)\s]+)\)", text[i:])
            if m:
                alt, src = m.group(1), m.group(2)
                out.append('<img src="%s" alt="%s">' % (escape(src), escape(alt)))
                i += m.end()
                continue
        # link: [text](url)
        if text[i] == "[":
            m = re.match(r"\[([^\]]+)\]\(([^)\s]+)\)", text[i:])
            if m:
                label, url = m.group(1), m.group(2)
                out.append('<a href="%s">%s</a>' % (escape(url), escape(label)))
                i += m.end()
                continue
        # bold: **text**
        if text.startswith("**", i):
            j = text.find("**", i + 2)
            if j != -1:
                out.append("<strong>" + escape(text[i + 2:j]) + "</strong>")
                i = j + 2
                continue
        # italic: *text* or _text_
        if text[i] in "*_":
            mark = text[i]
            j = text.find(mark, i + 1)
            if j != -1 and j > i + 1:
                out.append("<em>" + escape(text[i + 1:j]) + "</em>")
                i = j + 1
                continue
        out.append(escape(text[i]))
        i += 1
    return "".join(out)


def split_front_matter(source):
    """Return (meta, body). Meta holds simple 'key: value' pairs from a ---
    fenced block at the very start."""
    if not source.startswith("---"):
        return {}, source
    lines = source.split("\n")
    if lines[0].strip() != "---":
        return {}, source
    meta = {}
    for k in range(1, len(lines)):
        if lines[k].strip() == "---":
            return meta, "\n".join(lines[k + 1:])
        if ":" in lines[k]:
            key, val = lines[k].split(":", 1)
            meta[key.strip()] = val.strip()
    return {}, source


def is_table_sep(line):
    return bool(re.match(r"^\s*\|?[\s:|-]+\|[\s:|-]*$", line)) and "-" in line


def split_row(line):
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|"):
        line = line[:-1]
    return [cell.strip() for cell in line.split("|")]


def render_blocks(body):
    lines = body.split("\n")
    out = []
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        # fenced code block
        if stripped.startswith("```"):
            lang = stripped[3:].strip()
            i += 1
            code_lines = []
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1  # skip closing fence
            cls = ' class="lang-%s"' % escape(lang) if lang else ""
            out.append("<pre><code%s>%s</code></pre>"
                       % (cls, escape("\n".join(code_lines))))
            continue

        # heading
        m = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if m:
            level = len(m.group(1))
            out.append("<h%d>%s</h%d>"
                       % (level, render_inline(m.group(2)), level))
            i += 1
            continue

        # horizontal rule
        if re.match(r"^([-*_])\1{2,}$", stripped):
            out.append("<hr>")
            i += 1
            continue

        # blockquote (one or more > lines)
        if stripped.startswith(">"):
            quote = []
            while i < n and lines[i].strip().startswith(">"):
                quote.append(lines[i].strip().lstrip(">").strip())
                i += 1
            out.append("<blockquote><p>%s</p></blockquote>"
                       % render_inline(" ".join(quote)))
            continue

        # table: header row, separator row, body rows
        if "|" in line and i + 1 < n and is_table_sep(lines[i + 1]):
            header = split_row(line)
            i += 2
            rows = []
            while i < n and "|" in lines[i] and lines[i].strip():
                rows.append(split_row(lines[i]))
                i += 1
            thead = "".join("<th>%s</th>" % render_inline(c) for c in header)
            body_rows = "".join(
                "<tr>" + "".join("<td>%s</td>" % render_inline(c) for c in r) + "</tr>"
                for r in rows)
            out.append("<table><thead><tr>%s</tr></thead><tbody>%s</tbody></table>"
                       % (thead, body_rows))
            continue

        # unordered list
        if re.match(r"^[-*+]\s+", stripped):
            items = []
            while i < n and re.match(r"^[-*+]\s+", lines[i].strip()):
                items.append(re.sub(r"^[-*+]\s+", "", lines[i].strip()))
                i += 1
            lis = "".join("<li>%s</li>" % render_inline(x) for x in items)
            out.append("<ul>%s</ul>" % lis)
            continue

        # ordered list
        if re.match(r"^\d+[.)]\s+", stripped):
            items = []
            while i < n and re.match(r"^\d+[.)]\s+", lines[i].strip()):
                items.append(re.sub(r"^\d+[.)]\s+", "", lines[i].strip()))
                i += 1
            lis = "".join("<li>%s</li>" % render_inline(x) for x in items)
            out.append("<ol>%s</ol>" % lis)
            continue

        # paragraph: gather until a blank line
        para = [stripped]
        i += 1
        while i < n and lines[i].strip() and not re.match(
                r"^(#{1,6}\s|```|>|[-*+]\s|\d+[.)]\s)", lines[i].strip()):
            para.append(lines[i].strip())
            i += 1
        out.append("<p>%s</p>" % render_inline(" ".join(para)))

    return "\n".join(out)


def render_markdown(source):
    """Full markdown document -> (title, body HTML)."""
    meta, body = split_front_matter(source)
    title = meta.get("title", "")
    if not title:
        for line in body.split("\n"):
            m = re.match(r"^#\s+(.*)$", line.strip())
            if m:
                title = re.sub(r"[*_`]", "", m.group(1)).strip()
                break
    return title, render_blocks(body)


# ---------------------------------------------------------------- page shell

PAGE_CSS = """
:root { --fg:#1f2430; --muted:#6b7280; --line:#e5e7eb; --accent:#0f766e;
        --code-bg:#f4f5f7; --bg:#ffffff; }
* { box-sizing:border-box; }
body { margin:0; background:var(--bg); color:var(--fg);
       font:16px/1.65 -apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif; }
.mdshine-wrap { max-width:820px; margin:0 auto; padding:48px 24px 96px; }
h1,h2,h3,h4,h5,h6 { line-height:1.3; margin:1.6em 0 .6em; }
h1 { padding-bottom:.3em; border-bottom:2px solid var(--line); }
h2 { padding-bottom:.25em; border-bottom:1px solid var(--line); }
a { color:var(--accent); text-decoration:none; }
a:hover { text-decoration:underline; }
code { background:var(--code-bg); padding:.15em .4em; border-radius:6px;
       font:14px ui-monospace,SFMono-Regular,Menlo,Consolas,monospace; }
pre { background:var(--code-bg); padding:16px; border-radius:10px;
      overflow-x:auto; }
pre code { background:none; padding:0; }
blockquote { margin:1em 0; padding:.2em 1em; color:var(--muted);
             border-left:4px solid var(--accent); background:#f8fafc; }
table { border-collapse:collapse; width:100%; margin:1em 0; }
th,td { border:1px solid var(--line); padding:.5em .8em; text-align:left; }
th { background:var(--code-bg); }
img { max-width:100%; }
hr { border:none; border-top:2px solid var(--line); margin:2em 0; }
.mdshine-badge { position:fixed; bottom:10px; right:14px; font-size:12px;
                 color:var(--muted); opacity:.7; }
"""

LIVE_JS = """
<script>
(function () {
  var stamp = null;
  async function poll() {
    try {
      var r = await fetch("/__mtime", {cache: "no-store"});
      var t = await r.text();
      if (stamp === null) stamp = t;
      else if (t !== stamp) location.reload();
    } catch (e) {}
    setTimeout(poll, 800);
  }
  poll();
})();
</script>
"""


def build_page(title, body_html, live):
    head_title = escape(title) if title else "mdshine"
    js = LIVE_JS if live else ""
    badge = ('<div class="mdshine-badge">rendered by mdshine%s</div>'
             % (" · live" if live else ""))
    return ("<!doctype html><html><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            "<title>%s</title><style>%s</style></head><body>"
            "<div class=\"mdshine-wrap\">%s</div>%s%s</body></html>"
            % (head_title, PAGE_CSS, body_html, badge, js))


def render_file(path, live):
    with open(path, "r", encoding="utf-8") as fh:
        source = fh.read()
    title, body = render_markdown(source)
    if not title:
        title = os.path.basename(path)
    return build_page(title, body, live)


# ---------------------------------------------------------------- server


def mtime_of(path):
    try:
        return str(os.path.getmtime(path))
    except OSError:
        return "missing"


def make_handler(path):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):  # quiet
            pass

        def _send(self, body, content_type="text/html; charset=utf-8", status=200):
            data = body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            route = self.path.split("?", 1)[0]
            if route == "/":
                try:
                    self._send(render_file(path, live=True))
                except OSError as exc:
                    self._send("<h1>mdshine</h1><p>cannot read %s</p>"
                               % escape(str(exc)), status=500)
            elif route == "/__mtime":
                self._send(mtime_of(path), content_type="text/plain")
            else:
                self._send("not found", content_type="text/plain", status=404)

    return Handler


def serve(path, host, port):
    server = ThreadingHTTPServer((host, port), make_handler(path))
    url = "http://%s:%d/" % (host, port)
    print("mdshine %s serving %s" % (VERSION, path))
    print(url + "  (Ctrl+C to stop, reloads on save)")
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        print("\nstopped")
        server.shutdown()


# ---------------------------------------------------------------- cli


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="mdshine",
        description="preview a markdown file in the browser with live reload, "
                    "or export it as one self-contained HTML file")
    parser.add_argument("file", help="markdown file to preview")
    parser.add_argument("--host", default="127.0.0.1", help="bind host (default 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8017, help="port (default 8017)")
    parser.add_argument("--export", metavar="OUT.html",
                        help="write a standalone HTML file instead of serving")
    parser.add_argument("--version", action="version", version=VERSION)
    args = parser.parse_args(argv)

    if not os.path.isfile(args.file):
        print("mdshine: no such file: %s" % args.file, file=sys.stderr)
        return 1

    if args.export:
        page = render_file(args.file, live=False)
        with open(args.export, "w", encoding="utf-8") as fh:
            fh.write(page)
        print("mdshine: wrote %s" % args.export)
        return 0

    try:
        serve(args.file, args.host, args.port)
    except OSError as exc:
        print("mdshine: cannot bind %s:%d (%s). Try --port."
              % (args.host, args.port, exc.strerror or exc), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
