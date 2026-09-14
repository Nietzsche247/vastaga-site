# Cartographer — public site

Static site for Cartographer: the pitch, the trust doctrine, the privacy
model, the research behind the profile markers, the open-core stance, and
a waitlist. No framework, no trackers, no
analytics, no cookies. The repo is the pipeline: push to `main` and GitHub
Actions deploys `site/` to GitHub Pages.

## Layout

```
site.config.json      one config file: product name, site URL (for JSON-LD,
                      fill once live), waitlist email, repo URL,
                      Supabase URL + anon key
build.mjs             zero-dependency build (Node 18+): stamps config into
                      src/ templates, writes committed output to site/
src/partials/         shared head, header, footer
src/pages/            one source file per page (meta block + body)
site/                 the deployed directory — committed, viewable as-is
site/assets/          CSS, JS, favicon (authored directly, not generated)
scripts/check.py      local checks: links, titles, HTML structure, YAML,
                      waitlist fallback, JSON-LD, llms.txt + agents.json,
                      spellcheck (Python 3.10+; PyYAML and pyspellchecker
                      optional locally — CI installs both; the spelling
                      allowlist lives in scripts/spelling-allow.txt)
.github/workflows/    Pages deploy (verifies the committed build first)
```

## Preview locally

One command — no build needed, the built site is committed:

```
python -m http.server 8000 --directory site
```

Then open http://localhost:8000/.

## Edit and rebuild

1. Edit `src/pages/*.html`, `src/partials/*.html`, or `site.config.json`
   (CSS/JS live directly in `site/assets/`).
2. `node build.mjs`
3. `python scripts/check.py`
4. Commit — including the regenerated files under `site/`. CI fails the
   deploy if the committed build is stale.

Renaming the product is one line: change `productName` in
`site.config.json`, rebuild, commit.

## Configuration (`site.config.json`)

| Key | Empty means | Filled means |
|---|---|---|
| `productName` | — | the name stamped across every page |
| `tagline` | — | reserved for shared copy |
| `siteUrl` | JSON-LD blocks omit `url` fields | JSON-LD carries per-page urls under this origin (fill once the site is actually served) |
| `waitlistEmail` | mailto fallback opens a draft with no recipient and tells the visitor to hold it | mailto fallback addresses this mailbox |
| `repoUrl` | open-source page says "the repository opens with launch" | open-source page links the repo |
| `supabaseUrl` + `supabaseAnonKey` | waitlist form uses the mailto fallback | waitlist form POSTs to Supabase (below) |

Never put a Supabase **service-role** key here. The anon key is a
publishable client-side key by design; it still only ever belongs in
`site.config.json`, and protection comes from row-level security.

## Waitlist backend (optional)

The form works with zero backend: it composes an email in the visitor's own
mail app. To store entries in Supabase instead, create the table and an
insert-only policy, then fill the two config values and rebuild:

```sql
create table public.waitlist (
  id         uuid primary key default gen_random_uuid(),
  created_at timestamptz not null default now(),
  name       text,
  email      text not null,
  use_case   text
);

alter table public.waitlist enable row level security;

-- anonymous visitors may add themselves; nobody anonymous may read
create policy "anon can join waitlist" on public.waitlist
  for insert to anon with check (true);
```

No `select` policy is created on purpose: the anon key can write a row and
nothing else.

## Deploy

`.github/workflows/deploy.yml` runs on every push to `main`: it rebuilds,
fails if the committed `site/` is stale, runs `scripts/check.py`, then
publishes `site/` with `actions/upload-pages-artifact` + `deploy-pages`.

One-time repo setup — same commands in PowerShell and bash (replace
`OWNER` with the repo owner; see FINAL_NOTES.md for the exact state of
this copy):

```
gh auth login
gh repo create cartographer-site --private --source . --push
gh api repos/OWNER/cartographer-site/pages -X POST -f build_type=workflow
```

Or in the GitHub UI: Settings → Pages → Source: **GitHub Actions**.

Note: GitHub Pages on a **private** repo requires a paid plan (Pro/Team).
On a free account, either make the repo public at launch or upgrade —
the workflow itself is identical either way.

## Custom domain

Actions-based Pages deploys ignore a CNAME file in the artifact, so the
domain is set on the repo, not in this tree:

```
gh api repos/OWNER/cartographer-site/pages -X PUT -f cname=your-domain.example.com
```

(or Settings → Pages → Custom domain), then point the domain's DNS at
GitHub Pages. `site/CNAME.example` sits in the tree only as a reminder of
the chosen domain — update it when you decide, or delete it. Until then
the site lives at `https://OWNER.github.io/cartographer-site/` — all
internal links are relative, so both work.

## License

MIT — see LICENSE.
