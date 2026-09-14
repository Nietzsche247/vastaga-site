# FINAL NOTES — cartographer-site build session, 2026-07-06
Finish pass appended 2026-07-07 — see "Finish pass" section at the end.

## Where things stand

Done and verified:
- Six pages built per spec, all local checks green (`python scripts/check.py`),
  rendered and exercised in a real browser (form validation, all three
  waitlist modes, zero console errors).
- Adversarial multi-agent audit run against the finished site (44 findings
  claimed, 35 confirmed after refutation passes, all 35 fixed — DECISIONS.md
  D-12/D-13 has the full account).
- Repo created **private** at `https://github.com/Nietzsche247/cartographer-site`
  and pushed. Git identity is the account's noreply address — the initial
  commit was amended to remove a name-bearing company email from history
  before first push.
- CI is proven: the `check` job (rebuild + stale-build gate + site checks)
  **passed** on the real Actions runner.

Blocked on one operator decision:
- **GitHub Pages is not enabled.** The API returned: "Your current plan does
  not support GitHub Pages for this repository" — Pages on a *private* repo
  needs GitHub Pro/Team. The `deploy` job will keep failing at
  `configure-pages` until one of the two commands below is run. The spec
  said create private, so I did not flip it public on my own.

## To publish (pick one, then re-run)

Option A — make the repo public (the site is built to be public; the repo
contains no names, no secrets, and `_pack/` is untracked):

```
gh repo edit Nietzsche247/cartographer-site --visibility public --accept-visibility-change-consequences
gh api repos/Nietzsche247/cartographer-site/pages -X POST -f build_type=workflow
gh workflow run deploy.yml --repo Nietzsche247/cartographer-site
```

Option B — stay private and upgrade the plan, then:

```
gh api repos/Nietzsche247/cartographer-site/pages -X POST -f build_type=workflow
gh workflow run deploy.yml --repo Nietzsche247/cartographer-site
```

Either way the site appears at
`https://nietzsche247.github.io/cartographer-site/` (all links are relative,
so it works under the subpath and under a custom domain alike).

## Before real traffic — waitlist config

The deployed default is the honest degraded mode: the form tells visitors
"no waitlist backend configured yet" and stores nothing. Give it a backend
by editing `site.config.json`, then `node build.mjs`, commit, push:

- Easiest: set `waitlistEmail` to a mailbox you'll check (the form then
  composes a prefilled draft in the visitor's own mail app), or
- Set `supabaseUrl` + `supabaseAnonKey` (table + insert-only RLS policy SQL
  is in README.md) for stored entries.

## Later, at your leisure

- **Custom domain**: set it on the repo (`gh api repos/.../pages -X PUT
  -f cname=...` or Settings → Pages); Actions-based deploys ignore CNAME
  files in the artifact. `site/CNAME.example` is just a reminder.
- **REPO_URL** in `site.config.json` when the product repo opens — the
  open-source page swaps "repository opens with launch" for the link.
- **Rename**: `productName` in `site.config.json` is the single rename
  point — one line, rebuild, commit.
- **Local preview** any time: `python -m http.server 8000 --directory site`

## Judgment calls worth your eyes (full log in DECISIONS.md)

- D-12: what the audit changed — especially the principles-page wording
  about the product's own adversarial audit (now says plainly it was the
  build auditing itself, and that a few v1 limits remain open).
- The waitlist "fine print" promises deletion-on-request via reply — that
  becomes a real obligation the moment an address or table is configured.
- Privacy page now names the one outside call (the configurable coding
  model) in the local-first section. If v2 changes that story, the page
  needs the matching edit.

## Finish pass — 2026-07-07 (the five missing deliverables)

Built per `_pack/SITE_FINISH_SPEC.md`, all checks green
(`python scripts/check.py`: 7/7 pages, 146 references, ~4.2k words
spellchecked). Full reasoning in DECISIONS.md D-14 through D-20.

What changed:
1. **Research page** (`/research/`, 7th page) — the validated constructs
   behind the markers, one line each; Burrows Delta, the speech-act
   taxonomy, and the politeness lexicon labeled "in development" because
   they are N12 roadmap items, not shipped code (D-15). Never-scored list
   restated with the new `--danger` styling; claims frame; honest
   "validation results publish here — forthcoming" placeholder.
   Nav updated in header + footer everywhere.
2. **`site/llms.txt`** — product summary, the "relationship memory"
   category phrase, 7-page map, pointer to agents.json.
3. **`site/agents.json`** — the real MCP surface: 7 shipped tools
   (verified against the live server by an actual stdio handshake at
   build time, D-16/D-18) + record_correction and resolve_identities as
   "planned". Explicitly labeled descriptive metadata, not a live endpoint.
4. **JSON-LD** on all 7 pages via the head partial (WebSite + WebPage;
   D-19). `siteUrl` added to site.config.json, empty by default — **fill
   it once Pages is live** (e.g. `https://nietzsche247.github.io/cartographer-site`)
   and rebuild, and url fields appear in the structured data.
5. **Integrations matrix** on the open-source page — six cards (raw MCP
   command, Claude Code, Claude Desktop, Cursor, Gemini CLI,
   OpenCode-style CLIs) with copy buttons, honest verified /
   expected-compatible labels (D-17/D-18).

Byte-stability held: the five untouched pages differ from the audited
build by exactly three lines each (JSON-LD in head, Research in the two
navs); open-source additionally gained the sanctioned matrix section;
site/config.js is byte-identical.

The increment then went through the same adversarial treatment as the
original build (D-21): six dimension auditors, three refutation passes
per finding, a completeness critic — six confirmed findings and four
completeness gaps, all fixed before commit. The runtime surface was also
exercised in a real browser: research and open-source pages rendered,
all six copy buttons revealed by JS with correct labels, a click captured
the exact snippet text with the "Copied" flash, and zero site console
errors.

New operator to-dos on top of the earlier list:
- `siteUrl` in site.config.json once the site is actually served (then
  `node build.mjs`, commit, push).
- `scripts/check.py` now wants `pyspellchecker` locally
  (`pip install pyspellchecker`); CI installs it itself. Without it the
  spellcheck degrades to a curated-misspellings sweep and says so.
- When record_correction / resolve_identities ship (N10/N11), flip their
  `status` in `site/agents.json` and drop the "planned" wording; when a
  hosted endpoint exists, fill `interface.live_endpoint` and revisit the
  Claude Desktop card (D-17).

## Second verification pass — 2026-07-07, after the finish commit

A fresh independent audit (four auditors, three refuters per finding —
D-22) re-verified the finish increment against the product repo: every
agents.json tool status, input signature, and guarantee checked against
the real server code; JSON-LD parsed strictly on all seven pages; the
S-rule sweep and llms.txt page map came back clean. One confirmed
finding, fixed in this commit: the Claude Desktop and Cursor snippets
carried a "cwd" field those clients silently ignore. Removed there, kept
on Gemini CLI (which honors it), card notes updated to say why. Checks
green after the fix.
