#!/usr/bin/env python3
"""Local site checks. Run: python scripts/check.py

Checks, per the build spec:
  1. every page has a non-empty <title> and meta description
  2. HTML passes a structural validator pass (balanced tags, duplicate ids,
     lang attribute, exactly one h1 and one main, alt text on images)
  3. every internal link and asset reference resolves (including #fragments)
  4. the GitHub Actions workflow YAML parses (PyYAML if available, with a
     structural fallback so the check never silently passes on nothing)
  5. the waitlist fallback is present in the static HTML whenever the
     Supabase config is empty, and site/config.js matches site.config.json
  6. no unexpanded {{TOKENS}} left in the built output
  7. every page carries a JSON-LD block that parses, with schema.org
     context and non-empty name + description
  8. site/llms.txt and site/agents.json exist; llms.txt references
     agents.json and its links resolve; agents.json parses and every tool
     carries a name, a summary, and a shipped/planned status
  9. spellcheck over every page's rendered text plus llms.txt and
     agents.json (pyspellchecker + scripts/spelling-allow.txt; a curated
     misspelling sweep is the fallback so the check never passes on nothing)

Exit code 0 = all green. Any failure prints a file-and-line diagnosis.
"""
from __future__ import annotations

import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, unquote

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"

EXPECTED_PAGES = [
    SITE / "index.html",
    SITE / "how-it-works" / "index.html",
    SITE / "principles" / "index.html",
    SITE / "privacy" / "index.html",
    SITE / "research" / "index.html",
    SITE / "open-source" / "index.html",
    SITE / "waitlist" / "index.html",
]

VOID_ELEMENTS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
}

problems: list[str] = []


def problem(msg: str) -> None:
    problems.append(msg)


class PageAudit(HTMLParser):
    """Structural validator: tag balance, ids, title/description, links."""

    def __init__(self, path: Path):
        super().__init__(convert_charrefs=True)
        self.path = path
        self.stack: list[tuple[str, int]] = []
        self.ids: dict[str, int] = {}
        self.links: list[tuple[str, int]] = []
        self.title_text = ""
        self.meta_description = None
        self.lang = None
        self.h1_count = 0
        self.main_count = 0
        self.in_title = False
        self.text_parts: list[str] = []
        self.jsonld_blocks: list[str] = []
        self._script_depth = 0
        self._in_jsonld = False
        self._jsonld_buf: list[str] = []

    def rel(self) -> str:
        return str(self.path.relative_to(ROOT))

    def handle_starttag(self, tag, attrs):
        line = self.getpos()[0]
        attrs = dict(attrs)
        if tag == "html":
            self.lang = attrs.get("lang")
        if tag == "title":
            self.in_title = True
        if tag == "h1":
            self.h1_count += 1
        if tag == "main":
            self.main_count += 1
        if tag == "meta" and attrs.get("name") == "description":
            self.meta_description = (attrs.get("content") or "").strip()
        if tag in ("script", "style"):
            self._script_depth += 1
            if tag == "script" and attrs.get("type") == "application/ld+json":
                self._in_jsonld = True
                self._jsonld_buf = []
        for text_attr in ("alt", "aria-label"):
            if attrs.get(text_attr):
                self.text_parts.append(attrs[text_attr])
        if "id" in attrs:
            key = attrs["id"]
            if key in self.ids:
                problem(f"{self.rel()}:{line}: duplicate id \"{key}\" (first at line {self.ids[key]})")
            else:
                self.ids[key] = line
        for attr in ("href", "src"):
            if attr in attrs and attrs[attr] is not None:
                self.links.append((attrs[attr], line))
        if tag == "img" and not (attrs.get("alt") or "").strip() and attrs.get("role") != "presentation":
            problem(f"{self.rel()}:{line}: <img> without alt text")
        if tag not in VOID_ELEMENTS:
            self.stack.append((tag, line))

    def handle_startendtag(self, tag, attrs):
        # self-closing (SVG etc.) — audit attributes, never push on the stack.
        # Restore script/jsonld state too: a self-closing <script/> has no
        # content, and a leaked _script_depth would silently exclude all
        # following page text from the spellcheck corpus.
        stack_before = list(self.stack)
        script_depth_before = self._script_depth
        in_jsonld_before = self._in_jsonld
        self.handle_starttag(tag, attrs)
        if tag not in VOID_ELEMENTS:
            self.stack = stack_before
        self._script_depth = script_depth_before
        self._in_jsonld = in_jsonld_before

    def handle_endtag(self, tag):
        line = self.getpos()[0]
        if tag in VOID_ELEMENTS:
            return
        if tag == "title":
            self.in_title = False
        if tag in ("script", "style") and self._script_depth:
            self._script_depth -= 1
            if tag == "script" and self._in_jsonld:
                self.jsonld_blocks.append("".join(self._jsonld_buf))
                self._in_jsonld = False
        if not self.stack:
            problem(f"{self.rel()}:{line}: closing </{tag}> with no open tag")
            return
        open_tag, open_line = self.stack.pop()
        if open_tag != tag:
            problem(
                f"{self.rel()}:{line}: closing </{tag}> but innermost open tag is "
                f"<{open_tag}> from line {open_line}"
            )
            # resync: unwind to the matching open tag if it exists
            while self.stack and self.stack[-1][0] != tag:
                self.stack.pop()
            if self.stack:
                self.stack.pop()

    def handle_data(self, data):
        if self.in_title:
            self.title_text += data
        if self._in_jsonld:
            self._jsonld_buf.append(data)
        elif self._script_depth == 0:
            self.text_parts.append(data)

    def finish(self):
        for tag, line in self.stack:
            problem(f"{self.rel()}: <{tag}> opened at line {line} never closed")
        if not self.title_text.strip():
            problem(f"{self.rel()}: missing or empty <title>")
        if self.meta_description is None:
            problem(f"{self.rel()}: missing meta description")
        elif not self.meta_description:
            problem(f"{self.rel()}: empty meta description")
        if not (self.lang or "").strip():
            problem(f"{self.rel()}: <html> missing lang attribute")
        if self.h1_count != 1:
            problem(f"{self.rel()}: expected exactly one <h1>, found {self.h1_count}")
        if self.main_count != 1:
            problem(f"{self.rel()}: expected exactly one <main>, found {self.main_count}")


def audit_pages() -> dict[Path, PageAudit]:
    audits: dict[Path, PageAudit] = {}
    for page in EXPECTED_PAGES:
        if not page.exists():
            problem(f"expected page missing: {page.relative_to(ROOT)} (run: node build.mjs)")
            continue
        text = page.read_text(encoding="utf-8")
        for match in re.finditer(r"\{\{[A-Z_]+\}\}", text):
            line = text[: match.start()].count("\n") + 1
            problem(f"{page.relative_to(ROOT)}:{line}: unexpanded template token {match.group()}")
        audit = PageAudit(page)
        audit.feed(text)
        audit.finish()
        audits[page] = audit
    return audits


def check_links(audits: dict[Path, PageAudit]) -> int:
    checked = 0
    for page, audit in audits.items():
        for raw, line in audit.links:
            parts = urlsplit(raw)
            if parts.scheme or raw.startswith("//"):
                continue  # external: mailto:, https:, protocol-relative
            checked += 1
            rel = str(page.relative_to(ROOT))
            path_part, fragment = unquote(parts.path), parts.fragment
            if not path_part:
                target = page
            else:
                base = SITE if path_part.startswith("/") else page.parent
                target = (base / path_part.lstrip("/")).resolve()
                if target.is_dir() or path_part.endswith("/"):
                    target = target / "index.html" if not target.name == "index.html" else target
            if not target.exists():
                problem(f"{rel}:{line}: broken internal link \"{raw}\"")
                continue
            if fragment and target.suffix == ".html":
                target_audit = audits.get(target)
                ids = target_audit.ids if target_audit else set(
                    re.findall(r'id="([^"]+)"', target.read_text(encoding="utf-8"))
                )
                if fragment not in ids:
                    problem(f"{rel}:{line}: link \"{raw}\" points at missing #{fragment}")
    return checked


def check_workflow() -> None:
    workflow = ROOT / ".github" / "workflows" / "deploy.yml"
    if not workflow.exists():
        problem(".github/workflows/deploy.yml missing")
        return
    text = workflow.read_text(encoding="utf-8")
    if "\t" in text:
        problem("deploy.yml: contains tab characters (YAML forbids tabs in indentation)")
    try:
        import yaml  # type: ignore
    except ImportError:
        # structural fallback: required keys at column zero, balanced-looking doc
        print("  note: PyYAML not installed; using structural fallback for YAML check")
        for key in ("name:", "on:", "permissions:", "jobs:"):
            if not re.search(rf"^{re.escape(key)}", text, re.M):
                problem(f"deploy.yml: missing top-level key \"{key.rstrip(':')}\"")
        return
    try:
        doc = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        problem(f"deploy.yml: YAML parse error: {exc}")
        return
    if not isinstance(doc, dict) or "jobs" not in doc:
        problem("deploy.yml: parsed but has no jobs key")
    # "on" parses as boolean True in YAML 1.1
    if not (doc.get("on") or doc.get(True)):
        problem("deploy.yml: no trigger (on:) defined")


def check_waitlist_fallback() -> None:
    config_js = SITE / "config.js"
    config_json = ROOT / "site.config.json"
    if not config_js.exists():
        problem("site/config.js missing (run: node build.mjs)")
        return
    js_text = config_js.read_text(encoding="utf-8")
    match = re.search(r"window\.SITE_CONFIG = (\{.*\});", js_text, re.S)
    if not match:
        problem("site/config.js: could not find window.SITE_CONFIG object")
        return
    runtime = json.loads(match.group(1))
    source = json.loads(config_json.read_text(encoding="utf-8"))
    for key in ("productName", "waitlistEmail", "repoUrl", "supabaseUrl", "supabaseAnonKey"):
        if runtime.get(key) != source.get(key):
            problem(
                f"site/config.js is stale: {key} differs from site.config.json (run: node build.mjs)"
            )
    supabase_configured = bool(source.get("supabaseUrl") and source.get("supabaseAnonKey"))
    mailto_configured = bool(source.get("waitlistEmail"))
    waitlist = SITE / "waitlist" / "index.html"
    if not waitlist.exists():
        return  # already reported by audit_pages
    html = waitlist.read_text(encoding="utf-8")
    if 'id="waitlist-form"' not in html:
        problem("waitlist page: form markup missing")
    if "data-enable-on-js" not in html:
        problem("waitlist page: submit button is not JS-gated (no-JS GET would leak fields into the URL)")
    mode = re.search(r'id="form-mode"[^>]*>([^<]+)<', html)
    if not mode:
        problem("waitlist page: mode note missing")
        return
    note = mode.group(1)
    if supabase_configured:
        expected = "waitlist table"
    elif mailto_configured:
        expected = "mail app"
    else:
        expected = "no waitlist backend configured"
    if expected not in note:
        problem(
            f"waitlist page: static mode note does not match config "
            f"(expected it to mention \"{expected}\"; run: node build.mjs)"
        )


def check_jsonld(audits: dict[Path, PageAudit]) -> None:
    for page, audit in audits.items():
        rel = str(page.relative_to(ROOT))
        if not audit.jsonld_blocks:
            problem(f'{rel}: no <script type="application/ld+json"> block')
            continue
        for block in audit.jsonld_blocks:
            try:
                doc = json.loads(block)
            except json.JSONDecodeError as exc:
                problem(f"{rel}: JSON-LD does not parse: {exc}")
                continue
            if doc.get("@context") != "https://schema.org":
                problem(f"{rel}: JSON-LD @context is not https://schema.org")
            if not (doc.get("name") or "").strip():
                problem(f"{rel}: JSON-LD has no name")
            if not (doc.get("description") or "").strip():
                problem(f"{rel}: JSON-LD has no description")


def check_machine_files() -> None:
    llms = SITE / "llms.txt"
    if not llms.exists():
        problem("site/llms.txt missing")
    else:
        text = llms.read_text(encoding="utf-8")
        if "agents.json" not in text:
            problem("site/llms.txt does not reference agents.json")
        for raw in re.findall(r"\]\((\./[^)]*)\)", text):
            target = SITE / unquote(raw[2:])
            if raw.endswith("/"):
                target = target / "index.html"
            if not target.exists():
                problem(f'site/llms.txt: linked path "{raw}" does not resolve')

    agents = SITE / "agents.json"
    if not agents.exists():
        problem("site/agents.json missing")
        return
    try:
        doc = json.loads(agents.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        problem(f"site/agents.json: parse error: {exc}")
        return
    if not (doc.get("interface", {}).get("entrypoint") or "").strip():
        problem("site/agents.json: interface.entrypoint missing or empty")
    tools = doc.get("tools")
    if not isinstance(tools, list) or not tools:
        problem("site/agents.json: tools list missing or empty")
        return
    for tool in tools:
        name = tool.get("name") or "<unnamed>"
        if not tool.get("name"):
            problem("site/agents.json: tool without a name")
        if tool.get("status") not in ("shipped", "planned"):
            problem(f'site/agents.json: tool "{name}" status must be "shipped" or "planned"')
        if not (tool.get("summary") or "").strip():
            problem(f'site/agents.json: tool "{name}" has no summary')


WORD_RE = re.compile(r"[A-Za-z][A-Za-z']*")

# Fallback when pyspellchecker is absent: classic misspellings, so the pass
# still catches something rather than silently checking nothing (see D-11).
FALLBACK_MISSPELLINGS = {
    "accomodate", "adress", "alot", "becuase", "calender", "concious",
    "definately", "enviroment", "existance", "gaurantee", "hte",
    "independant", "liason", "maintainance", "neccessary", "noticable",
    "occassion", "occured", "occurence", "paralell", "persistant",
    "priviledge", "publically", "recieve", "recieved", "recieving",
    "recomend", "refered", "requirod", "rythm", "seperate", "seperated",
    "succesful", "supercede", "teh", "thier", "tommorow", "transfered",
    "truely", "unforseen", "untill", "wich", "withold",
}


def _spell_tokens(text: str):
    for raw in WORD_RE.findall(text):
        word = raw.strip("'")
        if word.lower().endswith("'s"):
            word = word[:-2]
        if len(word) <= 2:
            continue
        if word.isupper():
            continue  # acronyms: MCP, POSIX, CLI
        if any(c.isupper() for c in word[1:]):
            continue  # camel case: FalkorDB, PostgREST, OpenCode
        yield word


def check_spelling(audits: dict[Path, PageAudit]) -> int:
    allow: set[str] = set()
    allow_file = ROOT / "scripts" / "spelling-allow.txt"
    if allow_file.exists():
        for line in allow_file.read_text(encoding="utf-8").splitlines():
            entry = line.split("#", 1)[0].strip().lower()
            if entry:
                allow.add(entry)

    corpus: list[tuple[str, str]] = []
    for page, audit in audits.items():
        text = " ".join(audit.text_parts)
        if audit.meta_description:
            text += " " + audit.meta_description
        corpus.append((str(page.relative_to(ROOT)), text))
    llms = SITE / "llms.txt"
    if llms.exists():
        corpus.append(("site/llms.txt", llms.read_text(encoding="utf-8")))
    agents = SITE / "agents.json"
    if agents.exists():
        try:
            strings: list[str] = []

            def walk(node):
                if isinstance(node, str):
                    strings.append(node)
                elif isinstance(node, dict):
                    for value in node.values():
                        walk(value)
                elif isinstance(node, list):
                    for value in node:
                        walk(value)

            walk(json.loads(agents.read_text(encoding="utf-8")))
            corpus.append(("site/agents.json", " ".join(strings)))
        except json.JSONDecodeError:
            pass  # already reported by check_machine_files

    checked = 0
    try:
        from spellchecker import SpellChecker  # type: ignore
    except ImportError:
        print("  note: pyspellchecker not installed; spellcheck falls back to a curated misspelling sweep")
        for label, text in corpus:
            for word in _spell_tokens(text):
                checked += 1
                low = word.lower()
                if low in FALLBACK_MISSPELLINGS and low not in allow:
                    problem(f'{label}: probable misspelling "{word}"')
        return checked

    spell = SpellChecker()
    for label, text in corpus:
        words = [w for w in _spell_tokens(text) if w.lower() not in allow]
        checked += len(words)
        for word in sorted(spell.unknown(words)):
            problem(
                f'{label}: unknown word "{word}" '
                f"(typo? if intentional, add it to scripts/spelling-allow.txt)"
            )
    return checked


def main() -> int:
    audits = audit_pages()
    links = check_links(audits)
    check_workflow()
    check_waitlist_fallback()
    check_jsonld(audits)
    check_machine_files()
    spelled = check_spelling(audits)

    print(f"pages checked: {len(audits)}/{len(EXPECTED_PAGES)}")
    print(f"internal references resolved: {links}")
    print(f"words spellchecked: {spelled}")
    if problems:
        print(f"\nFAIL — {len(problems)} problem(s):")
        for item in problems:
            print(f"  {item}")
        return 1
    print("\nOK — all checks green")
    return 0


if __name__ == "__main__":
    sys.exit(main())
