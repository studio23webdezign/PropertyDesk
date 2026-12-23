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

const AGENT_URL = "https://www.dpgprop.co.za/results/agricultural/for-sale/louis-trichardt/levubu/farm/515695/";
const XML_PATH = "northernrealityestate.WordPress.2026-12-23 (7).xml";
const XML_URL = "https://raw.githubusercontent.com/studio23webdezign/PropertyDesk/main/northernrealityestate.WordPress.2026-12-23%20(7).xml";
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
    const imageIds = listing.images.map(() => nextId++);
    const categories = [
      listing.propertyType ? `<category domain="myhome_14" nicename="${slug(listing.propertyType)}">${cdata(listing.propertyType)}</category>` : "",
      `<category domain="myhome_5495" nicename="${slug(listing.status)}">${cdata(listing.status)}</category>`,
    ].join("");
    const mapAddress = listing.address || [listing.suburb, listing.city, listing.province, listing.country].filter(Boolean).join(", ");
    const metas = [
      metaXml("_edit_last", "1"), metaXml("myhome_5463", listing.bedrooms), metaXml("myhome_5462", listing.bathrooms),
      metaXml("myhome_340", listing.erfSize || listing.floorSize), metaXml("myhome_130_myhome_13", listing.status === "For Sale" ? listing.price.replace(/[^0-9.]/g, "") : ""),
      metaXml("myhome_5974_myhome_13", listing.status === "For Rent" ? listing.price.replace(/[^0-9.]/g, "") : ""),
      metaXml("myhome_153_address", mapAddress), metaXml("myhome_344", phpArray(imageIds)),
      metaXml("myhome_153_lat", listing.latitude), metaXml("myhome_153_lng", listing.longitude),
      metaXml("dpg_image_urls", JSON.stringify(listing.images)),
      ...(imageIds.length ? [metaXml("_thumbnail_id", String(imageIds[0]))] : []),
      metaXml("dpg_source_url", listing.url), metaXml("dpg_reference", listing.reference),
      metaXml("dpg_garages", listing.garages), metaXml("dpg_erf_size", listing.erfSize),
      metaXml("dpg_suburb", listing.suburb), metaXml("dpg_province", listing.province),
      metaXml("dpg_country", listing.country), metaXml("dpg_currency", listing.currency),
      metaXml("dpg_latitude", listing.latitude), metaXml("dpg_longitude", listing.longitude),
      metaXml("dpg_agent_name", listing.agentName), metaXml("dpg_agent_phone", listing.agentPhone),
      metaXml("dpg_agent_url", listing.agentUrl), metaXml("dpg_listing_id", listing.listingId),
      metaXml("dpg_branch_id", listing.branchId), metaXml("dpg_features", listing.features.join(" | ")),
      metaXml("dpg_date_posted", listing.datePosted), metaXml("dpg_date_modified", listing.dateModified),
    ].join("");
    const imageItems = listing.images.map((image, i) => {
      const imageId = imageIds[i];
      const fileName = image.split("/").pop()?.split("?")[0] || `property-${postId}-${i + 1}.jpg`;
      return `<item><title>${cdata(fileName)}</title><link>${esc(image)}</link><pubDate>Wed, 23 Dec 2026 12:00:00 +0000</pubDate><dc:creator><![CDATA[admin]]></dc:creator><guid isPermaLink="false">${esc(image)}</guid><description></description><content:encoded><![CDATA[]]></content:encoded><excerpt:encoded><![CDATA[]]></excerpt:encoded><wp:post_id>${imageId}</wp:post_id><wp:post_date><![CDATA[2026-12-23 12:00:00]]></wp:post_date><wp:post_date_gmt><![CDATA[2026-12-23 12:00:00]]></wp:post_date_gmt><wp:post_modified><![CDATA[2026-12-23 12:00:00]]></wp:post_modified><wp:post_modified_gmt><![CDATA[2026-12-23 12:00:00]]></wp:post_modified_gmt><wp:comment_status><![CDATA[closed]]></wp:comment_status><wp:ping_status><![CDATA[closed]]></wp:ping_status><wp:post_name>${cdata(slug(fileName))}</wp:post_name><wp:status><![CDATA[inherit]]></wp:status><wp:post_parent>0</wp:post_parent><wp:menu_order>0</wp:menu_order><wp:post_type><![CDATA[attachment]]></wp:post_type><wp:post_password><![CDATA[]]></wp:post_password><wp:is_sticky>0</wp:is_sticky><wp:attachment_url>${esc(image)}</wp:attachment_url></item>`;
    }).join("");
    items.push(`<item><title>${cdata(cleanListingTitle(listing.title))}</title><link>https://northernrealityestate.co.za/?post_type=myhome_listing&amp;p=${postId}</link><pubDate>Wed, 23 Dec 2026 12:00:00 +0000</pubDate><dc:creator><![CDATA[admin]]></dc:creator><guid isPermaLink="false">https://northernrealityestate.co.za/?post_type=myhome_listing&amp;p=${postId}</guid><description></description><content:encoded>${cdata(listing.description + (listing.url ? `\n\nOriginal listing: ${listing.url}` : ""))}</content:encoded><excerpt:encoded><![CDATA[]]></excerpt:encoded><wp:post_id>${postId}</wp:post_id><wp:post_date><![CDATA[2026-12-23 12:00:00]]></wp:post_date><wp:post_date_gmt><![CDATA[2026-12-23 12:00:00]]></wp:post_date_gmt><wp:post_modified><![CDATA[2026-12-23 12:00:00]]></wp:post_modified><wp:post_modified_gmt><![CDATA[2026-12-23 12:00:00]]></wp:post_modified_gmt><wp:comment_status><![CDATA[closed]]></wp:comment_status><wp:ping_status><![CDATA[closed]]></wp:ping_status><wp:post_name>${cdata(slug(cleanListingTitle(listing.title)) + "-" + postId)}</wp:post_name><wp:status><![CDATA[publish]]></wp:status><wp:post_parent>0</wp:post_parent><wp:menu_order>0</wp:menu_order><wp:post_type><![CDATA[myhome_listing]]></wp:post_type><wp:post_password><![CDATA[]]></wp:post_password><wp:is_sticky>0</wp:is_sticky>${categories}${metas}</item>${imageItems}`);
    added++;
  }
  return { xml: xml.replace("</channel>", items.join("\n") + "\n</channel>"), added, skipped };
}

export default function Home() {
  const [agentUrl, setAgentUrl] = useState(AGENT_URL);
  const [startPage, setStartPage] = useState("1");
  const [endPage, setEndPage] = useState("13");
  const [token, setToken] = useState("");
  const [branch, setBranch] = useState("main");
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

  async function saveFullPages() {
    setSavingPages(true); setSaveError(""); setSaveStatus("Collecting individual property pages and images...");
    try {
      const res = await fetch("/api/save-pages", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ agentUrl, startPage: Number(startPage), endPage: Number(endPage) })
      });
      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        throw new Error(data.error || "Could not save the DPG pages.");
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

  async function commitToGitHub() {
    if (!token.trim()) { setError("Enter a GitHub token with Contents: Read and write permission."); return; }
    setBusy(true); setError(""); setMessage("Loading the current WordPress XML...");
    try {
      const raw = await fetch(XML_URL, { cache: "no-store" });
      if (!raw.ok) throw new Error("Could not read the current XML from GitHub.");
      const original = await raw.text();
      const built = buildItems(selectedListings, original);
      if (!built.added) throw new Error("No new listings selected. Check duplicates or selection.");
      const check = new DOMParser().parseFromString(built.xml, "application/xml");
      if (check.querySelector("parsererror")) throw new Error("Generated XML failed validation; no GitHub changes were made.");
      setMessage(`Validated XML. Adding ${built.added} listings; skipping ${built.skipped} duplicates. Committing...`);
      const get = await fetch(`https://api.github.com/repos/studio23webdezign/PropertyDesk/contents/${encodeURIComponent(XML_PATH)}?ref=${encodeURIComponent(branch)}`, { headers: { Authorization: `Bearer ${token}`, Accept: "application/vnd.github+json" } });
      if (!get.ok) throw new Error("GitHub could not read the target file/branch. Check token permissions and branch name.");
      const file = await get.json();
      const put = await fetch(`https://api.github.com/repos/studio23webdezign/PropertyDesk/contents/${encodeURIComponent(XML_PATH)}`, {
        method: "PUT", headers: { Authorization: `Bearer ${token}`, Accept: "application/vnd.github+json", "Content-Type": "application/json" },
        body: JSON.stringify({ message: `Import ${built.added} DPG agent listings into MyHome XML`, content: btoa(unescape(encodeURIComponent(built.xml))), sha: file.sha, branch }),
      });
      const result = await put.json();
      if (!put.ok) throw new Error(result.message || "GitHub commit failed.");
      setGeneratedXml(built.xml);
      setMessage(`GitHub XML updated successfully: ${built.added} listing(s) added and ${selectedListings.reduce((n, x) => n + x.images.length, 0)} image attachment reference(s) included. This has NOT imported anything into WordPress. Download the XML below, then import it in WordPress → Tools → Import → WordPress. Commit: ${result.commit?.sha?.slice(0, 12)}`);
    } catch (e) { setError(e instanceof Error ? e.message : "GitHub import failed"); }
    finally { setBusy(false); }
  }

  function downloadGalleryRepair() {
    const script = `<?php
/**
 * Plugin Name: DPG MyHome Gallery Repair
 * Description: Downloads DPG property photos and connects them to MyHome property galleries.
 * Version: 2.2.0
 */
if (!defined('ABSPATH')) { exit; }

add_filter('upload_mimes', function ($mimes) {
    $mimes['avif'] = 'image/avif';
    $mimes['webp'] = 'image/webp';
    return $mimes;
});

add_action('admin_menu', function () {
    add_management_page('DPG Gallery Repair', 'DPG Gallery Repair', 'manage_options', 'dpg-gallery-repair', 'dpg_gallery_repair_page');
});

function dpg_gallery_repair_page() {
    if (!current_user_can('manage_options')) { wp_die('You do not have permission to run this tool.'); }
    $result = null;
    if (isset($_POST['dpg_repair_run'])) {
        check_admin_referer('dpg_gallery_repair_run');
        require_once ABSPATH . 'wp-admin/includes/media.php';
        require_once ABSPATH . 'wp-admin/includes/file.php';
        require_once ABSPATH . 'wp-admin/includes/image.php';

        $listings = get_posts([
            'post_type' => 'myhome_listing',
            'post_status' => 'any',
            'numberposts' => -1,
            'meta_key' => 'dpg_source_url',
            'fields' => 'ids'
        ]);
        $updated = 0;
        $downloaded = 0;
        $failed = 0;
        $without_urls = 0;

        foreach ($listings as $listing_id) {
            $urls = get_post_meta($listing_id, 'dpg_image_urls', true);
            if (is_string($urls)) {
                $decoded = json_decode($urls, true);
                $urls = is_array($decoded) ? $decoded : [];
            }
            if (!is_array($urls) || !$urls) {
                $without_urls++;
                continue;
            }

            // Reuse previously repaired photos, including detached gallery attachments.
            $existing = get_posts([
                'post_type' => 'attachment',
                'post_status' => 'inherit',
                'numberposts' => -1,
                'fields' => 'ids',
                'meta_key' => '_dpg_source_image_url'
            ]);
            $listing_attachments = get_posts([
                'post_type' => 'attachment',
                'post_status' => 'inherit',
                'post_parent' => $listing_id,
                'numberposts' => -1,
                'fields' => 'ids'
            ]);
            $existing = array_values(array_unique(array_merge($existing, $listing_attachments)));

            // Clean up every image attachment already parented to this property,
            // including duplicate WXR imports that would otherwise show under Documents.
            foreach ($listing_attachments as $child_attachment_id) {
                if (wp_attachment_is_image($child_attachment_id)) {
                    wp_update_post(['ID' => $child_attachment_id, 'post_parent' => 0]);
                }
            }

            $gallery_ids = [];

            foreach ($urls as $url) {
                $url = esc_url_raw($url);
                $host = strtolower((string) wp_parse_url($url, PHP_URL_HOST));
                if (!$url || stripos($url, 'https://') !== 0 || $host !== 'd21tw07c6rnmp0.cloudfront.net') {
                    $failed++;
                    continue;
                }

                $attachment_id = 0;
                foreach ($existing as $candidate_id) {
                    $source_url = get_post_meta($candidate_id, '_dpg_source_image_url', true);
                    if (!$source_url && get_post_field('guid', $candidate_id) === $url) {
                        $source_url = $url;
                    }
                    $file = get_attached_file($candidate_id);
                    if ($source_url === $url && $file && file_exists($file)) {
                        $attachment_id = (int) $candidate_id;
                        break;
                    }
                }

                if (!$attachment_id) {
                    $tmp = download_url($url, 30);
                    if (is_wp_error($tmp)) {
                        $failed++;
                        continue;
                    }

                    $path = (string) wp_parse_url($url, PHP_URL_PATH);
                    $filename = sanitize_file_name(wp_basename($path));
                    if (!$filename) {
                        $filename = 'dpg-property-' . $listing_id . '-' . (count($gallery_ids) + 1) . '.avif';
                    }
                    $file_array = ['name' => $filename, 'tmp_name' => $tmp];
                    $attachment_id = media_handle_sideload($file_array, $listing_id);

                    if (is_wp_error($attachment_id)) {
                        @unlink($tmp);
                        $failed++;
                        continue;
                    }
                    update_post_meta($attachment_id, '_dpg_source_image_url', $url);
                    wp_update_post(['ID' => $attachment_id, 'post_parent' => $listing_id]);
                    $existing[] = (int) $attachment_id;
                    $downloaded++;
                }

                // Gallery photos must not be child attachments: MyHome displays those as Documents.
                wp_update_post(['ID' => $attachment_id, 'post_parent' => 0]);
                update_post_meta($attachment_id, '_dpg_source_image_url', $url);
                $gallery_ids[] = (int) $attachment_id;
            }

            $gallery_ids = array_values(array_unique(array_filter($gallery_ids)));
            if ($gallery_ids) {
                update_post_meta($listing_id, 'myhome_344', array_map('strval', $gallery_ids));
                update_post_meta($listing_id, 'myhome_153_address', trim((string) get_post_meta($listing_id, 'myhome_153_address', true)));
                set_post_thumbnail($listing_id, $gallery_ids[0]);
                $updated++;
            }
        }

        $result = [
            'total' => count($listings),
            'updated' => $updated,
            'downloaded' => $downloaded,
            'failed' => $failed,
            'without_urls' => $without_urls
        ];
    }
    ?>
    <div class="wrap">
      <h1>DPG MyHome Gallery Repair</h1>
      <p>Downloads DPG photos and connects them through MyHome gallery metadata (myhome_344) and the featured image. Photos are detached from the listing so they do not appear as Documents. AVIF and WebP uploads are allowed. Only HTTPS images hosted on the DPG CloudFront media host are downloaded.</p>
      <?php if ($result) : ?>
        <div class="notice notice-success"><p><strong>Gallery repair finished.</strong>
        Listings found: <?php echo esc_html($result['total']); ?>.
        Galleries updated: <?php echo esc_html($result['updated']); ?>.
        Images downloaded: <?php echo esc_html($result['downloaded']); ?>.
        Failed image downloads/imports: <?php echo esc_html($result['failed']); ?>.
        Listings without saved image URLs: <?php echo esc_html($result['without_urls']); ?>.</p></div>
      <?php endif; ?>
      <form method="post">
        <?php wp_nonce_field('dpg_gallery_repair_run'); ?>
        <p><button type="submit" name="dpg_repair_run" value="1" class="button button-primary" onclick="return confirm('Download and rebuild galleries for all DPG-imported listings? This may use significant hosting storage.');">Download images & repair galleries</button></p>
      </form>
    </div>
    <?php
}
`;
    const blob = new Blob([script], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = "dpg-myhome-gallery-repair.php"; a.click();
    URL.revokeObjectURL(url);
  }

  function downloadGeneratedXml() {
    if (!generatedXml) return;
    const blob = new Blob([generatedXml], { type: "application/xml;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = XML_PATH; a.click();
    URL.revokeObjectURL(url);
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
      <div className="hint">Paste an individual property URL to test one listing directly, or an agent results URL to scan its selected page range. Category/search pages are rejected.</div>
      <button className="primary" disabled={busy} onClick={scrape}>{busy ? "Working..." : "Extract property data"} <span>↗</span></button>
    </section>
    {(progress || error || message) && <section className="status"><div>{progress}</div>{message && <p className="success">{message}</p>}{error && <p className="error">{error}</p>}{generatedXml && <><button className="primary" type="button" onClick={downloadGeneratedXml}>Download updated WordPress XML</button><p className="hint">Next: upload this XML in your WordPress dashboard under Tools → Import → WordPress. The GitHub commit alone does not create WordPress listings.</p></>}</section>}
    {listings.length > 0 && <section className="panel">
      <div className="sectionHead"><div><span className="step">02</span><h2>Review extracted properties</h2></div><strong>{selectedListings.length} / {listings.length} selected</strong></div>
      <div className="toolbar"><button className="subtle" onClick={()=>setSelected({})}>Select all</button><button className="subtle" onClick={()=>setSelected(Object.fromEntries(listings.map(x=>[x.url,false])))}>Clear selection</button><button className="subtle" onClick={downloadPreview}>Export JSON preview</button></div>
      <div className="listingList">{listings.map((x,i)=><article className="listing" key={x.url}><input aria-label="Include listing" type="checkbox" checked={selected[x.url] !== false} onChange={e=>setSelected(s=>({...s,[x.url]:e.target.checked}))}/><div className="listingBody"><div className="listingTop"><b>{x.title}</b><span>{x.status}</span></div><p>{x.price || "Price not detected"} · {x.address || x.city || "Location not detected"}</p><small>{x.bedrooms || "—"} beds · {x.bathrooms || "—"} baths · {x.images.length} images · {x.reference || "No ref"}</small>
<p>{[x.suburb, x.province].filter(Boolean).join(", ")}{x.agentName ? " · Agent: " + x.agentName : ""}{x.features?.length ? " · " + x.features.join(", ") : ""}</p><a href={x.url} target="_blank" rel="noreferrer">Open source listing ↗</a></div></article>)}</div>
    </section>}
    <section className="panel">
      <div className="sectionHead"><div><span className="step">03</span><h2>Build WordPress XML & save to GitHub</h2></div><span className="muted">studio23webdezign / PropertyDesk</span></div>
      <label>Target branch<input value={branch} onChange={e=>setBranch(e.target.value)} /></label>
      <label>GitHub personal access token<input type="password" autoComplete="off" value={token} onChange={e=>setToken(e.target.value)} placeholder="github_pat_..." /></label>
      <div className="hint">Token is held only in this browser tab and sent directly to GitHub. Use a fine-grained token restricted to PropertyDesk with Contents: Read and write. Never paste a token into a shared computer.</div>
      <button className="primary" disabled={busy || selectedListings.length===0} onClick={commitToGitHub}>Validate XML & save to GitHub <span>→</span></button>
      <div className="hint">Important: this step only creates and saves a WordPress XML export in GitHub. It does not publish listings to WordPress. Download the generated XML after saving, import it through WordPress → Tools → Import → WordPress, then run Tools → DPG Gallery Repair to download and connect the property photos.</div>
      <button className="subtle" type="button" onClick={downloadGalleryRepair}>Download MyHome gallery repair plugin (.php)</button>
    </section>
    <footer><span>PropertyDesk · DPG importer</span><span>Existing XML entries are preserved · duplicate source URLs are skipped</span></footer>
  </main>;
}
