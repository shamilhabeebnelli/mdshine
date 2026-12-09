<p align="center">
  <img src="logo.svg" alt="mdshine logo" width="140">
</p>

<h1 align="center">mdshine</h1>

<p align="center">Preview markdown in the browser with live reload. One Python file, zero dependencies.</p>

## Why

Every markdown previewer I tried wanted a Node install, an Electron download or
a plugin for an editor I don't use. mdshine is a single Python file with no
dependencies: point it at a `.md` file, it opens a page in your browser, and
the page reloads itself every time you save.

## Install

```
git clone https://github.com/shamilhabeebnelli/mdshine
cd mdshine
chmod +x mdshine.py
```

Needs Python 3.8 or newer. Nothing else - no pip install, no virtualenv.

## Usage

```
python3 mdshine.py README.md            # serve at http://127.0.0.1:8017/
python3 mdshine.py notes.md --port 9000 # pick a port
python3 mdshine.py spec.md --export spec.html   # one self-contained HTML file
```

While it serves, the page polls a tiny `__mtime` endpoint and reloads when the
file changes, so you can keep your editor and browser side by side. The export
mode writes a single HTML file with all styling inline - no JavaScript, no
network, good for sending to people.

## What it renders

Headings, **bold**, *italic*, `inline code`, fenced code blocks with the
language kept as a CSS class, bullet and numbered lists, tables, blockquotes,
images, links and horizontal rules. A `title:` line in YAML front matter (or
the first `# heading`) becomes the page title. Everything is HTML-escaped
before styling is applied, so a markdown file can't inject markup into the
page.

## How it works

The renderer is about 200 lines of line-based parsing in the file itself -
read it, it's meant to be readable. The server is `http.server` from the
standard library with two routes: `/` renders the file fresh on every load,
`/__mtime` answers the file's modification time for the reload check.

## Tests

```
python3 test_mdshine.py
```

24 unit tests cover the inline and block renderers, HTML escaping, front
matter, export and the mtime endpoint logic.

## License

GPL-3.0-or-later and LGPL-3.0-or-later, see [COPYING](COPYING) and
[COPYING.lesser](COPYING.lesser). Copyright (C) 2026 Shamil Habeeb Nelli.
