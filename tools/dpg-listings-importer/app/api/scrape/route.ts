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

const clean = (v: string | undefined | null) => (v || "").replace(/\s+/g, " ").trim();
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
function parseDetail(html: string, url: string): Listing {
  const $ = load(html);
  const title = meta($, ["og:title"]) || firstText($, ["h1", ".property-title", ".listing-title"]) || clean($("title").text());
  const description = meta($, ["og:description", "description"]) || firstText($, [".property-description", ".listing-description", "[class*=description]", "main"]);
  const bodyText = clean($("body").text());
  const pick = (patterns: RegExp[]) => {
    for (const re of patterns) { const m = bodyText.match(re); if (m?.[1]) return clean(m[1]); }
    return "";
  };
  const images = new Set<string>();
  const og = meta($, ["og:image"]);
  if (og) images.add(absolute(og, url));
  $("img").each((_, el) => {
    const src = $(el).attr("data-src") || $(el).attr("data-lazy-src") || $(el).attr("src") || "";
    const full = absolute(src, url);
    if (full && !/logo|icon|avatar|placeholder/i.test(full)) images.add(full);
  });
  $("source[srcset], img[srcset]").each((_, el) => {
    const srcset = $(el).attr("srcset") || "";
    const candidate = srcset.split(",").pop()?.trim().split(/\s+/)[0];
    if (candidate) images.add(absolute(candidate, url));
  });
  const price = pick([/(R\s?[\d,.]+(?:\s?(?:pm|per month|p\/m))?)/i, /(ZAR\s?[\d,.]+)/i]);
  const address = firstText($, ["[class*=address]", "[itemprop=address]", ".property-address"]) || pick([/(?:Address)\s*:?\s*([^|]{5,90})/i]);
  const reference = pick([/(?:ref(?:erence)?\s*(?:no|number)?|listing\s*id)\s*[:#-]?\s*([A-Z0-9-]{4,})/i]);
  const value = (label: string) => pick([new RegExp(label + "\\s*[:：]?\\s*(\\d+(?:\\.\\d+)?)", "i")]);
  const city = address.split(",").slice(-1)[0]?.trim() || "";
  const propertyType = pick([/(House|Apartment|Townhouse|Vacant Land|Farm|Commercial|Industrial|Duplex|Flat|Plot)/i]);
  const status = /for rent|to let|rental/i.test(bodyText) ? "For Rent" : "For Sale";
  return {
    url, title, description, price, address, city, propertyType, status,
    bedrooms: value("bedrooms?|beds?"), bathrooms: value("bathrooms?|baths?"),
    garages: value("garages?|garage"), floorSize: value("(?:floor|building)\\s*size"),
    erfSize: value("(?:erf|land)\\s*size"),
    images: [...images].filter(Boolean).slice(0, 30), reference,
  };
}

export async function POST(req: NextRequest) {
  try {
    const body = await req.json() as { agentUrl?: string; startPage?: number; endPage?: number };
    const agentUrl = new URL(body.agentUrl || "");
    if (agentUrl.hostname !== "www.dpgprop.co.za" && agentUrl.hostname !== "dpgprop.co.za") {
      return NextResponse.json({ error: "Only dpgprop.co.za URLs are accepted." }, { status: 400 });
    }
    const start = Math.max(1, Number(body.startPage) || 1);
    const end = Math.min(start + 30, Math.max(start, Number(body.endPage) || start));
    const headers = { "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36", "Accept": "text/html,application/xhtml+xml" };
    const detailUrls = new Set<string>();
    const pageErrors: string[] = [];
    for (let page = start; page <= end; page++) {
      const pageUrl = new URL(agentUrl.href);
      pageUrl.searchParams.set("page", String(page));
      const response = await fetch(pageUrl, { headers, redirect: "follow", signal: AbortSignal.timeout(18000) });
      if (!response.ok) { pageErrors.push(`Page ${page}: HTTP ${response.status}`); continue; }
      const html = await response.text();
      const $ = load(html);
      $("a[href]").each((_, el) => {
        const href = absolute($(el).attr("href") || "", pageUrl.href);
        if (!href || !/dpgprop\.co\.za$/.test(new URL(href).hostname)) return;
        if (href.includes("/results/") && !href.includes("/results/agent/") && !/[?&]page=/.test(href)) detailUrls.add(href.split("#")[0]);
      });
    }
    const urls = [...detailUrls].slice(0, 250);
    const listings: Listing[] = [];
    for (let i = 0; i < urls.length; i += 4) {
      const batch = await Promise.all(urls.slice(i, i + 4).map(async url => {
        try {
          const response = await fetch(url, { headers, redirect: "follow", signal: AbortSignal.timeout(18000) });
          if (!response.ok) return null;
          return parseDetail(await response.text(), url);
        } catch { return null; }
      }));
      listings.push(...batch.filter((x): x is Listing => !!x && !!x.title));
    }
    return NextResponse.json({ listings, discovered: urls.length, extracted: listings.length, pageErrors, note: listings.length ? "" : "No listings could be extracted. DPG may be blocking server requests or rendering content in the browser. Use the HTML ZIP fallback described in the app." });
  } catch (error) {
    return NextResponse.json({ error: error instanceof Error ? error.message : "Scrape failed" }, { status: 500 });
  }
}
