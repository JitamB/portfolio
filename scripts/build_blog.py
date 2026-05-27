#!/usr/bin/env python3
"""Regenerate the blog index card list in blog.html from the posts/ folder.

For each posts/*.html file it reads the title, date, tags and excerpt straight
out of the post, computes read time from the article body word count (and writes
that value back into the post), then rewrites everything between the
<!-- POSTS:START --> / <!-- POSTS:END --> markers in blog.html, newest first.

Runs on stdlib only, so it works locally and in CI with no dependencies.
"""

import html
import math
import re
import shutil
import subprocess
import sys
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POSTS_DIR = ROOT / "posts"
BLOG_FILE = ROOT / "blog.html"
WORDS_PER_MIN = 150
DATE_FORMATS = ("%B %d, %Y", "%b %d, %Y")


VOID_ELEMENTS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}

class PostParser(HTMLParser):
    """Pulls title, date, tags and body word count out of a post file."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = None
        self.date = None
        self.tags = []
        self.body_words = 0
        self._capture = None  # 'title' | 'date' | 'tag'
        self._body_depth = 0  # >0 means we're inside .post-body

    def handle_starttag(self, tag, attrs):
        classes = dict(attrs).get("class", "").split()
        if self._body_depth > 0 and tag not in VOID_ELEMENTS:
            self._body_depth += 1
        if "post-body" in classes:
            self._body_depth = 1
        if tag == "h1" and self.title is None and self._body_depth == 0:
            self._capture = "title"
        elif "post-date" in classes and self.date is None:
            self._capture = "date"
        elif "post-tag" in classes:
            self._capture = "tag"
            self.tags.append("")

    def handle_endtag(self, tag):
        if self._body_depth > 0 and tag not in VOID_ELEMENTS:
            self._body_depth -= 1
        self._capture = None

    def handle_data(self, data):
        if self._body_depth > 0:
            self.body_words += len(data.split())
        if self._capture == "title":
            self.title = (self.title or "") + data
        elif self._capture == "date":
            self.date = (self.date or "") + data
        elif self._capture == "tag":
            self.tags[-1] += data


def ignored_paths(paths):
    """Return the subset of paths that git ignores (treated as drafts)."""
    if not paths or not shutil.which("git"):
        return set()
    try:
        result = subprocess.run(
            ["git", "check-ignore", *(str(p) for p in paths)],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
    except OSError:
        return set()
    if result.returncode not in (0, 1):  # 0 = some ignored, 1 = none, else error
        return set()
    return {Path(line).resolve() for line in result.stdout.splitlines() if line.strip()}


def parse_date(value):
    value = (value or "").strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    return datetime.min


def extract_excerpt(source):
    match = re.search(r'<meta\s+name="description"\s+content="([^"]*)"', source)
    if not match:
        return ""
    return " ".join(html.unescape(match.group(1)).split())


def read_time(words):
    return f"{max(1, math.ceil(words / WORDS_PER_MIN))} min read"


def collect_post(path):
    source = path.read_text(encoding="utf-8")
    parser = PostParser()
    parser.feed(source)

    rt = read_time(parser.body_words)
    updated = re.sub(
        r'(<span class="post-readtime">)[^<]*(</span>)',
        lambda m: m.group(1) + rt + m.group(2),
        source,
        count=1,
    )
    if updated != source:
        path.write_text(updated, encoding="utf-8")

    return {
        "file": path.name,
        "title": (parser.title or path.stem).strip(),
        "date": (parser.date or "").strip(),
        "date_sort": parse_date(parser.date),
        "tags": [t.strip() for t in parser.tags if t.strip()],
        "excerpt": extract_excerpt(source),
        "readtime": rt,
    }


def esc(text):
    # Text content (not attributes) — quotes don't need escaping.
    return html.escape(text, quote=False)


def render_card(post):
    tags = "\n".join(
        f'          <span class="post-tag">{esc(t)}</span>' for t in post["tags"]
    )
    tags_block = f'        <div class="post-tags">\n{tags}\n        </div>\n' if tags else ""
    return (
        f'      <a href="posts/{post["file"]}" class="post-card reveal">\n'
        f'        <div class="post-meta">\n'
        f'          <span class="post-date">{esc(post["date"])}</span>\n'
        f'          <span class="post-readtime">{post["readtime"]}</span>\n'
        f'        </div>\n'
        f'        <h2 class="post-title">{esc(post["title"])}</h2>\n'
        f'        <p class="post-excerpt">{esc(post["excerpt"])}</p>\n'
        f'{tags_block}'
        f'        <span class="post-readmore">Read more &rarr;</span>\n'
        f'      </a>'
    )


def main():
    candidates = sorted(POSTS_DIR.glob("*.html"))
    drafts = ignored_paths(candidates)
    published = [p for p in candidates if p.resolve() not in drafts]

    posts = sorted(
        (collect_post(p) for p in published),
        key=lambda post: post["date_sort"],
        reverse=True,
    )

    if posts:
        cards = "\n\n".join(render_card(p) for p in posts)
    else:
        cards = '      <p class="blog-empty">No posts yet — check back soon.</p>'

    blog = BLOG_FILE.read_text(encoding="utf-8")
    block = f"<!-- POSTS:START -->\n{cards}\n      <!-- POSTS:END -->"
    new_blog, count = re.subn(
        r"<!-- POSTS:START -->.*?<!-- POSTS:END -->",
        lambda _: block,
        blog,
        flags=re.DOTALL,
    )
    if count == 0:
        sys.exit("error: POSTS:START / POSTS:END markers not found in blog.html")

    if new_blog != blog:
        BLOG_FILE.write_text(new_blog, encoding="utf-8")

    print(f"Built blog index with {len(posts)} post(s):")
    for p in posts:
        print(f"  - {p['file']}: \"{p['title']}\" ({p['readtime']})")
    if drafts:
        print(f"Skipped {len(drafts)} gitignored draft(s): " + ", ".join(sorted(d.name for d in drafts)))


if __name__ == "__main__":
    main()
