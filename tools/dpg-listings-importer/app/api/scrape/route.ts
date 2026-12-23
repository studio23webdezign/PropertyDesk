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
const clean = (v: string | undefined | null) => (v || "").replace(/\\s+/g, " ").trim();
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
    return HOSTS.has(u.hostname) && /^\\/results\\/(?!agent\\/)[^?#]+\\/\\d+\\/?$/i.test(u.pathname);
  } catch { return false; }
}
function extractImages($: ReturnType<typeof load>, url: string) {
  const found = new Set<string>();
  const add = (raw?: string) => {
    if (!raw) return;
    const full = absolute(raw, url);
    if (full && /cloudfront\\.net\\/media\\/uploads\\//i.test(full) && !/theme-settings|logo|icon|avatar|placeholder/i.test(full)) found.add(full);
  };
  add(meta($, ["og:image"]));
  // Gallery links generally contain the full-size image; prefer these over thumbnail src values.
  $("a[href]").each((_, el) => {
    const href = $(el).attr("href") || "";
    if (/cloudfront\\.net\\/media\\/uploads\\//i.test(href)) add(href);
  });
  $("img").each((_, el) => {
    const node = $(el);
    for (const attr of ["data-src", "data-lazy-src", "data-original", "src"]) add(node.attr(attr));
    for (const attr of ["srcset", "data-srcset"]) {
      const srcset = node.attr(attr) || "";
      const candidate = srcset.split(",").map(x => x.trim().split(/\\s+/)[0]).filter(Boolean).pop();
      add(candidate);
    }
  });
  return [...found].slice(0, 30);
}
function parseDetail(html: string, url: string): Listing {
  const $ = load(html);
  const title = meta($, ["og:title"]) || firstText($, ["main h1", "h1", ".property-title", ".listing-title"]) || clean($("title").text());
  const bodyText = clean($("body").text());
  const mainText = clean($("main").text()) || bodyText;
  const pick = (patterns: RegExp[], source = mainText) => {
    for (const re of patterns) { const m = source.match(re); if (m?.[1]) return clean(m[1]); }
    return "";
  };

  const price = pick([/(R\\s?[\\d,]+(?:\\.\\d{2})?(?:\\s?(?:pm|per month|p\\/m))?)/i]);
  const reference = pick([/Web\\s+Ref\\.?\\s*([A-Z0-9-]+)/i, /Reference\\s*(?:No\\.?|Number)?\\s*[:#-]?\\s*([A-Z0-9-]+)/i]);
  const locationHeading = firstText($, ["main h2", "h2"]);
  const location = locationHeading && !/features|overview|finance/i.test(locationHeading) ? locationHeading : "";
  const address = firstText($, ["[itemprop=streetAddress]", ".property-address", ".listing-address"]);
  const city = location || address.split(",").slice(-1)[0]?.trim() || "";

  const numberAfter = (label: string) => pick([
    new RegExp("(\\\\d+(?:\\\\.\\\\d+)?)\\\\s*(?:" + label + ")\\\\b", "i"),
    new RegExp("(?: " + label + ")\\\\s*[:：]?\\\\s*(\\\\d+(?:\\\\.\\\\d+)?)", "i")
  ]);
  const bedrooms = pick([/(\\d+)\\s+Bedrooms?\\b/i, /(\\d+)\\s+Beds?\\b/i]);
  const bathrooms = pick([/(\\d+)\\s+Bathrooms?\\b/i, /(\\d+)\\s+Baths?\\b/i]);
  const garages = pick([/(\\d+)\\s+Garages?\\b/i, /(\\d+)\\s+Garage\\b/i]);
  const floorSize = pick([/Floor\\s+size\\s*([\\d,.]+\\s*(?:m²|m2|sqm))/i, /Building\\s+size\\s*([\\d,.]+\\s*(?:m²|m2|sqm))/i]);
  const erfSize = pick([/(?:Land|Erf)\\s+size\\s*([\\d,.]+\\s*(?:Ha|ha|m²|m2|sqm))/i]);

  // Keep the actual overview paragraphs; do not use the full page text as a description.
  let description = meta($, ["og:description", "description"]);
  const paragraphs = $("main p").map((_, el) => clean($(el).text())).get().filter(text =>
    text.length > 35 && !/disclaimer|prospective purchasers|monthly bond repayment|contact me/i.test(text)
  );
  if (paragraphs.length) description = paragraphs.join("\\n\\n");
  if (!description) {
    const overview = mainText.match(/(?:Overview)([\\s\\S]*?)(?:Features|Location|Finance)/i);
    if (overview?.[1]) description = clean(overview[1]);
  }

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
  return {
    url, title, description, price, address, city, propertyType, status,
    bedrooms, bathrooms, garages, floorSize, erfSize,
    images: extractImages($, url), reference
  };
}

export async function POST(req: NextRequest) {
  try {
    const body = await req.json() as { agentUrl?: string; startPage?: number; endPage?: number };
    const agentUrl = new URL(body.agentUrl || "");
    if (!HOSTS.has(agentUrl.hostname) || !agentUrl.pathname.includes("/results/agent/")) {
      return NextResponse.json({ error: "Only DPG agent results URLs are accepted." }, { status: 400 });
    }
    const start = Math.max(1, Math.floor(Number(body.startPage) || 1));
    const end = Math.min(start + 30, Math.max(start, Math.floor(Number(body.endPage) || start)));
    const headers = { "User-Agent": UA, "Accept": "text/html,application/xhtml+xml" };
    const detailUrls = new Set<string>();
    const pageErrors: string[] = [];
    for (let page = start; page <= end; page++) {
      const pageUrl = new URL(agentUrl.href);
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
        try {
          const response = await fetch(url, { headers: { ...headers, Referer: agentUrl.href }, redirect: "follow", signal: AbortSignal.timeout(18000) });
          if (!response.ok) return null;
          const listing = parseDetail(await response.text(), url);
          // Reject generic/search pages even if the source returned an unexpected redirect.
          return listing.title && !/properties?\\s*\\|\\s*dormehl|browse our selection/i.test(listing.title) ? listing : null;
        } catch { return null; }
      }));
      listings.push(...batch.filter((x): x is Listing => !!x));
    }
    return NextResponse.json({
      listings, discovered: urls.length, extracted: listings.length, pageErrors,
      note: listings.length ? "" : "No individual property pages were extracted. Confirm the selected agent pages contain property links, or upload the saved HTML ZIP."
    });
  } catch (error) {
    return NextResponse.json({ error: error instanceof Error ? error.message : "Scrape failed" }, { status: 500 });
  }
}
