# DECISIONS — cartographer-site

Append-only. Decide, log, continue; halt only on hard-rule conflict.

## D-01 · System font stacks, no webfonts
S5 wants one display + one text face with system-stack fallbacks; S3 bans
trackers and third-party requests. A font CDN is both a request and a
fingerprinting surface, and shipping font binaries adds weight for little
gain. Decision: pure system stacks — Palatino-class old-style serif for
display (`Iowan Old Style` / `Palatino Linotype` / Georgia), `Avenir Next` /
`Segoe UI` / system-ui for text. Distinctiveness carried by scale, spacing,
hairlines, and the single brass accent instead of a downloaded face.

## D-02 · Tiny committed build step instead of runtime templating
S3 allows "a tiny build step for shared header/footer if output is
committed." The spec also wants the product name in ONE variable. Runtime JS
injection would break static titles/descriptions and no-JS rendering.
Decision: `build.mjs` (zero-dependency Node) stamps `site.config.json`
values into `src/` templates and writes committed output to `site/`; CI
fails if the committed build is stale. Rename = one config line + rebuild.

## D-03 · Single config file feeding both build and runtime
S4 wants a config-driven waitlist without hardcoded credentials. Decision:
`site.config.json` is the only place values live; the build generates
`site/config.js` (window.SITE_CONFIG) for the runtime JS. Supabase anon keys
are publishable client keys by design, so committing them (when the operator
fills them) is acceptable; README forbids service-role keys and documents an
insert-only RLS policy so the anon key cannot read the table.

## D-04 · Mailto fallback is the static default state
S4 requires a fallback when Supabase config is empty, and the check script
must verify it renders. A JS-decided fallback can't be verified statically
and dies with JS disabled. Decision: the static waitlist HTML *is* the
mailto mode (form + "opens your own mail app" note + noscript path); JS
upgrades to the PostgREST POST only when both Supabase values are present.
With no waitlist email configured either, the mailto draft opens with an
empty recipient and the confirmation text says the address isn't published
yet — honest degradation, nothing invented. Operator fills `waitlistEmail`
or the Supabase pair before real traffic.

## D-05 · Palette
Ink `#0b0e12` ground, panel `#11151b`, hairline `#222933`, warm paper text
`#e9e4d8`, muted `#8e979f`, single brass accent `#c8a870` (deep variant
`#9a7f4f` for underlines/borders). Checked contrast on the ink ground:
paper ≈ 15:1, brass ≈ 8.4:1, muted ≈ 6.5:1 — all clear WCAG AA, paper and
brass clear AAA. Dark-only by intent (S5): the palette is the identity, so
no light theme.

## D-06 · Pretty URLs with relative links
Pages build to `site/<slug>/index.html`. GitHub Pages project sites serve
under a subpath (`/cartographer-site/`) until a custom domain exists, so all
internal links are relative (`../principles/`), never root-absolute. The
build handles depth via a ROOT token; the check script resolves directory
links to their index.html.

## D-07 · Real build facts used sparingly, no counts
S2 bans fabricated numbers; S6 requires truth to FINAL_REPORT. Test counts
and audit statistics are true today but rot on a public page. Decision: the
site states *mechanisms* (each rule enforced in code with at least one
proving test; audited adversarially, fixes pinned by regression tests) and
avoids publishing counts that will drift. Portability/export is not in the
v1 build report, so the privacy page labels it "in development" (S6);
live mailbox runs likewise labeled current work on how-it-works.

## D-08 · "Two loops" mapped to the real architecture
Loop one = the mapping loop (consent-gated collectors → episodes → tier-0
structural pass → budgeted tier-1 coding with mandatory receipts). Loop two
= the retrieval ritual (constraints computed before composites, receipts +
provisional flags, below-floor → priors + four asks). The diagram and copy
only claim behaviors with proving tests in FINAL_REPORT §2: write-time
tagging, bitemporal edges, hard budget stop, receipt-less display refusal,
no send path, model-agnostic serving over MCP (worded as "an open
protocol" to keep jargon off the page).

## D-09 · _pack/ untracked
The main build untracked `_pack/` after its name-hygiene audit; the site
spec file itself contains a company name inside a prohibition (S1). The
deploy workflow only publishes `site/`, but keeping `_pack/` out of git
entirely is strictly safer for a repo meant to go public. Logged here so
the spec's absence from the repo is understood as deliberate.

## D-10 · Honeypot instead of captcha
S3 bans third-party anything, which rules out hosted captchas. Decision: a
CSS-hidden honeypot field; a filled honeypot shows the success state and
sends nothing. Cheap, private, and adequate for a pre-launch waitlist.

## D-11 · Check script validator scope
"tidy or equivalent" (spec §TESTS) — tidy isn't reliably present on the
machines this repo targets. Decision: `scripts/check.py` implements the
validator pass itself with Python's html.parser: tag balance, duplicate
ids, lang attr, one h1/one main per page, img alt, title + description,
link/fragment resolution, YAML parse (PyYAML with a structural fallback),
stale-build detection, waitlist-fallback assertion, unexpanded-token sweep.
CI installs PyYAML so the fallback only ever runs locally.

## D-12 · Post-build adversarial audit, and what it changed
A multi-agent audit (12 auditors across S1–S6, a11y, pipeline, copy; every
finding attacked by an independent refutation pass; 44 claimed, 35
confirmed) ran against the finished site. All confirmed findings were
fixed. The load-bearing ones: (1) the principles page overstated the
product audit — the report says most surviving gaps were fixed, a few
accepted as open v1 limits — and implied external "independent reviewers"
when it was the build auditing itself; both corrected in plain text.
(2) The waitlist success state said "You're on the list." even when
nothing was recorded; the form is now mode-aware end to end — Supabase
POST, mailto compose ("One send left."), or an honest "not taking entries
yet" notice when nothing is configured — with the static mode note stamped
at build to match the deployed config. (3) With JS disabled the form
would have submitted as a bare GET, leaking the email into the URL; the
submit button now ships disabled and is enabled by the script. (4) Truth
tightening per FINAL_REPORT: walls described as matching on people, with
topic walls labeled in development; the provisional flag described as
never lifting in v1; local-first section now names the one outside call
(the configurable coding model); "never collected" reworded to
"no judgment ever derived"; index copy now mentions labeled defaults.
(5) A11y: error text associated via aria-describedby + role=alert, input
borders raised to 3:1 (--line-input), nav current-page underlined, the
scrollable diagram made keyboard-focusable. (6) Pipeline: stale-build gate
switched to git status --porcelain (catches untracked outputs); README
custom-domain instructions corrected for Actions-based Pages; private-repo
Pages plan requirement documented.

## D-13 · Git identity neutralized
The initial commit carried the operator's real name-bearing email in
author/committer fields — an S1 leak into history that would survive any
later scrub once public. Fixed before first push: repo-local git identity
set to the GitHub account name with its noreply address (the account name
is unavoidable in the repo URL anyway; the company-domain email is not),
and the initial commit amended with --reset-author while history was one
commit long.

## D-14 · Finish pass: "existing tokens" wins over the addenda token sheet
The consolidated addenda specified ledger-green tokens (#B8F536 etc.); the
built site shipped the D-05 brass palette instead, and the finish spec binds
to "the ledger aesthetic and existing tokens." Decision: brass stays. Two
additive tokens only: `--danger` (#FF6B5E from the addenda, 6.9:1 on ink,
used exactly once — the research page's never-scored list, as the finish
spec's "--danger styling" instructs) and `--font-mono` (system mono stack,
first code on the site: the integrations snippets). No existing rule edited.

## D-15 · Research page: construct honesty labels from the science ledger
S6 required checking each named construct against the product repo. The
shipped trait model verifiably draws on the interpersonal circumplex,
need-for-cognition/ELM, regulatory focus, style matching, receptiveness,
and politeness-theory markers (marker sources in the trait model the v1
composites are coded against). Burrows Delta (N12-B), the speech-act
taxonomy (N12-I), and the Stanford politeness lexicon (N12-D) are roadmap
items in PROJECT_STATE's science ledger — the page labels all three "in
development", matching the site's existing convention for unshipped work.

## D-16 · agents.json shape and scope
No universal agents.json standard exists, so the file is plain descriptive
JSON with an explicit notice that it is metadata, not a live endpoint.
Tool list verified two ways: read from mcpserver/server.py registrations
AND confirmed by a live stdio tools/list handshake at build time.
`mask_check` is included beyond the spec's named list because it really
ships — omitting a real tool would be the dishonest option. The vendored
upstream Graphiti tools are summarized in one field rather than enumerated:
they are upstream surface, credential-gated, and not this product's claim
to make tool-by-tool. record_correction / resolve_identities carry
status "planned" (N10/N11; not registered anywhere in the shipped server).

## D-17 · Claude Desktop card: real local config, not a "connector URL"
The finish spec sketched "Claude Desktop (custom connector URL)", but the
shipped server speaks stdio only — `main()` calls bare `mcp.run()`, no
HTTP/SSE path is reachable from the entrypoint, and no hosted endpoint
exists. A connector URL would fabricate one (S2/S6). Decision: the card
ships the real `claude_desktop_config.json` local-server entry (the shape
in the product's own install guide) and says plainly that a hosted
connector URL is planned. Spec parenthetical loses to hard rules.

## D-18 · Matrix labels earned, not asserted
"Tested today vs expected-compatible" needed evidence. At build time the
exact raw command (`.venv/Scripts/python -m mcpserver.server`, repo root,
FalkorDB up) was driven through a real stdio MCP handshake — initialize
answered, tools listed. That one card is labeled "verified", worded as a
dated observation, no tool count published (D-07). Every client-specific
card is "expected-compatible" because no such client was attached
end-to-end — including Claude Code, whose command is nonetheless the
product's own documented install path (the card says exactly that).

## D-19 · JSON-LD emission and the empty siteUrl
WebSite + WebPage (the spec's sanctioned alternative to
SoftwareApplication, which invites rich-result fields we'd have to invent).
Stamped by the build into the head partial via a {{JSONLD}} token — one
partial change covers all seven pages; name/description come from the same
config and meta the visible page uses, so the structured data can never
say something the page doesn't. `siteUrl` was added to site.config.json
defaulting to empty: url fields are omitted until Pages is actually live
(F5's no-dead-links logic applied to metadata), and it is build-side only —
site/config.js is byte-identical. "<" is escaped to the six-character
sequence backslash-u003c so the JSON can never close its own script tag.

## D-20 · Spellcheck: real dictionary, committed allowlist, honest fallback
scripts/check.py now spellchecks every page's rendered text (including alt
and aria-label attributes and meta descriptions) plus llms.txt and
agents.json string values. Engine: pyspellchecker when importable (CI
installs it next to PyYAML); fallback is a curated classic-misspellings
sweep so the pass never silently checks nothing (D-11 pattern). Intentional
vocabulary lives in scripts/spelling-allow.txt with a warning against
careless growth; the initial run flagged 42 words, all verified in context
as intentional (circumplex, entrypoint, waitlist…), zero actual typos.

## D-21 · Finish-pass adversarial audit, and what it changed
Same discipline as D-12, applied to the five new deliverables: six
dimension auditors (S1/S2 honesty, S6 truth vs the product repo, a11y +
design, spec/DoD, hostile copy read, pipeline correctness), every claimed
finding attacked by three independent refutation passes, plus a
completeness critic. Six findings confirmed, four completeness gaps — all
fixed: (1) the matrix's "verified" label is now pinned to its date
(2026-07-07) instead of "when this page was built", which would have been
silently re-asserted by every future rebuild with no handshake behind it;
(2) copy-button feedback now reaches screen readers — the accessible name
tracks the visible label during the flash and a shared role=status live
region announces success/failure; (3) the flash no longer disables the
button, which was dropping keyboard focus to <body> mid-page — a re-entry
flag absorbs double-clicks instead; (4) interpreter paths across the six
cards are now consistent (POSIX layout everywhere, the Windows layout
named once in the intro and kept only where it is the verbatim documented
command or the literally-verified invocation); (5) the research page's
validation paragraph lost its garden-path opening ("When validation runs
on real corpora exist") and its fourfold restatement of the same
empty-state fact; (6) check.py's handle_startendtag now restores
script/jsonld state, so a self-closing <script/> can no longer silently
exclude the rest of a page from the spellcheck corpus. Completeness: the
README's opening line and configuration table now cover the research page
and siteUrl, D-19's own escaping sentence had eaten its escape sequence
and read as a no-op (fixed), and the increment is committed rather than
left in the working tree.

## D-22 · Second verification pass: the inert cwd field
A fresh four-auditor pass (agents.json vs the server code, JSON-LD
validity, S-rule compliance, matrix + llms.txt), each finding attacked by
three refuters, returned exactly one confirmed finding: the Claude
Desktop and Cursor snippets carried a "cwd" field neither client honors —
both document only command/args/env for stdio servers and silently ignore
extras, so the implied working-directory guarantee was never provided.
Functionally inert for this server (REPO_ROOT is derived from __file__,
SETUP.env and the control-plane DB resolve absolutely, and the documented
editable install makes -m mcpserver.server importable from any cwd), and
one refuter voted immaterial on those grounds — but a config line that
promises something the client ignores is exactly the kind of quiet
overclaim this site exists to not make. Fix: cwd removed from the Desktop
and Cursor snippets with the card notes saying why ("command and args
only: this client sets no working directory, and the build's documented
install doesn't need one"); kept on the Gemini CLI card, which does honor
it, with the asymmetry named in that card's note. The Desktop card's
"same shape as the build's install guide" clause was dropped rather than
left half-true, since the install guide's snippet does carry cwd.
