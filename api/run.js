const fs = require("fs");
const path = require("path");

const COMPANY_DOMAINS = {
  linear: "https://linear.app",
  ramp: "https://ramp.com",
  perplexity: "https://perplexity.ai",
  supabase: "https://supabase.com",
  posthog: "https://posthog.com",
  raycast: "https://raycast.com",
  elevenlabs: "https://elevenlabs.io",
  langchain: "https://langchain.com",
  vercel: "https://vercel.com",
  modal: "https://modal.com",
  vanta: "https://vanta.com",
  deel: "https://deel.com",
  figma: "https://figma.com",
  stripe: "https://stripe.com",
  anthropic: "https://anthropic.com",
  databricks: "https://databricks.com",
  scaleai: "https://scale.com",
  airtable: "https://airtable.com",
  brex: "https://brex.com",
  coinbase: "https://coinbase.com",
  replit: "https://replit.com",
  cohere: "https://cohere.com",
  notion: "https://notion.so",
  loom: "https://loom.com",
  resend: "https://resend.com",
  render: "https://render.com",
  harvey: "https://harvey.ai",
  decagon: "https://decagon.ai",
  mercor: "https://mercor.com",
  suno: "https://suno.com",
  webflow: "https://webflow.com",
  gusto: "https://gusto.com",
  discord: "https://discord.com",
  reddit: "https://redditinc.com",
  cloudflare: "https://cloudflare.com",
  sentry: "https://sentry.io",
  temporal: "https://temporal.io",
  airbyte: "https://airbyte.com",
  intercom: "https://intercom.com",
  klaviyo: "https://klaviyo.com",
  asana: "https://asana.com",
  lattice: "https://lattice.com",
};

const EMAIL_RX = /[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/;
const URL_RX = /https?:\/\/[^\s<>"')]+/i;
const PAY_RX = /(\$\s?\d|\u20b9|usd|eur|salary)/i;
const FUNDED_RX = /(seed|series [a-d]|raised|funded|y combinator|\byc\b)/i;
const FUNDING_TITLE_RX = /\b(raises?|raised|secures?|lands?|closes?|bags|nabs|snags|seed round|series [a-d]|pre-seed)\b/i;
const MONEY_OR_ROUND_RX = /(\$\s?\d|€\s?\d|£\s?\d|₹\s?\d|\b(?:seed|series [a-d]|pre-seed|funding|valuation|y combinator)\b)/i;
const NON_FUNDING_RX = /\b(?:raises?\s+(?:[\w'\u2019-]+\s+){0,3}(?:prices?|concerns?|taxes?|tariffs?|awareness|questions?|alarms?|rates?|wages?)|\$0\s+raised|show\s+hn|ask\s+hn|in\s+talks\s+to\s+raise|looks\s+to\s+raise|plans\s+to\s+raise|aims\s+to\s+raise|seeks\s+to\s+raise|ipo\b|\blisting\b)\b/i;
const VC_FUND_RX = /\b(?:(?:new|debut|second|third|fourth|venture|seed|growth)\s+funds?|across\s+\w+\s+funds?|to\s+(?:back|fund|invest\s+in)\s+(?:early-stage|late-stage|europe|india|ai|climate)?(?:'s|’s)?\s*(?:next\s+)?(?:startups?|moonshots?)|for\s+late-stage\s+startups|startups?\s+raised\s+about)\b|\b(?:ventures?|capital|partners|t\.\s*rowe\s+price)\s+(?:files?\s+to\s+)?(?:raises?|closes?)\b/i;
const COMPANY_SPLIT_RX = /^(.+?)\s+(?:announces?|files\s+to\s+raise|raises|raised|secures|lands|closes|bags|nabs|gets|snags|eyes)\b/i;
const BACK_SPLIT_RX = /\bback\s+([A-Z][A-Za-z0-9.-]+(?:\s+[A-Z][A-Za-z0-9.-]+)?)\s+in\b/;
const COMPANY_PREFIX_RX = /^(?:.*\b(?:startup|maker|chipmaker|platform|crm|company|firm|app|backer|studio|rollup)\s+|.*?:)/i;
const FOUNDER_RX = /(?:co-?founders?(?:\s+and\s+(?:CEO|CTO|COO))?|CEO|founded by)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,2})|^([A-Z][a-z]+\s+[A-Z][a-z]+)(?:'s|’s)\s+(?:new|startup|ai|fintech|company)/m;
const SEEKER_RX = /(^\s*location:\s*.*\bremote:\s*yes\b|\bseeking\s+(contract\s+)?work\b|\bwilling to relocate\b)/i;

function clean(text) {
  return (text || "")
    .replace(/<!\[CDATA\[([\s\S]*?)\]\]>/g, "$1")
    .replace(/<[^>]+>/g, " ")
    .replace(/&amp;/g, "&")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&quot;/g, '"')
    .replace(/&#39;|&apos;/g, "'")
    .replace(/&#8217;|&#8216;/g, "'")
    .replace(/&#8220;|&#8221;/g, '"')
    .replace(/&#8211;|&#8212;/g, "-")
    .replace(/\s+/g, " ")
    .trim();
}

function cleanCompany(raw) {
  let name = clean(raw).replace(COMPANY_PREFIX_RX, "").replace(/^[\s:-]+|[\s:-]+$/g, "");
  name = name.replace(/^(?:the|a|an)\s+/i, "").trim();
  return name || clean(raw);
}

function linkedinUrl(company, hint) {
  return "https://www.linkedin.com/search/results/people/?keywords=" + encodeURIComponent(`${company} ${hint}`.trim());
}

function compileRx(words, exactShort = true) {
  const parts = (words || [])
    .map((w) => w.trim())
    .filter(Boolean)
    .map((w) => {
      if (w.toLowerCase() === "intern" && exactShort) return "\\bintern(ship)?s?\\b";
      if (w.toLowerCase() === "founder's office") return "founder'?s office";
      if (/[?.*+[\]()|\\]/.test(w)) return w;
      return w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    });
  return parts.length ? new RegExp("(" + parts.join("|") + ")", "i") : /(?!)/;
}

function roleContactTarget(title, company) {
  const t = (title || "").toLowerCase();
  if (/(growth|gtm|partnership|business development|sales|marketing|community|creator)/.test(t)) {
    return [`Head of Growth / VP Partnerships at ${company}`, "Head of Growth OR VP Partnerships"];
  }
  if (/(engineer|developer|ai|ml|data|infra|backend|frontend|fullstack)/.test(t)) {
    return [`VP Engineering / Tech Recruiter at ${company}`, "VP Engineering OR Technical Recruiter"];
  }
  if (/(product|design|ux|ui)/.test(t)) {
    return [`Head of Product / Design Lead at ${company}`, "Head of Product OR Design"];
  }
  if (/(operations|ops|chief of staff|founder)/.test(t)) {
    return [`Founder / COO / Chief of Staff at ${company}`, "Founder OR Chief of Staff OR COO"];
  }
  return [`Hiring Manager / Recruiter at ${company}`, "Hiring Manager OR Recruiter"];
}

function locationOk(loc, isRemote, geoRx, badGeoRx, allowAnyLocation) {
  if (allowAnyLocation) return true;
  if (badGeoRx.test(loc || "")) return false;
  if (geoRx.test(loc || "")) return true;
  if (isRemote && ["remote", "anywhere", ""].includes((loc || "").trim().toLowerCase())) return true;
  return false;
}

async function fetchText(url, timeoutMs = 4000) {
  try {
    const r = await fetch(url, {
      headers: { "User-Agent": "prospect-finder/2.0" },
      signal: AbortSignal.timeout(timeoutMs),
    });
    if (!r.ok) return null;
    return await r.text();
  } catch {
    return null;
  }
}

async function fetchJson(url, timeoutMs = 4000) {
  const txt = await fetchText(url, timeoutMs);
  if (!txt) return null;
  try {
    return JSON.parse(txt);
  } catch {
    return null;
  }
}

function parseRss(xml, sourceName, topicRx) {
  if (!xml) return [];
  const out = [];
  const items = xml.match(/<item\b[\s\S]*?<\/item>/gi) || [];
  for (const item of items) {
    const tag = (name) => {
      const m = item.match(new RegExp(`<${name}[^>]*>([\\s\\S]*?)<\\/${name}>`, "i"));
      return m ? clean(m[1]) : "";
    };
    const title = tag("title");
    const desc = tag("description");
    if (!FUNDING_TITLE_RX.test(title) || !MONEY_OR_ROUND_RX.test(title) || NON_FUNDING_RX.test(title) || VC_FUND_RX.test(title)) continue;
    if (topicRx && !topicRx.test(`${title} ${desc}`)) continue;
    const bm = title.match(BACK_SPLIT_RX);
    const cm = title.match(COMPANY_SPLIT_RX);
    const company = cleanCompany(bm ? bm[1] : (cm ? cm[1] : title.split(/\s+/).slice(0, 3).join(" ")));
    const fm = `${title}. ${desc}`.match(FOUNDER_RX);
    const founder = fm ? (fm[1] || fm[2] || "").trim() : "";
    const em = desc.match(EMAIL_RX);
    out.push({
      type: "funding",
      source: sourceName,
      company,
      headline: title,
      contact_target: founder ? `${founder} (Founder/CEO)` : `Founder / CEO at ${company}`,
      email: em ? em[0] : "",
      website: "",
      linkedin_search: linkedinUrl(company, founder || "Founder OR CEO"),
      link: tag("link"),
      date: tag("pubDate"),
      signals: "recent funding",
      ats_funded: false,
    });
  }
  return out;
}

async function fetchHnFundingYear(topicRx) {
  const year = new Date().getUTCFullYear();
  const jan1 = Math.floor(Date.UTC(year, 0, 1) / 1000);
  const queries = [
    { kind: "launch", url: `https://hn.algolia.com/api/v1/search_by_date?tags=story&query=${encodeURIComponent('"Launch HN"')}&hitsPerPage=150&numericFilters=created_at_i%3E${jan1}` },
    { kind: "raises", url: `https://hn.algolia.com/api/v1/search_by_date?tags=story&query=raises&hitsPerPage=150&numericFilters=created_at_i%3E${jan1}` },
    { kind: "raises", url: `https://hn.algolia.com/api/v1/search_by_date?tags=story&query=${encodeURIComponent('"seed round"')}&hitsPerPage=100&numericFilters=created_at_i%3E${jan1}` },
    { kind: "raises", url: `https://hn.algolia.com/api/v1/search_by_date?tags=story&query=${encodeURIComponent('"series a"')}&hitsPerPage=100&numericFilters=created_at_i%3E${jan1}` },
  ];
  const results = await Promise.allSettled(queries.map((q) => fetchJson(q.url, 4000)));
  const seenIds = new Set();
  const out = [];
  results.forEach((res, idx) => {
    if (res.status !== "fulfilled" || !res.value) return;
    const kind = queries[idx].kind;
    for (const h of res.value.hits || []) {
      if (!h.objectID || seenIds.has(h.objectID)) continue;
      seenIds.add(h.objectID);
      const title = clean(h.title);
      if (!title) continue;
      if (kind === "launch") {
        if (!/^Launch HN:/i.test(title)) continue;
        if (topicRx && !topicRx.test(title)) continue;
        const afterColon = title.replace(/^Launch HN:\s*/i, "");
        const company = cleanCompany(afterColon.split(/\s*[–—(:-]\s*/)[0]);
        const author = (h.author || "").trim();
        out.push({
          type: "funding",
          source: "YC Launch HN",
          company,
          headline: afterColon,
          contact_target: author ? `Founder: @${author} (YC)` : `Founder / CEO at ${company}`,
          email: "",
          website: (h.url || "").trim(),
          linkedin_search: linkedinUrl(company, "Founder OR CEO"),
          link: (h.url || `https://news.ycombinator.com/item?id=${h.objectID}`).trim(),
          date: h.created_at || "",
          signals: "yc launch, funded",
          ats_funded: false,
        });
      } else {
        if (!FUNDING_TITLE_RX.test(title) || !MONEY_OR_ROUND_RX.test(title) || NON_FUNDING_RX.test(title) || VC_FUND_RX.test(title)) continue;
        if (topicRx && !topicRx.test(title)) continue;
        const bm = title.match(BACK_SPLIT_RX);
        const cm = title.match(COMPANY_SPLIT_RX);
        const company = cleanCompany(bm ? bm[1] : (cm ? cm[1] : title.split(/\s+/).slice(0, 3).join(" ")));
        out.push({
          type: "funding",
          source: "Hacker News",
          company,
          headline: title,
          contact_target: `Founder / CEO at ${company}`,
          email: "",
          website: (h.url || "").trim(),
          linkedin_search: linkedinUrl(company, "Founder OR CEO"),
          link: (h.url || `https://news.ycombinator.com/item?id=${h.objectID}`).trim(),
          date: h.created_at || "",
          signals: "recent funding",
          ats_funded: false,
        });
      }
    }
  });
  return out;
}

async function fetchHn(since, roleRx, geoRx, badGeoRx, allowAnyLoc) {
  const stories = await fetchJson("https://hn.algolia.com/api/v1/search_by_date?tags=story,author_whoishiring&hitsPerPage=3");
  const urls = [];
  for (const s of (stories && stories.hits) || []) {
    if ((s.title || "").toLowerCase().includes("who is hiring") && s.objectID) {
      urls.push({ kind: "story", sid: String(s.objectID), url: `https://hn.algolia.com/api/v1/search_by_date?tags=comment,story_${s.objectID}&hitsPerPage=500` });
    }
  }
  urls.push({ kind: "query", sid: "", url: `https://hn.algolia.com/api/v1/search_by_date?tags=comment&hitsPerPage=150&query=${encodeURIComponent("remote worldwide")}&numericFilters=created_at_i%3E${since}` });

  const results = await Promise.allSettled(urls.map((u) => fetchJson(u.url, 3500)));
  const hitsById = new Map();
  results.forEach((res, idx) => {
    if (res.status !== "fulfilled" || !res.value) return;
    const { kind, sid } = urls[idx];
    for (const h of res.value.hits || []) {
      if (kind === "story") {
        if (String(h.parent_id) === sid && (h.created_at_i || 0) > since) hitsById.set(h.objectID, h);
      } else if (String(h.parent_id) === String(h.story_id)) {
        hitsById.set(h.objectID, h);
      }
    }
  });

  const out = [];
  for (const h of hitsById.values()) {
    if ((h.story_title || "").toLowerCase().includes("who wants to be hired")) continue;
    const text = clean(h.comment_text);
    if (!text || SEEKER_RX.test(text)) continue;
    if (!roleRx.test(text) || (!allowAnyLoc && (!geoRx.test(text) || badGeoRx.test(text)))) continue;
    const em = text.match(EMAIL_RX);
    const um = text.match(URL_RX);
    const parts = text.split("|").map((p) => p.trim()).filter(Boolean);
    const company = cleanCompany((parts[0] || text).slice(0, 55));
    const roleSummary = parts.length > 1 ? parts.slice(1, 3).join(" · ").slice(0, 140) : text.slice(0, 140);
    const author = (h.author || "").trim();
    out.push({
      type: "hiring",
      source: "hn",
      company,
      headline: roleSummary,
      contact_target: author ? `HN Poster: @${author} (Founder/Team)` : `Founder / Hiring Manager at ${company}`,
      email: em ? em[0] : "",
      website: um && !/ycombinator|linkedin|twitter|x\.com/i.test(um[0]) ? um[0].replace(/[.,;)]+$/, "") : "",
      linkedin_search: linkedinUrl(company, "Founder OR Hiring"),
      link: `https://news.ycombinator.com/item?id=${h.objectID || ""}`,
      date: h.created_at || "",
      signals: "hiring post",
      ats_funded: false,
    });
  }
  return out;
}

async function fetchAshby(slug, roleRx, geoRx, badGeoRx, allowAnyLoc) {
  const data = await fetchJson(`https://api.ashbyhq.com/posting-api/job-board/${encodeURIComponent(slug)}`, 3500);
  const company = slug.charAt(0).toUpperCase() + slug.slice(1);
  const out = [];
  for (const j of (data && data.jobs) || []) {
    const title = clean(j.title);
    const loc = clean(j.location);
    if (!roleRx.test(title) || !locationOk(loc, Boolean(j.isRemote), geoRx, badGeoRx, allowAnyLoc)) continue;
    const [target, liHint] = roleContactTarget(title, company);
    const em = clean(j.descriptionPlain).slice(0, 600).match(EMAIL_RX);
    out.push({
      type: "hiring",
      source: `ashby:${slug}`,
      company,
      headline: loc ? `${title} | ${loc}` : title,
      contact_target: target,
      email: em ? em[0] : "",
      website: COMPANY_DOMAINS[slug.toLowerCase()] || `https://jobs.ashbyhq.com/${slug}`,
      linkedin_search: linkedinUrl(company, liHint),
      link: (j.jobUrl || "").trim(),
      date: (j.publishedAt || "").slice(0, 10),
      signals: "ashby ats",
      ats_funded: true,
    });
  }
  return out;
}

async function fetchGreenhouse(slug, roleRx, geoRx, badGeoRx, allowAnyLoc) {
  const data = await fetchJson(`https://boards-api.greenhouse.io/v1/boards/${encodeURIComponent(slug)}/jobs`, 3500);
  const out = [];
  for (const j of (data && data.jobs) || []) {
    const title = clean(j.title);
    const loc = clean(j.location && j.location.name);
    if (!roleRx.test(title) || !locationOk(loc, false, geoRx, badGeoRx, allowAnyLoc)) continue;
    const company = clean(j.company_name) || slug.charAt(0).toUpperCase() + slug.slice(1);
    const [target, liHint] = roleContactTarget(title, company);
    out.push({
      type: "hiring",
      source: `greenhouse:${slug}`,
      company,
      headline: loc ? `${title} | ${loc}` : title,
      contact_target: target,
      email: "",
      website: COMPANY_DOMAINS[slug.toLowerCase()] || `https://boards.greenhouse.io/${slug}`,
      linkedin_search: linkedinUrl(company, liHint),
      link: (j.absolute_url || "").trim(),
      date: (j.updated_at || "").slice(0, 10),
      signals: "greenhouse ats",
      ats_funded: true,
    });
  }
  return out;
}

async function fetchRemotive(roleRx, geoRx, badGeoRx, allowAnyLoc) {
  const data = await fetchJson("https://remotive.com/api/remote-jobs?limit=500", 4000);
  const out = [];
  for (const j of (data && data.jobs) || []) {
    const title = clean(j.title);
    const loc = clean(j.candidate_required_location);
    if (!roleRx.test(title) || !locationOk(loc, true, geoRx, badGeoRx, allowAnyLoc)) continue;
    const company = clean(j.company_name);
    const [target, liHint] = roleContactTarget(title, company);
    const salary = clean(j.salary);
    out.push({
      type: "hiring",
      source: "remotive",
      company,
      headline: `${title} | ${loc}${salary ? " | " + salary : ""}`,
      contact_target: target,
      email: "",
      website: "",
      linkedin_search: linkedinUrl(company, liHint),
      link: (j.url || "").trim(),
      date: (j.publication_date || "").slice(0, 10),
      signals: "remotive",
      ats_funded: false,
    });
  }
  return out;
}

async function fetchRemoteOK(roleRx, geoRx, badGeoRx, allowAnyLoc) {
  const data = await fetchJson("https://remoteok.com/api", 4000);
  if (!Array.isArray(data)) return [];
  const out = [];
  for (const j of data.slice(1)) {
    if (!j || typeof j !== "object") continue;
    const title = clean(j.position);
    const loc = clean(j.location);
    if (!title || !roleRx.test(title) || !locationOk(loc, true, geoRx, badGeoRx, allowAnyLoc)) continue;
    const company = clean(j.company);
    const [target, liHint] = roleContactTarget(title, company);
    out.push({
      type: "hiring",
      source: "remoteok",
      company,
      headline: `${title} | ${loc || "Remote"}`,
      contact_target: target,
      email: "",
      website: "",
      linkedin_search: linkedinUrl(company, liHint),
      link: (j.url || "").trim(),
      date: (j.date || "").slice(0, 10),
      signals: "remoteok",
      ats_funded: false,
    });
  }
  return out;
}

async function fetchArbeitnow(page, roleRx, geoRx, badGeoRx, allowAnyLoc) {
  const data = await fetchJson(`https://www.arbeitnow.com/api/job-board-api?page=${page}`, 4000);
  const out = [];
  for (const j of (data && data.data) || []) {
    const title = clean(j.title);
    const loc = clean(j.location);
    const isRemote = Boolean(j.remote);
    if (!title || !roleRx.test(title)) continue;
    if (!locationOk(isRemote && !loc ? "Remote" : loc, isRemote, geoRx, badGeoRx, allowAnyLoc)) continue;
    const company = clean(j.company_name);
    const [target, liHint] = roleContactTarget(title, company);
    out.push({
      type: "hiring",
      source: "arbeitnow",
      company,
      headline: `${title} | ${loc || "Remote"}`,
      contact_target: target,
      email: "",
      website: "",
      linkedin_search: linkedinUrl(company, liHint),
      link: (j.url || "").trim(),
      date: "",
      signals: "arbeitnow",
      ats_funded: false,
    });
  }
  return out;
}

async function fetchHimalayas(roleRx, geoRx, badGeoRx, allowAnyLoc) {
  const data = await fetchJson("https://himalayas.app/jobs/api?limit=50", 4000);
  const out = [];
  for (const j of (data && data.jobs) || []) {
    const title = clean(j.title);
    const locs = Array.isArray(j.locationRestrictions) ? j.locationRestrictions.join(", ") : "";
    const loc = locs || "Worldwide";
    if (!title || !roleRx.test(title) || !locationOk(loc, true, geoRx, badGeoRx, allowAnyLoc)) continue;
    const company = clean(j.companyName);
    const [target, liHint] = roleContactTarget(title, company);
    const salary = j.minSalary ? `${j.currency || "$"}${j.minSalary}` : "";
    out.push({
      type: "hiring",
      source: "himalayas",
      company,
      headline: `${title} | ${loc}${salary ? " | " + salary : ""}`,
      contact_target: target,
      email: "",
      website: "",
      linkedin_search: linkedinUrl(company, liHint),
      link: (j.applicationLink || j.guid || "").trim(),
      date: "",
      signals: "himalayas",
      ats_funded: false,
    });
  }
  return out;
}

async function fetchJobicy(roleRx, geoRx, badGeoRx, allowAnyLoc) {
  const data = await fetchJson("https://jobicy.com/api/v2/remote-jobs?count=50", 4000);
  const out = [];
  for (const j of (data && data.jobs) || []) {
    const title = clean(j.jobTitle);
    const loc = clean(j.jobGeo) || "Worldwide";
    if (!title || !roleRx.test(title) || !locationOk(loc, true, geoRx, badGeoRx, allowAnyLoc)) continue;
    const company = clean(j.companyName);
    const [target, liHint] = roleContactTarget(title, company);
    out.push({
      type: "hiring",
      source: "jobicy",
      company,
      headline: `${title} | ${loc}`,
      contact_target: target,
      email: "",
      website: "",
      linkedin_search: linkedinUrl(company, liHint),
      link: (j.url || "").trim(),
      date: (j.pubDate || "").slice(0, 10),
      signals: "jobicy",
      ats_funded: false,
    });
  }
  return out;
}

async function fetchWorkingNomads(roleRx, geoRx, badGeoRx, allowAnyLoc) {
  const data = await fetchJson("https://www.workingnomads.com/api/exposed_jobs/", 4000);
  if (!Array.isArray(data)) return [];
  const out = [];
  for (const j of data.slice(0, 150)) {
    const title = clean(j.title);
    const loc = clean(j.location) || "Remote";
    if (!title || !roleRx.test(title) || !locationOk(loc, true, geoRx, badGeoRx, allowAnyLoc)) continue;
    const company = clean(j.company_name);
    const [target, liHint] = roleContactTarget(title, company);
    out.push({
      type: "hiring",
      source: "workingnomads",
      company,
      headline: `${title} | ${loc}`,
      contact_target: target,
      email: "",
      website: "",
      linkedin_search: linkedinUrl(company, liHint),
      link: (j.url || "").trim(),
      date: (j.pub_date || "").slice(0, 10),
      signals: "workingnomads",
      ats_funded: false,
    });
  }
  return out;
}

function loadConfig() {
  try {
    return JSON.parse(fs.readFileSync(path.join(process.cwd(), "config.json"), "utf-8"));
  } catch {
    return {
      roles: ["growth", "partnership", "founder's office", "gtm", "operations"],
      strong_roles: ["growth", "partnership", "founder's office", "gtm"],
      locations: ["worldwide", "anywhere", "global", "india", "remote"],
      exclude_locations: ["us only", "u.s. only", "us citizens? only"],
      seniority: ["intern", "entry", "junior", "new grad", "graduate"],
      topics: [],
      sources: {
        funding_feeds: [
          { name: "TechCrunch", url: "https://techcrunch.com/category/venture/feed/" },
          { name: "Inc42", url: "https://inc42.com/feed/" },
        ],
        hn_hiring: true,
        remotive: true,
        arbeitnow: true,
        ashby: ["linear", "ramp", "perplexity", "supabase", "posthog", "elevenlabs", "vercel"],
        greenhouse: ["figma", "stripe", "anthropic", "databricks", "airtable"],
      },
    };
  }
}

module.exports = async (req, res) => {
  if (req.method === "GET") {
    return res.status(200).json({ ok: true, runtime: "vercel-node" });
  }
  try {
    const body = typeof req.body === "string" ? JSON.parse(req.body || "{}") : req.body || {};
    const split = (v) => (v || "").split(",").map((x) => x.trim()).filter(Boolean);
    const cfg = loadConfig();
    const roles = split(body.roles);
    const topics = split(body.topics);
    const locations = split(body.locations);

    if (roles.length) {
      cfg.roles = roles;
      cfg.strong_roles = roles;
    }
    if (topics.length) cfg.topics = topics;
    cfg.locations = locations.length ? locations : ["worldwide", "anywhere", "global", "india", "remote"];

    const allowAnyLoc = cfg.locations.some((x) => ["any", "all", "*"].includes(x.toLowerCase()));
    const roleRx = roles.some((x) => ["any", "all", "*"].includes(x.toLowerCase())) ? /.+/ : compileRx(cfg.roles);
    const strongRx = compileRx(cfg.strong_roles);
    const geoRx = compileRx(cfg.locations, false);
    const badGeoRx = compileRx(cfg.exclude_locations, false);
    const entryRx = compileRx(cfg.seniority);
    const topicRx = cfg.topics && cfg.topics.length ? compileRx(cfg.topics, false) : null;
    const since = Math.floor(Date.now() / 1000) - (cfg.lookback_days || 30) * 86400;
    const src = cfg.sources || {};

    const tasks = [];
    for (const f of src.funding_feeds || []) {
      if (!f.url.includes("eu-startups")) {
        tasks.push(fetchText(f.url, 4000).then((xml) => ({ kind: "funding", rows: parseRss(xml, f.name, topicRx) })));
        if (f.name === "Sifted") {
          for (const pg of [2, 3]) {
            tasks.push(fetchText(`${f.url}?paged=${pg}`, 4000).then((xml) => ({ kind: "funding", rows: parseRss(xml, f.name, topicRx) })));
          }
        }
      }
    }
    tasks.push(fetchHnFundingYear(topicRx).then((rows) => ({ kind: "funding", rows })));
    if (src.hn_hiring) tasks.push(fetchHn(since, roleRx, geoRx, badGeoRx, allowAnyLoc).then((rows) => ({ kind: "hiring", rows })));
    for (const s of src.ashby || []) tasks.push(fetchAshby(s, roleRx, geoRx, badGeoRx, allowAnyLoc).then((rows) => ({ kind: "hiring", rows })));
    for (const s of src.greenhouse || []) tasks.push(fetchGreenhouse(s, roleRx, geoRx, badGeoRx, allowAnyLoc).then((rows) => ({ kind: "hiring", rows })));
    if (src.remotive) tasks.push(fetchRemotive(roleRx, geoRx, badGeoRx, allowAnyLoc).then((rows) => ({ kind: "hiring", rows })));
    tasks.push(fetchRemoteOK(roleRx, geoRx, badGeoRx, allowAnyLoc).then((rows) => ({ kind: "hiring", rows })));
    for (const pg of [1, 2, 3, 4]) {
      tasks.push(fetchArbeitnow(pg, roleRx, geoRx, badGeoRx, allowAnyLoc).then((rows) => ({ kind: "hiring", rows })));
    }
    tasks.push(fetchHimalayas(roleRx, geoRx, badGeoRx, allowAnyLoc).then((rows) => ({ kind: "hiring", rows })));
    tasks.push(fetchJobicy(roleRx, geoRx, badGeoRx, allowAnyLoc).then((rows) => ({ kind: "hiring", rows })));
    tasks.push(fetchWorkingNomads(roleRx, geoRx, badGeoRx, allowAnyLoc).then((rows) => ({ kind: "hiring", rows })));

    const settled = await Promise.allSettled(tasks);
    const funding = [];
    const hiring = [];
    for (const s of settled) {
      if (s.status !== "fulfilled") continue;
      if (s.value.kind === "funding") funding.push(...s.value.rows);
      else hiring.push(...s.value.rows);
    }

const STOP_WORDS = new Set(["startup", "startups", "raises", "raised", "seed", "series", "round", "funding", "million", "billion", "company", "platform", "ventures", "capital", "with", "from", "that", "this", "for", "and", "the", "new", "build", "make", "labs"]);
const AMOUNT_RX = /(?:\$|€|£|₹)\s?\d+(?:\.\d+)?\s?[mbk]/i;

function fundingTokens(r) {
  const words = `${r.company} ${r.headline}`.toLowerCase().replace(/[^a-z0-9\s]/g, " ").split(/\s+/)
    .filter((w) => w.length >= 4 && !STOP_WORDS.has(w));
  const amt = (r.headline.match(AMOUNT_RX) || [""])[0].toLowerCase().replace(/\s+/g, "");
  return { words: new Set(words), amt };
}

function isDupFunding(r, ck, seenFunding, ranked) {
  const tok = fundingTokens(r);
  for (const prev of seenFunding) {
    if (
      prev.ck === ck ||
      (prev.ck.length >= 5 && ck.includes(prev.ck)) ||
      (ck.length >= 5 && prev.ck.includes(ck)) ||
      (() => {
        let overlap = 0;
        for (const w of tok.words) {
          if (prev.words.has(w)) overlap++;
        }
        return overlap >= 2 || (tok.amt && tok.amt === prev.amt && overlap >= 1);
      })()
    ) {
      if (r.headline.length > ranked[prev.idx].headline.length && !/startup$/i.test(r.company)) {
        ranked[prev.idx] = { ...r, score: ranked[prev.idx].score, signals: ranked[prev.idx].signals, found_on: ranked[prev.idx].found_on };
        prev.ck = ck;
        prev.words = tok.words;
        prev.amt = tok.amt;
      }
      return true;
    }
  }
  seenFunding.push({ ck, words: tok.words, amt: tok.amt, idx: ranked.length });
  return false;
}

    const today = new Date().toISOString().slice(0, 10);
    const seen = new Set();
    const seenFunding = [];
    const ranked = [];
    for (const r of [...funding, ...hiring]) {
      if (r.type === "funding" && /^[$€£₹\d]/.test(r.company)) continue;
      const ck = r.company
        .toLowerCase()
        .replace(/\b(?:\d+(?:\.\d+)?[mbk]|seed|series\s*[a-d]|round|funding)\b/g, "")
        .replace(/[^a-z0-9]/g, "");
      if (!ck) continue;
      if (r.type === "funding") {
        if (isDupFunding(r, ck, seenFunding, ranked)) continue;
      } else {
        const rk = r.headline.slice(0, 40).toLowerCase().replace(/[^a-z0-9]/g, "");
        const key = `hiring|${ck}|${rk}`;
        if (seen.has(key)) continue;
        seen.add(key);
      }

      const text = `${r.headline} ${r.signals} ${r.company}`;
      let s = 0;
      const sig = [];
      if (r.type === "funding") { s += 3; sig.push("funded"); }
      if (strongRx.test(text)) { s += 3; sig.push("role fit"); }
      if (topicRx && topicRx.test(text)) { s += 3; sig.push("topic match"); }
      if (r.type === "hiring" && (geoRx.test(text) || r.ats_funded)) { s += 2; sig.push("remote/global"); }
      if (entryRx.test(text)) { s += 2; sig.push("entry-level"); }
      if (r.type === "hiring" && (r.ats_funded || FUNDED_RX.test(text))) { s += 2; sig.push("funded/YC"); }
      if (PAY_RX.test(text)) { s += 1; sig.push("pay listed"); }
      if (r.email) { s += 1; sig.push("email in post"); }

      if (s >= 2) {
        ranked.push({ ...r, score: s, signals: sig.join(", "), found_on: today });
      }
    }
    ranked.sort((a, b) => b.score - a.score);

    const summary = `Found ${ranked.length} matching prospects (${funding.length} funding signals, ${hiring.length} hidden/remote roles)`;
    return res.status(200).json({ ok: true, summary, rows: ranked });
  } catch (err) {
    return res.status(500).json({ ok: false, summary: `Error: ${err.message}`, rows: [] });
  }
};
