import { load } from "cheerio";

export type DpgStructuredFields = {
  price: string;
  currency: string;
  suburb: string;
  province: string;
  country: string;
  latitude: string;
  longitude: string;
  agentName: string;
  agentPhone: string;
  agentUrl: string;
  listingId: string;
  branchId: string;
  landSize: string;
  landSizeUnit: string;
  floorSize: string;
  floorSizeUnit: string;
  features: string[];
  datePosted: string;
  dateModified: string;
};

type RecordValue = Record<string, any>;
const text = (v: any): string => {
  if (v == null) return "";
  if (typeof v === "string" || typeof v === "number") return String(v).trim();
  if (Array.isArray(v)) return v.map(text).filter(Boolean).join(", ");
  if (typeof v === "object") return text(v.name ?? v.value ?? v["@value"] ?? v.url);
  return "";
};
const isType = (v: RecordValue, type: string) =>
  Array.isArray(v["@type"]) ? v["@type"].includes(type) : v["@type"] === type;

function readAssignedObject(html: string, key: string): RecordValue {
  const match = html.match(new RegExp("(?:window\\.)?" + key + "\\s*=\\s*"));
  if (!match || match.index === undefined) return {};
  const start = html.indexOf("{", match.index + match[0].length);
  if (start < 0) return {};
  let depth = 0, quote = "", escaped = false;
  for (let i = start; i < html.length; i++) {
    const ch = html[i];
    if (quote) {
      if (escaped) escaped = false;
      else if (ch === "\\") escaped = true;
      else if (ch === quote) quote = "";
      continue;
    }
    if (ch === '"' || ch === "'") { quote = ch; continue; }
    if (ch === "{") depth++;
    if (ch === "}") {
      depth--;
      if (depth === 0) {
        try {
          const literal = html.slice(start, i + 1);
          try { return JSON.parse(literal); } catch {
            const normalized = literal
              .replace(/([{,]\\s*)([A-Za-z_$][\\w$]*)\\s*:/g, '$1"$2":')
              .replace(/'([^'\\\\]*(?:\\\\.[^'\\\\]*)*)'/g, (_m, value) => JSON.stringify(value))
              .replace(/,\\s*([}\\]])/g, '$1');
            return JSON.parse(normalized);
          }
        } catch { return {}; }
      }
    }
  }
  return {};
}

export function extractDpgStructuredFields(html: string, url: string): DpgStructuredFields {
  const $ = load(html);
  const nodes: RecordValue[] = [];
  $('script[type="application/ld+json"]').each((_, el) => {
    try {
      const parsed = JSON.parse($(el).contents().text().trim());
      const visit = (v: any): void => {
        if (Array.isArray(v)) v.forEach(visit);
        else if (v && typeof v === "object") {
          nodes.push(v);
          if (v["@graph"]) visit(v["@graph"]);
          for (const key of ["mainEntity", "offers", "itemOffered", "seller", "address", "geo", "amenityFeature"]) {
            if (v[key]) visit(v[key]);
          }
        }
      };
      visit(parsed);
    } catch { /* Invalid JSON-LD is ignored; HTML extraction remains available. */ }
  });
  const listing = nodes.find(v => isType(v, "RealEstateListing")) || {};
  const offer = nodes.find(v => isType(v, "Offer")) || {};
  const place = nodes.find(v => isType(v, "Place") && (v.geo || v.address || v.amenityFeature)) || {};
  const person = nodes.find(v => isType(v, "Person")) || {};
  const address = place.address || {};
  const geo = place.geo || {};
  const event = readAssignedObject(html, "listing_event");
  const request = readAssignedObject(html, "request");
  const params = request.params || {};
  const priceValue = offer.price ?? offer.priceSpecification?.price ?? event.price;
  const landSize = event.land_size ?? event.erf_size;
  const features = [
    ...(Array.isArray(place.amenityFeature) ? place.amenityFeature : place.amenityFeature ? [place.amenityFeature] : [])
  ].map((v: any) => text(v.name ?? v.value)).filter(Boolean);
  const featureText = $("body").text();
  for (const name of ["Backup Power", "Solar", "Swimming Pool", "Borehole", "Security", "Electric Fence", "Air Conditioning"]) {
    if (new RegExp(name.replace(/[.*+?^${}()|[\]\\]/g, "\\\\$&"), "i").test(featureText)) features.push(name);
  }
  const routeId = new URL(url).pathname.split("/").filter(Boolean).pop() || "";
  const amount = priceValue == null ? "" : Number(priceValue).toLocaleString("en-ZA", { maximumFractionDigits: 2 });
  return {
    price: amount ? "R" + amount : "",
    currency: text(offer.priceCurrency || event.currency) || "ZAR",
    suburb: text(address.addressLocality || place.name),
    province: text(address.addressRegion),
    country: text(address.addressCountry),
    latitude: text(geo.latitude),
    longitude: text(geo.longitude),
    agentName: text(person.name),
    agentPhone: text(person.telephone),
    agentUrl: text(person.url),
    listingId: text(params.id) || routeId,
    branchId: text(event.branch_id || params.branch_id),
    landSize: landSize != null && Number(landSize) > 0 ? String(landSize) : "",
    landSizeUnit: text(event.land_size_measurement_type) || "Ha",
    floorSize: event.floor_size != null && Number(event.floor_size) > 0 ? String(event.floor_size) : "",
    floorSizeUnit: text(event.floor_size_measurement_type) || "m²",
    features: [...new Set(features)],
    datePosted: text(listing.datePosted),
    dateModified: text(listing.dateModified)
  };
}
