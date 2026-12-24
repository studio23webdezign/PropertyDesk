"use client";

import { useMemo, useState } from "react";

type Listing = {
  url: string; title: string; description: string; price: string; address: string; city: string;
  propertyType: string; status: string; bedrooms: string; bathrooms: string; garages: string;
  floorSize: string; erfSize: string; images: string[]; reference: string;
  suburb: string; province: string; country: string; currency: string;
  latitude: string; longitude: string; agentName: string; agentPhone: string;
  agentUrl: string; listingId: string; branchId: string; features: string[];
  datePosted: string; dateModified: string;
};

const AGENT_URL = "https://www.dpgprop.co.za/results/agent/18431/";
const XML_TEMPLATE_URL = "https://raw.githubusercontent.com/studio23webdezign/PropertyDesk/main/northernrealityestate-listings.xml";
const XML_DOWNLOAD_NAME = "propertydesk-dpg-wordpress-import.xml";
const esc = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
const cdata = (s: string) => "<![CDATA[" + s.replace(/]]>/g, "]]]]><![CDATA[>") + "]]>";
const slug = (s: string) => s.toLowerCase().normalize("NFKD").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 180);
const cleanListingTitle = (s: string) => s.replace(/\s*\|\s*Dormehl Phalane Property Group\s*$/i, "").trim();
const phpArray = (ids: number[]) => ids.length ? `a:${ids.length}:{${ids.map((id, i) => `i:${i};s:${String(id).length}:"${id}";`).join("")}}` : "a:0:{}";
const metaXml = (key: string, value: string) => `<wp:postmeta><wp:meta_key>${cdata(key)}</wp:meta_key><wp:meta_value>${cdata(value)}</wp:meta_value></wp:postmeta>`;
function buildItems(listings: Listing[], xml: string) {
  const ids = [...xml.matchAll(/<wp:post_id>(\d+)<\/wp:post_id>/g)].map(m => Number(m[1]));
  let nextId = Math.max(20000, ...ids) + 1;
  const existingLinks = new Set([...xml.matchAll(/<link>(.*?)<\/link>/gs)].map(m => m[1].replace(/&amp;/g, "&")));
  const seen = new Set<string>();
  let added = 0, skipped = 0;
  const items: string[] = [];
  for (const listing of listings) {
    if (existingLinks.has(listing.url) || seen.has(listing.url)) { skipped++; continue; }
    seen.add(listing.url);
    const postId = nextId++;
    const uniqueImages = [...new Map(listing.images.map(image => [image.split("?")[0], image])).values()];
    const locationTerms = [
      listing.city ? `<category domain="myhome_9508" nicename="${slug(listing.city)}">${cdata(listing.city)}</category>` : "",
      listing.suburb ? `<category domain="myhome_15545" nicename="${slug(listing.suburb)}">${cdata(listing.suburb)}</category>` : "",
    ].join("");
    const categories = [
      listing.propertyType ? `<category domain="myhome_14" nicename="${slug(listing.propertyType)}">${cdata(listing.propertyType)}</category>` : "",
      `<category domain="myhome_5495" nicename="${slug(listing.status)}">${cdata(listing.status)}</category>`,
    ].join("") + locationTerms;
    const mapAddress = listing.address || [listing.suburb, listing.city, listing.province, listing.country].filter(Boolean).join(", ");
    const priceDigits = listing.price.replace(/[^0-9.]/g, "");
    const landSizeNumber = listing.erfSize.match(/[0-9][0-9,]*(?:\.[0-9]+)?/)?.[0].replace(/,/g, "") || "";
    const floorSizeNumber = listing.floorSize.match(/[0-9][0-9,]*(?:\.[0-9]+)?/)?.[0].replace(/,/g, "") || "";
    const metas = [
      metaXml("_edit_last", "1"),
      metaXml("myhome_5463", listing.bedrooms),
      metaXml("myhome_5462", listing.bathrooms),
      metaXml("myhome_15544", listing.garages),
      // MyHome's exported listing uses myhome_340 for the numeric land/erf area.
      metaXml("myhome_340", landSizeNumber || floorSizeNumber),
      metaXml("myhome_130_myhome_13", listing.status === "For Sale" ? priceDigits : ""),
      metaXml("myhome_5974_myhome_13", listing.status === "For Rent" ? priceDigits : ""),
      metaXml("myhome_153_address", mapAddress),
      // Keep the gallery metadata slot for the post-import gallery repair plugin.
      metaXml("myhome_344", ""),
      metaXml("myhome_145", phpArray([])),
      metaXml("myhome_153_lat", listing.latitude),
      metaXml("myhome_153_lng", listing.longitude),
      metaXml("dpg_image_urls", JSON.stringify(uniqueImages)),
      metaXml("dpg_source_url", listing.url),
      metaXml("dpg_reference", listing.reference),
      metaXml("dpg_garages", listing.garages),
      metaXml("dpg_bedrooms", listing.bedrooms),
      metaXml("dpg_bathrooms", listing.bathrooms),
      metaXml("dpg_price", listing.price),
      metaXml("dpg_offer_type", listing.status),
      metaXml("dpg_property_type", listing.propertyType),
      metaXml("dpg_floor_size", listing.floorSize),
      metaXml("dpg_floor_size_numeric", floorSizeNumber),
      metaXml("dpg_erf_size", listing.erfSize),
      metaXml("dpg_erf_size_numeric", landSizeNumber),
      metaXml("dpg_location", mapAddress),
      metaXml("dpg_city", listing.city),
      metaXml("dpg_suburb", listing.suburb),
      metaXml("dpg_province", listing.province),
      metaXml("dpg_country", listing.country),
      metaXml("dpg_currency", listing.currency),
      metaXml("dpg_latitude", listing.latitude),
      metaXml("dpg_longitude", listing.longitude),
      metaXml("dpg_agent_name", listing.agentName),
      metaXml("dpg_agent_phone", listing.agentPhone),
      metaXml("dpg_agent_url", listing.agentUrl),
      metaXml("dpg_listing_id", listing.listingId),
      metaXml("dpg_branch_id", listing.branchId),
      metaXml("dpg_features", listing.features.join(" | ")),
      metaXml("dpg_date_posted", listing.datePosted),
      metaXml("dpg_date_modified", listing.dateModified),
    ].join("");
    const galleryHtml = uniqueImages.length
      ? `<section class="propertydesk-description-gallery" aria-label="Property photo gallery"><h3>Property Gallery</h3><div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px;margin:18px 0;">${uniqueImages.map((image, index) => {
          const imageUrl = image;
          return `<figure style="margin:0;min-width:0;"><a href="${esc(imageUrl)}" target="_blank" rel="noopener"><img src="${esc(imageUrl)}" alt="${esc(cleanListingTitle(listing.title))} - photo ${index + 1}" loading="lazy" style="display:block;width:100%;height:220px;object-fit:cover;border-radius:8px;" /></a></figure>`;
        }).join("")}</div></section>`
      : "";
    const detailRows: [string, string][] = [
      ["Listing reference", listing.reference || listing.listingId],
      ["Offer type", listing.status],
      ["Property type", listing.propertyType],
      ["Price", listing.price],
      ["Location", mapAddress],
      ["Province", listing.province],
      ["Country", listing.country],
      ["Bedrooms", listing.bedrooms],
      ["Bathrooms", listing.bathrooms],
      ["Garages", listing.garages],
      ["Floor size", listing.floorSize],
      ["Land / erf size", listing.erfSize],
      ["Agent", listing.agentName],
      ["Agent telephone", listing.agentPhone],
      ["Date listed", listing.datePosted],
      ["Last updated", listing.dateModified],
    ].filter(([, value]) => !!value);
    const coordinates = listing.latitude && listing.longitude
      ? `<p><strong>Map coordinates:</strong> ${esc(listing.latitude)}, ${esc(listing.longitude)} · <a href="https://www.google.com/maps?q=${encodeURIComponent(listing.latitude + "," + listing.longitude)}" target="_blank" rel="noopener">View on Google Maps</a></p>`
      : "";
    const detailsHtml = detailRows.length
      ? `<section class="dpg-property-details"><h2>Property details</h2><table style="width:100%;border-collapse:collapse;margin:12px 0;"><tbody>${detailRows.map(([label, value]) => `<tr><th style="text-align:left;padding:7px 10px;border-bottom:1px solid #ddd;width:38%;">${esc(label)}</th><td style="padding:7px 10px;border-bottom:1px solid #ddd;">${esc(value)}</td></tr>`).join("")}</tbody></table>${coordinates}</section>`
      : "";
    const featuresHtml = listing.features.length
      ? `<section class="dpg-property-features"><h2>Property features</h2><ul>${listing.features.map(feature => `<li>${esc(feature)}</li>`).join("")}</ul></section>`
      : "";
    const agentHtml = listing.agentName || listing.agentPhone
      ? `<section class="dpg-agent-details"><h3>Listing agent</h3><p>${esc(listing.agentName)}${listing.agentPhone ? ` · ${esc(listing.agentPhone)}` : ""}${listing.agentUrl ? ` · <a href="${esc(listing.agentUrl)}" target="_blank" rel="noopener">Agent profile</a>` : ""}</p></section>`
      : "";
    const sourceHtml = `<p class="dpg-source-listing"><strong>Original listing:</strong> <a href="${esc(listing.url)}" target="_blank" rel="noopener noreferrer">${esc(listing.url)}</a></p>`;
    // Keep the original DPG narrative and imported gallery; add a complete,
    // readable facts section so information is visible even when theme meta
    // fields are not recognized by a particular MyHome version.
    const descriptionHtml = [listing.description || "", detailsHtml, featuresHtml, agentHtml, sourceHtml, galleryHtml].filter(Boolean).join("\\n");
    items.push(`<item><title>${cdata(cleanListingTitle(listing.title))}</title><link>https://northernrealityestate.co.za/?post_type=myhome_listing&amp;p=${postId}</link><pubDate>Wed, 23 Dec 2026 12:00:00 +0000</pubDate><dc:creator><![CDATA[admin]]></dc:creator><guid isPermaLink="false">https://northernrealityestate.co.za/?post_type=myhome_listing&amp;p=${postId}</guid><description></description><content:encoded>${cdata(descriptionHtml)}</content:encoded><excerpt:encoded><![CDATA[]]></excerpt:encoded><wp:post_id>${postId}</wp:post_id><wp:post_date><![CDATA[2026-12-23 12:00:00]]></wp:post_date><wp:post_date_gmt><![CDATA[2026-12-23 12:00:00]]></wp:post_date_gmt><wp:post_modified><![CDATA[2026-12-23 12:00:00]]></wp:post_modified><wp:post_modified_gmt><![CDATA[2026-12-23 12:00:00]]></wp:post_modified_gmt><wp:comment_status><![CDATA[closed]]></wp:comment_status><wp:ping_status><![CDATA[closed]]></wp:ping_status><wp:post_name>${cdata(slug(cleanListingTitle(listing.title)) + "-" + postId)}</wp:post_name><wp:status><![CDATA[publish]]></wp:status><wp:post_parent>0</wp:post_parent><wp:menu_order>0</wp:menu_order><wp:post_type><![CDATA[myhome_listing]]></wp:post_type><wp:post_password><![CDATA[]]></wp:post_password><wp:is_sticky>0</wp:is_sticky>${categories}${metas}</item>`);
    added++;
  }
  return { xml: xml.replace("</channel>", items.join("\n") + "\n</channel>"), added, skipped };
}

export default function Home() {
  const [agentUrl, setAgentUrl] = useState(AGENT_URL);
  const [startPage, setStartPage] = useState("1");
  const [endPage, setEndPage] = useState("13");
  const [listings, setListings] = useState<Listing[]>([]);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [generatedXml, setGeneratedXml] = useState("");
  const [error, setError] = useState("");
  const [progress, setProgress] = useState("");
  const [selected, setSelected] = useState<Record<string, boolean>>({});
  const [savingPages, setSavingPages] = useState(false);
  const [saveStatus, setSaveStatus] = useState("");
  const [saveError, setSaveError] = useState("");
  const [githubToken, setGithubToken] = useState("");
  const selectedListings = useMemo(() => listings.filter(x => selected[x.url] !== false), [listings, selected]);

  async function scrape() {
    setBusy(true); setError(""); setMessage(""); setProgress("Connecting to DPG...");
    try {
      const res = await fetch("/api/scrape", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ agentUrl, startPage: Number(startPage), endPage: Number(endPage) }) });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Could not scrape DPG.");
      setListings(data.listings || []);
      setSelected({});
      setProgress(data.listings?.length ? `Found ${data.discovered} listing pages; extracted ${data.extracted} properties.` : data.note || "No properties found.");
      if (data.pageErrors?.length) setError(data.pageErrors.join(" · "));
    } catch (e) { setError(e instanceof Error ? e.message : "Scrape failed"); setProgress(""); }
    finally { setBusy(false); }
  }

  async function loadArchivedListings() {
    setBusy(true); setError(""); setMessage("Reading archived HTML pages from GitHub...");
    try {
      const response = await fetch("/api/archive-listings", { cache: "no-store" });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "Could not read the GitHub HTML archive.");
      setListings(data.listings || []);
      setSelected(Object.fromEntries((data.listings || []).map((x: Listing) => [x.url, true])));
      setProgress(`Loaded ${data.extracted} listings from the GitHub HTML archive (of ${data.discovered} archived pages).`);
      setMessage(data.pageErrors?.length ? data.pageErrors.slice(0, 3).join(" · ") : "Archive parsed successfully. Review the listings, then generate WordPress XML.");
    } catch (e) { setError(e instanceof Error ? e.message : "Archive loading failed."); setMessage(""); }
    finally { setBusy(false); }
  }

  async function saveFullPages() {
    setSavingPages(true); setSaveError(""); setSaveStatus("Collecting individual property pages and images...");
    try {
      const res = await fetch("/api/save-pages", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ agentUrl, startPage: Number(startPage), endPage: Number(endPage), githubToken: githubToken.trim(), repository: "studio23webdezign/PropertyDesk", branch: "main" })
      });
      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        throw new Error(data.error || "Could not save the DPG pages.");
      }
      if (githubToken.trim()) {
        const data = await res.json();
        setSaveStatus(`Committed ${data.savedPages} HTML pages to ${data.repository}/${data.branch}. Commit: ${data.commit}. Manifest: ${data.manifest}. Image URLs are preserved in each HTML page; image files are not copied.`);
        return;
      }
      const blob = await res.blob();
      const disposition = res.headers.get("content-disposition") || "";
      const match = disposition.match(/filename="?([^"]+)"?/i);
      const filename = match?.[1] || "dpg-property-pages.zip";
      const objectUrl = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = objectUrl; a.download = filename; a.click();
      URL.revokeObjectURL(objectUrl);
      const count = res.headers.get("x-dpg-saved-pages") || "?";
      const images = res.headers.get("x-dpg-saved-images") || "?";
      setSaveStatus(`ZIP downloaded: ${count} property pages and ${images} images. Check the manifest inside the ZIP.`);
    } catch (e) {
      setSaveError(e instanceof Error ? e.message : "Page saving failed.");
      setSaveStatus("");
    } finally { setSavingPages(false); }
  }

  async function generateAndDownloadXml() {
    if (!selectedListings.length) { setError("Select at least one property to export."); return; }
    setBusy(true); setError(""); setMessage("Building a clean WordPress XML export...");
    try {
      const response = await fetch(XML_TEMPLATE_URL, { cache: "no-store" });
      if (!response.ok) throw new Error("Could not load the clean WordPress XML template.");
      const template = await response.text();
      const cleanTemplate = template.replace(/<item(?:\s[^>]*)?>[\s\S]*?<\/item>/g, "");
      const built = buildItems(selectedListings, cleanTemplate);
      if (!built.added) throw new Error("No properties were added to the export.");
      const parsed = new DOMParser().parseFromString(built.xml, "application/xml");
      if (parsed.querySelector("parsererror")) throw new Error("Generated XML failed validation; no file was downloaded.");
      setGeneratedXml(built.xml);
      setMessage(`WordPress XML generated and validated: ${built.added} listing(s), ${selectedListings.reduce((n, x) => n + new Set(x.images.map(image => image.split("?")[0])).size, 0)} photos embedded in description HTML galleries. Download started. This does not import listings into WordPress.`);
      const blob = new Blob([built.xml], { type: "application/xml;charset=utf-8" });
      const objectUrl = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = objectUrl; anchor.download = XML_DOWNLOAD_NAME; anchor.click();
      URL.revokeObjectURL(objectUrl);
    } catch (e) { setError(e instanceof Error ? e.message : "XML generation failed."); setMessage(""); }
    finally { setBusy(false); }
  }
  function downloadPreview() {
    const a = document.createElement("a");
    const blob = new Blob([JSON.stringify(selectedListings, null, 2)], { type: "application/json" });
    a.href = URL.createObjectURL(blob); a.download = "dpg-listings-preview.json"; a.click(); URL.revokeObjectURL(a.href);
  }

  return <main className="shell">
    <header className="top"><div className="brand"><span className="mark">PD</span><div><b>PropertyDesk</b><small>DATA IMPORT TOOLS</small></div></div><span className="tag">DPG CONNECTOR · BETA</span></header>
    <section className="hero"><div className="eyebrow">PROPERTY IMPORT WORKSPACE</div><h1>Bring DPG listings<br/><em>into your repository.</em></h1><p>Collect agent listings, inspect property data and publish a MyHome-ready WordPress XML update directly to GitHub.</p></section>
    <section className="panel">
      <div className="sectionHead"><div><span className="step">01</span><h2>Source URL</h2></div><span className="muted">DPG Property Group</span></div>
      <label>DPG agent URL or individual property URL<input value={agentUrl} onChange={e=>setAgentUrl(e.target.value)} /></label>
      <div className="two"><label>First page<input type="number" min="1" value={startPage} onChange={e=>setStartPage(e.target.value)} /></label><label>Last page<input type="number" min="1" value={endPage} onChange={e=>setEndPage(e.target.value)} /></label></div>
      <label>GitHub personal access token (optional — saves HTML pages into the repository)<input type="password" autoComplete="off" value={githubToken} onChange={e=>setGithubToken(e.target.value)} placeholder="github_pat_..." /></label>
      <div className="hint">For repository archiving, use a fine-grained token with Contents: Read and write access to studio23webdezign/PropertyDesk. The token is used only for this request and is not stored by the app. Leave it blank to download a ZIP instead.</div>
      <div className="hint">Paste an individual property URL to test one listing directly, or an agent results URL to scan its selected page range. Category/search pages are rejected.</div>
      <button className="primary" disabled={busy} onClick={scrape}>{busy ? "Working..." : "Extract property data"} <span>↗</span></button>
      <button className="subtle" disabled={savingPages || busy} onClick={saveFullPages}>{savingPages ? "Archiving pages..." : githubToken.trim() ? "Save HTML pages to GitHub" : "Download HTML archive ZIP"} <span>↓</span></button>\n      <button className="subtle" disabled={busy} onClick={loadArchivedListings}>Load archived HTML → XML generator <span>↗</span></button>
      {saveStatus && <p className="success">{saveStatus}</p>}
      {saveError && <p className="error">{saveError}</p>}
    </section>
    {(progress || error || message) && <section className="status"><div>{progress}</div>{message && <p className="success">{message}</p>}{error && <p className="error">{error}</p>}{generatedXml && <p className="hint">Your XML file has been generated and the download has started. If your browser blocked it, use the generate button again.</p>}</section>}
    {listings.length > 0 && <section className="panel">
      <div className="sectionHead"><div><span className="step">02</span><h2>Review extracted properties</h2></div><strong>{selectedListings.length} / {listings.length} selected</strong></div>
      <div className="toolbar"><button className="subtle" onClick={()=>setSelected({})}>Select all</button><button className="subtle" onClick={()=>setSelected(Object.fromEntries(listings.map(x=>[x.url,false])))}>Clear selection</button><button className="subtle" onClick={downloadPreview}>Export JSON preview</button></div>
      <div className="listingList">{listings.map((x,i)=><article className="listing" key={x.url}><input aria-label="Include listing" type="checkbox" checked={selected[x.url] !== false} onChange={e=>setSelected(s=>({...s,[x.url]:e.target.checked}))}/><div className="listingBody"><div className="listingTop"><b>{x.title}</b><span>{x.status}</span></div><p>{x.price || "Price not detected"} · {x.address || x.city || "Location not detected"}</p><small>{x.bedrooms || "—"} beds · {x.bathrooms || "—"} baths · {x.images.length} images · {x.reference || "No ref"}</small>
<p>{[x.suburb, x.province].filter(Boolean).join(", ")}{x.agentName ? " · Agent: " + x.agentName : ""}{x.features?.length ? " · " + x.features.join(", ") : ""}</p><a href={x.url} target="_blank" rel="noreferrer">Open source listing ↗</a></div></article>)}</div>
    </section>}
    <section className="panel">
      <div className="sectionHead"><div><span className="step">03</span><h2>Generate & download WordPress XML</h2></div><span className="muted">studio23webdezign / PropertyDesk</span></div>
      <p className="hint">The app starts from a clean WordPress export template, adds only the properties selected above, validates the XML, and downloads the file to your device. Existing XML files in GitHub are left untouched.</p>
      <button className="primary" disabled={busy || selectedListings.length===0} onClick={generateAndDownloadXml}>{busy ? "Generating XML..." : "Generate & download WordPress XML"} <span>↓</span></button>
      <div className="hint">The property photos are embedded directly in each listing description as a responsive HTML gallery. The original description HTML is preserved; no separate WordPress attachment/gallery mapping is required. Import this XML in WordPress → Tools → Import → WordPress.</div>
    </section>
    <footer><span>PropertyDesk · DPG importer</span><span>Fresh XML export · selected listings only</span></footer>
  </main>;
}
