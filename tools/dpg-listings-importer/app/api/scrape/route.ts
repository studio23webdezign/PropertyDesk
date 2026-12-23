import { NextRequest, NextResponse } from "next/server";
import { load } from "cheerio";

export const runtime = "nodejs";
export const maxDuration = 60;

type Listing = {
  url: string; title: string; description: string; price: string;
  address: string; city: string; propertyType: string; status: string;
  bedrooms: string; bathrooms: string; garages: string; floorSize: string;
  erfSize: string; images: string[]; reference: string;
};

const HOSTS = new Set(["www.dpgprop.co.za", "dpgprop.co.za"]);
const UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36";
const clean = (v: string | undefined | null) => (v || "").replace(/\u00a0/g, " ").replace(/\s+/g, " ").trim();
const htmlEscape = (v: string) => v.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
const absolute = (src: string, base: string) => {
  try { const u = new URL(src, base); return /^https?:$/.test(u.protocol) ? u.href : ""; } catch { return ""; }
};
const meta = ($: ReturnType<typeof load>, names: string[]) => {
  for (const name of names) {
    const value = clean($(`meta[property="${name}"]`).attr("content") || $(`meta[name="${name}"]`).attr("content"));
    if (value) return value;
  }
  return "";
};
const firstText = ($: ReturnType<typeof load>, selectors: string[]) => {
  for (const selector of selectors) {
    const value = clean($(selector).first().text());
    if (value) return value;
  }
  return "";
};
function isPropertyUrl(raw: string, base: string) {
  try {
    const u = new URL(raw, base);
    return HOSTS.has(u.hostname) && /^\/results\/(?!agent\/)[^?#]+\/\d+\/?$/i.test(u.pathname);
  } catch { return false; }
}
function extractImages($: ReturnType<typeof load>, url: string, html: string) {
  // DPG's gallery is partly hydrated by JavaScript. Keep one best URL per
  // underlying media asset, rather than treating thumbnail transforms as photos.
  const found = new Map<string, { url: string; score: number }>();
  const add = (raw?: string) => {
    if (!raw) return;
    const decoded = raw.replace(/\\\//g, "/").replace(/&amp;/g, "&").replace(/&#x2F;/gi, "/").trim();
    const full = absolute(decoded, url);
    if (!full || !/d21tw07c6rnmp0\.cloudfront\.net\/media\/uploads\//i.test(full)) return;
    if (/\/(?:undefined|null)\//i.test(full)) return;
    if (/theme-settings|logo|icon|avatar|placeholder|agent|map|office/i.test(full)) return;
    if (!/\.(?:jpe?g|png|webp|avif)(?:[?#]|$)/i.test(full)) return;

    // Different DPG URLs often point to the same photo with different
    // _t_w_... thumbnail sizes and formats. Collapse those variants.
    const assetKey = full
      .replace(/_t_[^./?]+(?=\.(?:jpe?g|png|webp|avif))/i, "")
      .replace(/\.(?:jpe?g|png|webp|avif)(?:[?#].*)?$/i, "");
    const dimensions = full.match(/_w_(\d+)_h_(\d+)/i);
    const score = dimensions ? Number(dimensions[1]) * Number(dimensions[2]) : 0;
    const current = found.get(assetKey);
    if (!current || score > current.score) found.set(assetKey, { url: full, score });
  };

  add(meta($, ["og:image", "twitter:image"]));

  // Full-size gallery links and common lazy-load / responsive image attributes.
  $("a[href], img, source").each((_, el) => {
    const node = $(el);
    for (const attr of ["href", "data-src", "data-lazy-src", "data-original", "data-image", "data-large-image", "src"]) {
      add(node.attr(attr));
    }
    for (const attr of ["srcset", "data-srcset"]) {
      const candidates = (node.attr(attr) || "").split(",").map(x => x.trim().split(/\s+/)[0]).filter(Boolean);
      for (const candidate of candidates) add(candidate);
    }
  });

  // Gallery images are also embedded in the page's hydration/JSON payload,
  // which Cheerio does not expose as DOM image elements.
  const rawUrls = html.match(/https?:\\?\/\\?\/d21tw07c6rnmp0\.cloudfront\.net\\?\/media\\?\/uploads\\?\/[^"'\\\s<>]+/gi) || [];
  for (const raw of rawUrls) add(raw.replace(/[),;]+$/, ""));

  return [...found.values()].map(item => item.url).slice(0, 40);
}
function parseDetail(html: string, url: string): Listing {
  const $ = load(html);
  const rawTitle = meta($, ["og:title"]) || firstText($, ["main h1", "h1", ".property-title", ".listing-title"]) || clean($("title").text());
  const title = rawTitle.replace(/\s*\|\s*Dormehl Phalane Property Group\s*$/i, "").trim();
  const main = $("main").length ? $("main") : $("body");
  const mainText = clean(main.text());
  const pageText = clean($("body").text());
  const source = mainText || pageText;
  const pick = (patterns: RegExp[], input = source) => {
    for (const re of patterns) { const m = input.match(re); if (m?.[1]) return clean(m[1]); }
    return "";
  };

  const price = pick([/(R\s?[\d,]+(?:\.\d{2})?(?:\s?(?:pm|per month|p\/m))?)/i]);
  const reference = pick([/Web\s+Ref\.?\s*([A-Z0-9-]+)/i, /Reference\s*(?:No\.?|Number)?\s*[:#-]?\s*([A-Z0-9-]+)/i]);
  const address = firstText($, ["[itemprop=streetAddress]", ".property-address", ".listing-address"]);
  const locationHeading = firstText($, ["main h2", "h2"]).split(/Features|Finance/i)[0].trim();
  // DPG's route encodes city and suburb when no street-address field is published.
  const routeParts = new URL(url).pathname.split("/").filter(Boolean);
  const placeParts = routeParts.length >= 6 ? routeParts.slice(-4, -2) : [];
  const humanize = (part: string) => part.split("-").filter(Boolean).map(word => word[0].toUpperCase() + word.slice(1)).join(" ");
  const routeLocation = placeParts.length === 2 ? `${humanize(placeParts[1])}, ${humanize(placeParts[0])}` : "";
  const city = locationHeading || routeLocation || address.split(",").slice(-1)[0]?.trim() || "";

  // Prefer the labelled summary/features values; narrative text may mention different room counts.
  const bedrooms = pick([/(\d+)\s*Bedrooms?\b/i, /(\d+)\s*Beds?\b/i]);
  const bathrooms = pick([/(\d+)\s*Bathrooms?\b/i, /(\d+)\s*Baths?\b/i]);
  const garageMatch = source.match(/garage\s+that\s+accommodates\s+(\d+)\s+vehicles/i)
    || source.match(/(\d+)\s+Garages?\b/i)
    || source.match(/(\d+)\s+Garage\b/i);
  const garages = garageMatch?.[1] || "";
  const floorSize = pick([/Floor\s+size\s*([\d,.]+\s*(?:m²|m2|sqm))/i, /Building\s+size\s*([\d,.]+\s*(?:m²|m2|sqm))/i]);
  const erfSize = pick([/(?:Land|Erf)\s+size\s*([\d,.]+\s*(?:Ha|ha|m²|m2|sqm))/i]);

  // Extract listing content from the full document body. DPG section tabs are
  // not consistently nested in <main>, which caused the old selector to miss them.
  const descriptionNodes = $("body").find("h1, h2, h3, p, li, dt, dd").toArray();
  const descriptionParts: string[] = [];
  const seenDescription = new Set<string>();
  let started = false;
  let finished = false;
  for (const el of descriptionNodes) {
    const node = $(el);
    if (node.closest("nav, header, footer, form, aside, script, style").length) continue;
    const text = clean(node.text());
    if (!text) continue;
    const tag = (el as any).tagName?.toLowerCase();
    if (tag === "h1" && !started) {
      started = true;
      descriptionParts.push("<h1>" + htmlEscape(text.replace(/\s*\|\s*Dormehl Phalane Property Group\s*$/i, "")) + "</h1>");
      descriptionParts.push("<h2>Overview</h2>");
      continue;
    }
    if (!started || finished) continue;
    if (/^finance$/i.test(text) || /^disclaimer$/i.test(text)) { finished = true; continue; }
    if (/^(overview|features|location)$/i.test(text)) {
      descriptionParts.push("<h2>" + htmlEscape(text) + "</h2>");
      continue;
    }
    if (/dormehl phalane property group|show phone number|view my listings|request info|contact agent|contact me|newsletter|property alerts|send|print|download brochure|share this listing|street map|street view|google map for|monthly bond repayment|total amount repayable|monthly repayment|calculators?:|transfer costs|bond affordability|please send me more information|can.t find what you.re looking for|^r\s?[\d,]+(?:\.\d{2})?$|this site is protected|recaptcha/i.test(text)) continue;
    if (text.length < 2 || seenDescription.has(text)) continue;
    seenDescription.add(text);
    if (tag === "h2" || tag === "h3") descriptionParts.push("<h3>" + htmlEscape(text) + "</h3>");
    else if (tag === "li") descriptionParts.push("<ul><li>" + htmlEscape(text) + "</li></ul>");
    else if (tag === "dt" || tag === "dd") descriptionParts.push("<p><strong>" + htmlEscape(text) + "</strong></p>");
    else descriptionParts.push("<p>" + htmlEscape(text) + "</p>");
  }
  const description = descriptionParts.length ? descriptionParts.join("\n") : "<p>" + htmlEscape(meta($, ["og:description", "description"])) + "</p>";

  const pathParts = new URL(url).pathname.split("/").filter(Boolean);
  const category = pathParts[1] || "";
  const propertyType = /agricultural|farm/i.test(category) || /farm/i.test(title) ? "Farm"
    : /residential/i.test(category) ? (title.match(/(House|Apartment|Townhouse|Flat|Duplex)/i)?.[1] || "Residential")
    : /commercial/i.test(category) ? "Commercial"
    : /industrial/i.test(category) ? "Industrial"
    : /retail/i.test(category) ? "Retail"
    : /vacant-land/i.test(category) ? "Vacant Land"
    : title.match(/(House|Apartment|Townhouse|Vacant Land|Commercial|Industrial|Duplex|Flat|Farm)/i)?.[1] || "";
  const status = /to-let|for-rent|rental/i.test(url) ? "For Rent" : "For Sale";
  return { url, title, description, price, address, city, propertyType, status, bedrooms, bathrooms, garages, floorSize, erfSize, images: extractImages($, url, html), reference };
}

async function fetchListing(url: string, referer?: string): Promise<Listing> {
  const response = await fetch(url, {
    headers: { "User-Agent": UA, "Accept": "text/html,application/xhtml+xml", ...(referer ? { Referer: referer } : {}) },
    redirect: "follow", signal: AbortSignal.timeout(18000)
  });
  if (!response.ok) throw new Error(`Listing page returned HTTP ${response.status}`);
  const finalUrl = response.url || url;
  if (!isPropertyUrl(finalUrl, url)) throw new Error("DPG redirected this URL to a category or non-listing page; it was rejected.");
  const html = await response.text();
  const listing = parseDetail(html, finalUrl);
  if (!listing.title || /properties?\s*\|\s*dormehl|browse our selection/i.test(listing.title)) {
    throw new Error("The page did not contain an individual property listing.");
  }
  return listing;
}

export async function POST(req: NextRequest) {
  try {
    const body = await req.json() as { agentUrl?: string; startPage?: number; endPage?: number };
    const sourceUrl = new URL(body.agentUrl || "");
    if (!HOSTS.has(sourceUrl.hostname)) return NextResponse.json({ error: "Enter a DPG Property Group URL." }, { status: 400 });

    // A single detail URL can be tested directly without scanning agent pagination.
    if (isPropertyUrl(sourceUrl.href, sourceUrl.href)) {
      const listing = await fetchListing(sourceUrl.href);
      return NextResponse.json({ listings: [listing], discovered: 1, extracted: 1, pageErrors: [], note: "" });
    }
    if (!sourceUrl.pathname.includes("/results/agent/")) {
      return NextResponse.json({ error: "Use an individual DPG property URL ending in a numeric listing ID, or an agent results URL." }, { status: 400 });
    }

    const start = Math.max(1, Math.floor(Number(body.startPage) || 1));
    const end = Math.min(start + 30, Math.max(start, Math.floor(Number(body.endPage) || start)));
    const headers = { "User-Agent": UA, "Accept": "text/html,application/xhtml+xml" };
    const detailUrls = new Set<string>();
    const pageErrors: string[] = [];
    for (let page = start; page <= end; page++) {
      const pageUrl = new URL(sourceUrl.href);
      pageUrl.searchParams.set("page", String(page));
      try {
        const response = await fetch(pageUrl, { headers, redirect: "follow", signal: AbortSignal.timeout(18000) });
        if (!response.ok) { pageErrors.push(`Page ${page}: HTTP ${response.status}`); continue; }
        const $ = load(await response.text());
        $("a[href]").each((_, el) => {
          const href = $(el).attr("href") || "";
          if (isPropertyUrl(href, pageUrl.href)) detailUrls.add(new URL(href, pageUrl.href).href.split("#")[0]);
        });
      } catch (error) {
        pageErrors.push(`Page ${page}: ${error instanceof Error ? error.message : "request failed"}`);
      }
    }

    const urls = [...detailUrls].slice(0, 250);
    const listings: Listing[] = [];
    for (let i = 0; i < urls.length; i += 4) {
      const batch = await Promise.all(urls.slice(i, i + 4).map(async url => {
        try { return await fetchListing(url, sourceUrl.href); } catch { return null; }
      }));
      listings.push(...batch.filter((x): x is Listing => !!x));
    }
    return NextResponse.json({
      listings, discovered: urls.length, extracted: listings.length, pageErrors,
      note: listings.length ? "" : "No individual property pages were extracted. Confirm the selected agent pages contain property links, or use a direct property URL."
    });
  } catch (error) {
    return NextResponse.json({ error: error instanceof Error ? error.message : "Scrape failed" }, { status: 500 });
  }
}
