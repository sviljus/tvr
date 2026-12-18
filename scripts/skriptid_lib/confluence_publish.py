"""Publish a Markdown guide (mdBook SUMMARY.md order) to Confluence as a navigable, numbered page tree.

Everything project specific is a parameter (flag or CONFLUENCE_* environment variable); the token only
comes from CONFLUENCE_TOKEN, never from the command line. Dry run is the default (--publish writes).
Idempotent: existing pages are updated (version + 1). Stale numbered pages are trashed only with --prune.

SUMMARY.md contract: list items before the first '# Heading' sit at the root; each '# Heading' is a
section page (restrict with --sections); nested list items become child pages in reading order.
Needs pandoc; Mermaid diagrams are rendered with `npx @mermaid-js/mermaid-cli` unless --no-mermaid.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

LINK_ITEM = re.compile(r"^(?P<indent>\s*)- \[(?P<title>[^\]]+)\]\((?P<path>[^)]+)\)")
ENTITIES = (("&gt;", ">"), ("&lt;", "<"), ("&quot;", '"'), ("&#39;", "'"), ("&amp;", "&"))
RETRY_CODES = (429, 500, 502, 503, 504)


class PublishError(Exception):
    """A request failed or a safety rule refused it; the message is shown to the user."""


def env_default(name, fallback):
    return os.environ.get("CONFLUENCE_" + name, fallback)


def build_parser():
    parser = argparse.ArgumentParser(
        prog="confluence_publish.py",
        description="Avalda Markdown-juhend Confluence'i lehepuuna. Vaikimisi kuivjooks; token tuleb CONFLUENCE_TOKEN-ist.",
    )
    parser.add_argument("--base", default=env_default("BASE", ""), help="Confluence'i baas-URL (nõutud)")
    parser.add_argument("--space", default=env_default("SPACE", ""), help="ruumi võti (nõutud)")
    parser.add_argument("--root-id", default=env_default("ROOT_ID", ""), help="püsiva juurlehe id (nõutud)")
    parser.add_argument("--title-prefix", default=env_default("TITLE_PREFIX", ""), help="numbreeritud lehtede eesliide (nõutud)")
    parser.add_argument("--docs-dir", default=env_default("DOCS_DIR", "docs"))
    parser.add_argument("--summary", default=env_default("SUMMARY", "SUMMARY.md"), help="SUMMARY.md tee docs-dir'i suhtes")
    parser.add_argument("--sections", nargs="*", default=None, help="avaldatavad '# ' pealkirjad; vaikimisi kõik")
    parser.add_argument("--source-note", default=env_default("SOURCE_NOTE", ""), help="juurlehe lühikirjeldus (HTML-vaba tekst)")
    parser.add_argument("--media-dir", default=env_default("MEDIA_DIR", "build/confluence-media"))
    parser.add_argument("--no-mermaid", action="store_true", help="Mermaid jääb koodiplokiks")
    parser.add_argument("--force-images", action="store_true", help="asenda olemasolevad manused")
    parser.add_argument("--prune", action="store_true", help="tõsta prügikasti vanad numbreeritud lehed, mida SUMMARY enam ei sisalda")
    parser.add_argument("--publish", action="store_true", help="kirjuta Confluence'i (vaikimisi kuivjooks)")
    return parser


def unescape(text):
    for entity, char in ENTITIES:
        text = text.replace(entity, char)
    return text


class Wiki:
    """Thin REST client. `opener` and `sleep` are injectable so tests never touch the network."""

    def __init__(self, base, space, token, dry_run, opener=urllib.request.urlopen, sleep=time.sleep):
        self.base, self.space, self.token, self.dry_run = base.rstrip("/"), space, token, dry_run
        self.opener, self.sleep = opener, sleep

    def api(self, method, path, data=None, headers=None, raw=False, tries=4):
        url = path if path.startswith("http") else f"{self.base}{path}"
        head = {"Authorization": f"Bearer {self.token}"}
        body = data
        if data is not None and not raw:
            head["Content-Type"] = "application/json"
            body = json.dumps(data).encode()
        head.update(headers or {})
        for attempt in range(tries):
            request = urllib.request.Request(url, data=body, method=method, headers=head)
            try:
                with self.opener(request, timeout=120) as response:
                    text = response.read().decode()
                    return json.loads(text) if text else {}
            except urllib.error.HTTPError as error:
                if error.code in RETRY_CODES and attempt < tries - 1:
                    self.sleep(2 * (attempt + 1))
                    continue
                raise PublishError(f"{method} {path} -> {error.code}") from None
            except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
                if attempt < tries - 1:
                    self.sleep(2 * (attempt + 1))
                    continue
                raise PublishError(f"{method} {path} -> {error}") from None
        raise PublishError(f"{method} {path} -> no attempts were made")

    def get_page(self, page_id):
        return self.api("GET", f"/rest/api/content/{page_id}?expand=version,space")

    def find_page(self, title):
        found = self.api("GET", f"/rest/api/content?spaceKey={self.space}&title={urllib.parse.quote(title)}&expand=version")
        results = found.get("results", [])
        return results[0] if results else None

    def upsert(self, title, body, parent_id):
        existing = self.find_page(title)
        payload = {"type": "page", "title": title, "space": {"key": self.space},
                   "body": {"storage": {"value": body, "representation": "storage"}}}
        if parent_id:
            payload["ancestors"] = [{"id": str(parent_id)}]
        if existing:
            payload["version"] = {"number": existing["version"]["number"] + 1, "minorEdit": True}
            if not self.dry_run:
                self.api("PUT", f"/rest/api/content/{existing['id']}", payload)
            return existing["id"]
        if self.dry_run:
            return "DRY-" + hashlib.md5(title.encode()).hexdigest()[:8]
        return self.api("POST", "/rest/api/content", payload)["id"]

    def descendants(self, page_id):
        found = self.api("GET", f"/rest/api/content/{page_id}/descendant/page?limit=300")
        return found.get("results", [])

    def attachments(self, page_id):
        if self.dry_run or str(page_id).startswith("DRY-"):
            return {}
        found = self.api("GET", f"/rest/api/content/{page_id}/child/attachment?limit=200")
        return {a["title"]: a["id"] for a in found.get("results", [])}

    def upload(self, page_id, file_path, name):
        if self.dry_run or str(page_id).startswith("DRY-"):
            return
        ctype = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".svg": "image/svg+xml"}.get(
            file_path.suffix.lower(), "application/octet-stream")
        boundary = "----publish" + hashlib.md5(name.encode()).hexdigest()[:12]
        body = b"".join([
            f"--{boundary}\r\n".encode(),
            f'Content-Disposition: form-data; name="file"; filename="{name}"\r\n'.encode(),
            f"Content-Type: {ctype}\r\n\r\n".encode(),
            file_path.read_bytes(),
            f"\r\n--{boundary}--\r\n".encode(),
        ])
        self.api("POST", f"/rest/api/content/{page_id}/child/attachment", data=body, raw=True,
                 headers={"X-Atlassian-Token": "no-check", "Content-Type": f"multipart/form-data; boundary={boundary}"})

    def delete(self, page_id):
        if not self.dry_run:
            self.api("DELETE", f"/rest/api/content/{page_id}")


def parse_summary(text, sections=None):
    """Return the nested page tree [{title, path, children}] in SUMMARY.md order."""
    tree, section, stack = [], None, []
    skipping = False
    for line in text.splitlines():
        heading = re.match(r"^# (.+)$", line)
        if heading:
            name = heading.group(1).strip()
            stack = []
            skipping = sections is not None and name not in sections
            section = None if skipping else {"title": name, "path": None, "children": []}
            if section:
                tree.append(section)
            continue
        match = LINK_ITEM.match(line)
        if not match or skipping:
            continue
        indent = len(match.group("indent").replace("\t", "  "))
        node = {"title": match.group("title").strip(), "path": match.group("path").strip(), "children": []}
        while stack and stack[-1][0] >= indent:
            stack.pop()
        siblings = stack[-1][1]["children"] if stack else (section["children"] if section else tree)
        siblings.append(node)
        stack.append((indent, node))
    return tree


def flatten(tree, prefix):
    """Depth-first, reading order: ([{num,title,name,path,parent_num}], {relative path: page title})."""
    pages = []

    def walk(node, parent_num):
        num = len(pages) + 1
        pages.append({"num": num, "title": f"{prefix} {num:02d} · {node['title']}", "name": node["title"],
                      "path": node["path"], "parent_num": parent_num})
        for child in node["children"]:
            walk(child, num)

    for node in tree:
        walk(node, None)
    return pages, {p["path"]: p["title"] for p in pages if p["path"]}


def code_macro(language, code):
    return ('<ac:structured-macro ac:name="code">'
            f'<ac:parameter ac:name="language">{language}</ac:parameter>'
            f"<ac:plain-text-body><![CDATA[{code}]]></ac:plain-text-body></ac:structured-macro>")


def page_link(title, text):
    return (f'<ac:link><ri:page ri:content-title="{title}" />'
            f"<ac:plain-text-link-body><![CDATA[{text}]]></ac:plain-text-link-body></ac:link>")


def nav_footer(prev_page, next_page):
    left = f"⬅ <strong>Eelmine:</strong> {page_link(prev_page['title'], prev_page['name'])}" if prev_page else ""
    right = f"<strong>Järgmine:</strong> {page_link(next_page['title'], next_page['name'])} ➡" if next_page else ""
    return ('<hr /><table><colgroup><col /><col /></colgroup><tbody><tr>'
            f'<td>{left}</td><td style="text-align: right;">{right}</td></tr></tbody></table>')


def to_storage(html, md_dir, docs_dir, titles, render_mermaid):
    """Turn pandoc HTML into Confluence storage format; return (body, [(attachment name, file)])."""
    attachments = []

    def mermaid_sub(match):
        code = unescape(match.group(1))
        name = f"diagram-{hashlib.md5(code.encode()).hexdigest()[:10]}.svg"
        svg = render_mermaid(code, name) if render_mermaid else None
        if svg is None:
            return code_macro("text", code)
        attachments.append((name, svg))
        return f'<ac:image ac:align="center"><ri:attachment ri:filename="{name}" /></ac:image>'

    html = re.sub(r'<pre class="mermaid"><code>(.*?)</code></pre>', mermaid_sub, html, flags=re.DOTALL)

    def code_sub(match):
        language = (match.group("lang") or "text").strip().split()[0] if (match.group("lang") or "").strip() else "text"
        language = {"sh": "bash", "shell": "bash", "js": "javascript", "yml": "yaml"}.get(language, language)
        return code_macro(language, unescape(match.group("code")))

    html = re.sub(r'<pre(?:\s+class="(?P<lang>[^"]*)")?><code(?:\s+class="[^"]*")?>(?P<code>.*?)</code></pre>',
                  code_sub, html, flags=re.DOTALL)

    def image_sub(match):
        src, alt = match.group("src"), match.group("alt") or ""
        if src.startswith("http"):
            return match.group(0)
        file = (md_dir / src).resolve()
        if not file.exists():
            return ""
        flat = src.replace("images/", "").replace("/", "__")
        attachments.append((flat, file))
        extra = f' ac:title="{alt}" ac:alt="{alt}"' if alt else ""
        return f'<ac:image ac:align="center"{extra}><ri:attachment ri:filename="{flat}" /></ac:image>'

    html = re.sub(r'<img src="(?P<src>[^"]+)"(?:\s+alt="(?P<alt>[^"]*)")?\s*/?>', image_sub, html)
    html = re.sub(r"<p>\s*(<ac:image\b.*?</ac:image>)\s*</p>", r"\1", html, flags=re.DOTALL)

    def link_sub(match):
        href = match.group("href")
        text = re.sub(r"<[^>]+>", "", match.group("text")).strip() or href
        if href.startswith(("http://", "https://", "#", "mailto:")):
            return match.group(0)
        candidate = (md_dir / href.split("#")[0]).resolve()
        try:
            rel = str(candidate.relative_to(docs_dir.resolve()))
        except ValueError:
            rel = href.split("#")[0].lstrip("./")
        base = rel.split("/")[-1]
        target = titles.get(rel) or next((v for k, v in titles.items() if k.endswith("/" + base) or k == base), None)
        return page_link(target, text) if target else text

    html = re.sub(r'<a href="(?P<href>[^"]+)"[^>]*>(?P<text>.*?)</a>', link_sub, html, flags=re.DOTALL)
    html = re.sub(r"^\s*<h1[^>]*>.*?</h1>\s*", "", html, count=1, flags=re.DOTALL)
    return html, attachments


def pandoc(md_path):
    done = subprocess.run(["pandoc", str(md_path), "-f", "gfm", "-t", "html", "--wrap=none", "--syntax-highlighting=none"],
                          capture_output=True, text=True)
    if done.returncode != 0:
        raise PublishError(f"pandoc ebaõnnestus ({md_path}): {done.stderr.strip()[:200]}")
    return done.stdout


def mermaid_renderer(media_dir, out=print):
    """Return render(code, name) -> svg Path or None (None = keep a code block)."""
    def render(code, name):
        svg = media_dir / name
        if svg.exists():
            return svg
        media_dir.mkdir(parents=True, exist_ok=True)
        source = svg.with_suffix(".mmd")
        source.write_text(code)
        config = media_dir / "puppeteer.json"
        config.write_text('{"args":["--no-sandbox"]}')
        done = subprocess.run(["npx", "--yes", "@mermaid-js/mermaid-cli", "-i", str(source), "-o", str(svg),
                               "-b", "transparent", "-p", str(config)], capture_output=True, text=True)
        source.unlink(missing_ok=True)
        if done.returncode != 0:
            out(f"      ! mermaid ebaõnnestus: {done.stderr.strip()[:120]}")
            return None
        return svg
    return render


def publish(args, wiki, convert=pandoc, render_mermaid=None, out=print):
    for label, value in (("--base", args.base), ("--space", args.space), ("--root-id", args.root_id),
                         ("--title-prefix", args.title_prefix)):
        if not value:
            raise PublishError(f"{label} on nõutud (lipp või CONFLUENCE_* keskkonnamuutuja)")
    docs = Path(args.docs_dir)
    summary = docs / args.summary
    if not summary.is_file():
        raise PublishError(f"Puudub {summary}")
    pages, titles = flatten(parse_summary(summary.read_text(encoding="utf-8"), args.sections), args.title_prefix)
    if not pages:
        raise PublishError("SUMMARY.md ei andnud ühtegi lehte (0 lehte = viga, mitte edu)")

    root = wiki.get_page(args.root_id)
    if root.get("space", {}).get("key") != args.space:
        raise PublishError(f"Juurleht {args.root_id} ei asu ruumis {args.space}")
    root_title = root["title"]
    out(f"==> Juurleht: {root_title}" + ("" if args.publish else "  [kuivjooks]"))
    note = f"<p>{args.source_note}</p>" if args.source_note else ""
    root_body = note + ('<p><ac:structured-macro ac:name="children"><ac:parameter ac:name="all">true</ac:parameter>'
                        '<ac:parameter ac:name="sort">title</ac:parameter></ac:structured-macro></p>')
    wiki.upsert(root_title, root_body, None)

    ids, keep = {}, {root_title}
    for index, page in enumerate(pages):
        keep.add(page["title"])
        parent = ids.get(page["parent_num"], args.root_id)
        if page["path"] is None:
            body = ('<p>Selle jaotise peatükid:</p><p><ac:structured-macro ac:name="children">'
                    '<ac:parameter ac:name="sort">title</ac:parameter></ac:structured-macro></p>')
            attachments = []
        else:
            md = docs / page["path"]
            body, attachments = to_storage(convert(md), md.parent, docs, titles, render_mermaid)
        body += nav_footer(pages[index - 1] if index else None, pages[index + 1] if index + 1 < len(pages) else None)
        out(f"==> {page['title']}" + (f"  ({page['path']})" if page["path"] else "  [jaotis]"))
        page_id = wiki.upsert(page["title"], body or "<p></p>", parent)
        ids[page["num"]] = page_id
        have = wiki.attachments(page_id)
        for name, file in attachments:
            if name in have and not args.force_images:
                continue
            if name in have:
                wiki.delete(have[name])
            out(f"    + manus {name}")
            wiki.upload(page_id, file, name)
        if attachments and args.publish:
            wiki.upsert(page["title"], body, parent)

    if args.prune and args.publish:
        stale_re = re.compile(rf"^{re.escape(args.title_prefix)} \d\d · ")
        for child in wiki.descendants(args.root_id):
            if stale_re.match(child["title"]) and child["title"] not in keep:
                out(f"    – prügikasti: {child['title']}")
                wiki.delete(child["id"])
    out(f"Valmis. {wiki.base}/pages/viewpage.action?pageId={args.root_id}" if args.publish else "[kuivjooks] valmis, midagi ei kirjutatud")
    return 0


def main(argv, env=None, wiki_factory=Wiki, out=print):
    env = os.environ if env is None else env
    args = build_parser().parse_args(argv)
    token = env.get("CONFLUENCE_TOKEN", "")
    try:
        if not token:
            raise PublishError("CONFLUENCE_TOKEN puudub (keskkonnamuutuja; tokenit ei anta käsureal ega kirjutata logisse)")
        wiki = wiki_factory(args.base, args.space, token, not args.publish)
        render = None if args.no_mermaid else mermaid_renderer(Path(args.media_dir), out)
        return publish(args, wiki, convert=pandoc, render_mermaid=render, out=out)
    except PublishError as error:
        print(f"VIGA: {error}", file=sys.stderr)
        return 1
