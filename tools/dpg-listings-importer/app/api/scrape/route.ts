import { NextRequest, NextResponse } from "next/server";
import { load } from "cheerio";
import { extractDpgStructuredFields } from "./dpg-structured";

export const runtime = "nodejs";
export const maxDuration = 60;

export type Listing = {
  url: string; title: string; description: string; price: string;
  address: string; city: string; propertyType: string; status: string;
  bedrooms: string; bathrooms: string; garages: string; floorSize: string;
  erfSize: string; images: string[]; reference: string;
  suburb: string; province: string; country: string; currency: string;
  latitude: string; longitude: string; agentName: string; agentPhone: string;
  agentUrl: string; listingId: string; branchId: string; features: string[];
  datePosted: string; dateModified: string;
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

  return [...found.values()].map(item => item.url);
}
export function parseDetail(html: string, url: string): Listing {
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
  const routeCity = placeParts.length === 2 ? humanize(placeParts[0]) : "";
  const routeSuburb = placeParts.length === 2 ? humanize(placeParts[1]) : "";
  const routeLocation = routeCity && routeSuburb ? `${routeSuburb}, ${routeCity}` : routeCity || routeSuburb;
  const city = routeCity || address.split(",").slice(-1)[0]?.trim() || locationHeading;

  // Prefer the labelled summary/features values; narrative text may mention different room counts.
  const bedrooms = pick([/(\d+)\s*Bedrooms?\b/i, /(\d+)\s*Beds?\b/i]);
  const bathrooms = pick([/(\d+)\s*Bathrooms?\b/i, /(\d+)\s*Baths?\b/i]);
  const garageMatch = source.match(/garage\s+that\s+accommodates\s+(\d+)\s+vehicles/i)
    || source.match(/(\d+)\s+Garages?\b/i)
    || source.match(/(\d+)\s+Garage\b/i);
  const garages = garageMatch?.[1] || "";
  const floorSize = pick([/Floor\s+size\s*([\d,.]+\s*(?:m²|m2|sqm))/i, /Building\s+size\s*([\d,.]+\s*(?:m²|m2|sqm))/i]);
  const erfSize = pick([/(?:Land|Erf)\s+size\s*([\d,.]+\s*(?:Ha|ha|m²|m2|sqm))/i]);

  // Preserve the source page's semantic HTML from its tab panels. DPG renders
  // Overview / Features / Location as separate panels; rebuilding paragraphs
  // from body text loses nested formatting and misses content in div-based copy.
  const allowedTags = new Set(["h1","h2","h3","h4","h5","h6","p","ul","ol","li","strong","b","em","i","u","br","div","span","blockquote"]);
  const cleanPanelHtml = (root: ReturnType<typeof load>, panel: any): string => {
    const copy = root("<div></div>");
    const cleanNode = (source: any, target: any) => {
      source.contents().each((_: number, child: any) => {
        if (child.type === "text") {
          target.append(root("<span></span>").text(child.data || "").html() || "");
          return;
        }
        if (child.type !== "tag") return;
        const tag = String(child.name || "").toLowerCase();
        const node = root(child);
        if (node.is("script,style,nav,header,footer,form,aside,button,iframe,svg")) return;
        if (/^(agent|contact|finance-calculator|calculator|map|social|share)/i.test(node.attr("class") || "")) return;
        if (allowedTags.has(tag)) {
          const out = root("<" + tag + "></" + tag + ">");
          cleanNode(node, out);
          target.append(out);
        } else {
          // Keep the textual/semantic children of layout wrappers.
          cleanNode(node, target);
        }
      });
    };
    cleanNode(root(panel), copy);
    return copy.html() || "";
  };

  // Extract the actual marketing copy, not the title/feature summary.
  // DPG's Overview tab can be a link to a differently named panel, and some
  // page layouts place the narrative directly in the main content instead.
  const overviewLink = $("a,[role='tab'],button").filter((_, el) =>
    clean($(el).text()).toLowerCase() === "overview"
  ).first();
  const targetValues = [
    overviewLink.attr("href"),
    overviewLink.attr("data-bs-target"),
    overviewLink.attr("data-target"),
    overviewLink.attr("aria-controls") ? "#" + overviewLink.attr("aria-controls") : ""
  ].filter((value): value is string => !!value);
  const overviewSelectors = [
    ...targetValues,
    "#overview",
    "[id*='overview' i]",
    "[data-tab='overview']",
    "[aria-labelledby*='overview' i]"
  ];
  let overviewPanel: any = null;
  for (const selector of overviewSelectors) {
    let candidate: any;
    try { candidate = $(selector).first(); } catch { continue; }
    const candidateText = clean(candidate?.text());
    // Reject tab wrappers and metadata-only matches. A genuine Overview
    // panel contains substantive marketing copy, not just a title or sizes.
    if (candidate?.length && candidateText.length >= 180 &&
        !/^(overview|features|location|finance)$/i.test(candidateText)) {
      overviewPanel = candidate;
      break;
    }
  }

  const descriptionParts: string[] = [];
  if (overviewPanel) {
    const overviewHtml = cleanPanelHtml($, overviewPanel);
    const overviewText = clean(overviewPanel.text());
    if (overviewHtml && overviewText.length >= 180) descriptionParts.push(overviewHtml);
  }

  // Fallback: find the listing heading first, then collect the narrative
  // blocks that follow it. Only look for the Features boundary AFTER the
  // listing heading; DPG also has a Features tab before the heading.
  if (!descriptionParts.length) {
    const ordered = main.find("h1,h2,h3,h4,h5,h6,p,li,blockquote,dt,dd,div,span").toArray();
    const titleIndex = ordered.findIndex((node: any) =>
      /^h1$/i.test(node.name || "") && clean($(node).text()).length > 3
    );
    const startIndex = titleIndex >= 0 ? titleIndex + 1 : 0;
    let limit = ordered.length;
    for (let i = startIndex; i < ordered.length; i++) {
      const node: any = ordered[i];
      const tag = String(node.name || "").toLowerCase();
      const nodeText = clean($(node).text());
      if (/^h[1-6]$/.test(tag) && /^(features|location|finance)$/i.test(nodeText)) {
        limit = i;
        break;
      }
    }

    const blocks: string[] = [];
    const seen = new Set<string>();
    for (let i = startIndex; i < limit; i++) {
      const node: any = ordered[i];
      const tag = String(node.name || "").toLowerCase();
      const nodeText = clean($(node).text());
      if (!nodeText || seen.has(nodeText)) continue;
      if (/^(overview|features|location|finance|contact agent|request info|print)$/i.test(nodeText)) continue;
      if (/^(web ref\.?|land size|floor size|monthly bond repayment|r[\d,.]+)$/i.test(nodeText)) continue;
      if (/^(denga mukwevho|show phone number|view my listings)$/i.test(nodeText)) continue;
      // Do not emit a wrapper and its nested paragraphs/list items twice.
      const hasContentChild = $(node).find("p,li,blockquote,h1,h2,h3,h4,h5,h6,dt,dd").length > 0;
      if (hasContentChild && tag !== "li" && tag !== "dt" && tag !== "dd") continue;
      if (nodeText.length < 30) continue;
      const htmlBlock = cleanPanelHtml($, node);
      if (htmlBlock) {
        blocks.push(htmlBlock);
        seen.add(nodeText);
      }
    }
    if (blocks.length) descriptionParts.push(blocks.join("\\n"));
  }

  // Only use the meta description if no substantive marketing copy exists.
  let description = descriptionParts.length
    ? descriptionParts.join("\\n")
    : "<p>" + htmlEscape(meta($, ["og:description", "description"])) + "</p>";

  // Some DPG templates expose the marketing copy as ordinary paragraphs
  // rather than a labelled Overview panel. Recover those paragraphs when
  // the first pass only captured a heading or a short teaser.
  if (clean(load(description).root().text()).length < 120) {
    const paragraphs: string[] = [];
    main.find("p, li, blockquote").each((_, node) => {
      const text = clean($(node).text());
      if (text.length < 35 || /^(features|location|finance|contact agent|request info|print)$/i.test(text)) return;
      if (/monthly bond repayment|date listed|time listed|land size|floor size/i.test(text) && text.length < 80) return;
      const htmlBlock = cleanPanelHtml($, node);
      if (htmlBlock && !paragraphs.includes(htmlBlock)) paragraphs.push(htmlBlock);
    });
    if (paragraphs.join("").length > clean(load(description).root().text()).length) {
      description = paragraphs.join("\\n");
    }
  }

  // Keep DPG's separate Features / Sizes / Listing Info facts in the
  // description too; these are often outside the Overview tab.
  const featureBlock = source.match(/\\bFeatures\\s+([\\s\\S]*?)(?:\\s+Location\\b|\\s+Finance\\b)/i)?.[1] || "";
  if (clean(featureBlock).length > 8) {
    const featureHtml = "<section class=\"dpg-source-features\"><h2>Features and listing information</h2><p>" + htmlEscape(clean(featureBlock)) + "</p></section>";
    if (!description.includes("dpg-source-features")) description += "\\n" + featureHtml;
  }

  const pathParts = new URL(url).pathname.split("/").filter(Boolean);
  const category = pathParts[1] || "";
  // Use the actual listing title/type before the broad DPG category route.
  // DPG sometimes places vacant land under its agricultural results section.
  const titleType = title.match(/(Vacant Land|Smallholding|Farm|House|Apartment|Townhouse|Flat|Duplex|Commercial|Industrial|Retail|Office|Warehouse|Building|Lodge|Place of Worship)/i)?.[1] || "";
  const propertyType = titleType || (/agricultural|farm/i.test(category) ? "Farm"
    : /residential/i.test(category) ? "Residential"
    : /commercial/i.test(category) ? "Commercial"
    : /industrial/i.test(category) ? "Industrial"
    : /retail/i.test(category) ? "Retail"
    : /vacant-land/i.test(category) ? "Vacant Land" : "");
  const status = /to-let|for-rent|rental/i.test(url) ? "For Rent" : "For Sale";
  const structured = extractDpgStructuredFields(html, url);
  return {
    url, title, description,
    // The visible asking price on DPG's page is authoritative. Embedded event
    // payloads can contain unrelated numeric values (e.g. 81 instead of R15.2m).
    price: price || structured.price,
    address, city,
    propertyType, status, bedrooms, bathrooms, garages,
    floorSize: structured.floorSize ? Number(structured.floorSize).toLocaleString("en-ZA") + " " + structured.floorSizeUnit : floorSize,
    erfSize: structured.landSize ? Number(structured.landSize).toLocaleString("en-ZA") + " " + structured.landSizeUnit : erfSize,
    images: extractImages($, url, html), reference: reference || structured.listingId,
    suburb: structured.suburb || routeSuburb, province: structured.province, country: structured.country,
    currency: structured.currency, latitude: structured.latitude, longitude: structured.longitude,
    agentName: structured.agentName, agentPhone: structured.agentPhone, agentUrl: structured.agentUrl,
    listingId: structured.listingId, branchId: structured.branchId, features: structured.features,
    datePosted: structured.datePosted || pick([/Date Listed\\s+(\\d{2}-\\d{2}-\\d{2,4})/i]), dateModified: structured.dateModified || pick([/Date Modified\\s+(\\d{2}-\\d{2}-\\d{2,4})/i])
  };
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
    const pageNumbers = Array.from({ length: end - start + 1 }, (_, index) => start + index);
    // Fetch result pages in small parallel batches, then detail pages in
    // larger batches so a full agent inventory can finish within the
    // serverless request window without opening hundreds of connections.
    for (let i = 0; i < pageNumbers.length; i += 4) {
      const batch = await Promise.all(pageNumbers.slice(i, i + 4).map(async page => {
        const pageUrl = new URL(sourceUrl.href);
        pageUrl.searchParams.set("page", String(page));
        try {
          const response = await fetch(pageUrl, { headers, redirect: "follow", signal: AbortSignal.timeout(18000) });
          if (!response.ok) return { page, html: "", error: `HTTP ${response.status}` };
          return { page, html: await response.text(), error: "" };
        } catch (error) {
          return { page, html: "", error: error instanceof Error ? error.message : "request failed" };
        }
      }));
      for (const result of batch) {
        if (result.error) { pageErrors.push(`Page ${result.page}: ${result.error}`); continue; }
        const $ = load(result.html);
        $("a[href]").each((_, el) => {
          const href = $(el).attr("href") || "";
          if (isPropertyUrl(href, sourceUrl.href)) detailUrls.add(new URL(href, sourceUrl.href).href.split("#")[0]);
        });
      }
    }

    const urls = [...detailUrls].slice(0, 250);
    const listings: Listing[] = [];
    const detailConcurrency = 10;
    for (let i = 0; i < urls.length; i += detailConcurrency) {
      const batch = await Promise.all(urls.slice(i, i + detailConcurrency).map(async url => {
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
