#!/usr/bin/env node
/**
 * Zero-dependency static build.
 *
 * Reads site.config.json + src/partials/* + src/pages/*, stamps config values
 * into the templates, and writes committed output into site/:
 *   src/pages/index.html        -> site/index.html
 *   src/pages/<slug>.html       -> site/<slug>/index.html
 *   site.config.json            -> site/config.js (runtime config for site.js)
 *
 * site/assets/* is authored directly and never touched by the build.
 * Run: node build.mjs
 */
import { readFileSync, writeFileSync, mkdirSync, readdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = dirname(fileURLToPath(import.meta.url));
const config = JSON.parse(readFileSync(join(root, "site.config.json"), "utf8"));

const partial = (name) =>
  readFileSync(join(root, "src", "partials", `${name}.html`), "utf8").trimEnd();

const head = partial("head");
const header = partial("header");
const footer = partial("footer");

function parseMeta(source, file) {
  const match = source.match(/^<!--meta\n([\s\S]*?)\n-->\n?/);
  if (!match) throw new Error(`${file}: missing <!--meta --> block`);
  const meta = {};
  for (const line of match[1].split("\n")) {
    const idx = line.indexOf(":");
    if (idx === -1) continue;
    meta[line.slice(0, idx).trim()] = line.slice(idx + 1).trim();
  }
  for (const key of ["slug", "title", "description"]) {
    if (!meta[key]) throw new Error(`${file}: meta block missing "${key}"`);
  }
  return { meta, body: source.slice(match[0].length) };
}

function stamp(template, vars) {
  return template.replace(/\{\{([A-Z_]+)\}\}/g, (whole, key) => {
    if (key in vars) return vars[key];
    throw new Error(`unknown template token {{${key}}}`);
  });
}

const supabaseConfigured = Boolean(config.supabaseUrl && config.supabaseAnonKey);

const noscriptWaitlist = config.waitlistEmail
  ? `You can still join: email <a href="mailto:${config.waitlistEmail}">${config.waitlistEmail}</a> directly — an address, and one line about what you'd use it for, is plenty.`
  : `Without it there is no way to join yet; the direct waitlist address will be published here once it exists.`;

// Stamped into the static form note so the page is honest about what a
// submit will actually do in THIS deployed configuration.
const waitlistModeNote = supabaseConfigured
  ? `Your entry goes straight into the waitlist table. The fields above are the only things recorded.`
  : config.waitlistEmail
    ? `This form opens your own mail app with the details filled in — nothing is stored until you choose to press send.`
    : `This copy of the site has no waitlist backend configured yet, so the form can't take entries — check back shortly.`;

// JSON-LD (schema.org WebSite + WebPage) stamped into the head partial.
// url fields are emitted only once siteUrl is configured — no premature or
// invented URLs. "<" is escaped so the JSON can never terminate its <script>.
const siteUrl = (config.siteUrl || "").replace(/\/+$/, "");

function jsonLd(vars, slug) {
  const website = {
    "@type": "WebSite",
    name: config.productName,
    description: config.tagline,
    ...(siteUrl ? { url: `${siteUrl}/` } : {}),
  };
  const pageUrl = siteUrl
    ? slug === "index" ? `${siteUrl}/` : `${siteUrl}/${slug}/`
    : null;
  const doc = {
    "@context": "https://schema.org",
    "@type": "WebPage",
    name: vars.TITLE,
    description: vars.DESCRIPTION,
    ...(pageUrl ? { url: pageUrl } : {}),
    isPartOf: website,
  };
  return JSON.stringify(doc).replace(/</g, "\\u003c");
}

const pagesDir = join(root, "src", "pages");
const pages = readdirSync(pagesDir).filter((f) => f.endsWith(".html"));
if (pages.length === 0) throw new Error("no pages found in src/pages");

const written = [];
for (const file of pages) {
  const { meta, body } = parseMeta(readFileSync(join(pagesDir, file), "utf8"), file);
  const isIndex = meta.slug === "index";
  const rootPrefix = isIndex ? "" : "../";

  const vars = {
    PRODUCT_NAME: config.productName,
    TAGLINE: config.tagline,
    ROOT: rootPrefix,
    HOME: rootPrefix || "./",
    TITLE: stamp(meta.title, { PRODUCT_NAME: config.productName }),
    DESCRIPTION: stamp(meta.description, { PRODUCT_NAME: config.productName }),
    WAITLIST_NOSCRIPT: noscriptWaitlist,
    WAITLIST_MODE_NOTE: waitlistModeNote,
  };
  vars.JSONLD = jsonLd(vars, meta.slug);

  // Mark the current page in the nav.
  const navHeader = header.replace(
    `data-slug="${meta.slug}"`,
    `data-slug="${meta.slug}" aria-current="page"`
  );

  const page = [
    "<!doctype html>",
    `<html lang="en">`,
    "<head>",
    stamp(head, vars),
    "</head>",
    "<body>",
    stamp(navHeader, vars),
    `<main id="main">`,
    stamp(body, vars).trimEnd(),
    "</main>",
    stamp(footer, vars),
    "</body>",
    "</html>",
    "",
  ].join("\n");

  const outPath = isIndex
    ? join(root, "site", "index.html")
    : join(root, "site", meta.slug, "index.html");
  mkdirSync(dirname(outPath), { recursive: true });
  writeFileSync(outPath, page);
  written.push(outPath.slice(root.length + 1));
}

// Runtime config consumed by site/assets/site.js. Committed; regenerate by
// editing site.config.json and re-running the build. The Supabase anon key is
// a publishable client key by design — still, only ever fill it here, never
// service-role keys.
const runtime = {
  productName: config.productName,
  waitlistEmail: config.waitlistEmail,
  repoUrl: config.repoUrl,
  supabaseUrl: config.supabaseUrl,
  supabaseAnonKey: config.supabaseAnonKey,
};
writeFileSync(
  join(root, "site", "config.js"),
  `/* Generated by build.mjs from site.config.json — edit that file, not this one. */\nwindow.SITE_CONFIG = ${JSON.stringify(runtime, null, 2)};\n`
);
written.push("site/config.js");

console.log(`built ${written.length} files:\n  ` + written.join("\n  "));
