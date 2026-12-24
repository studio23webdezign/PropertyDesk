import { NextRequest, NextResponse } from "next/server";
import { load } from "cheerio";
import JSZip from "jszip";

export const runtime = "nodejs";
export const maxDuration = 60;

const HOSTS = new Set(["www.dpgprop.co.za", "dpgprop.co.za"]);
const UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36";
const PROPERTY_PATH = /^\/results\/(?!agent\/).+\/\d+\/?$/i;
const sleep = (ms: number) => new Promise(resolve => setTimeout(resolve, ms));

function propertyUrl(raw: string, base: string) {
  try {
    const u = new URL(raw, base);
    if (!HOSTS.has(u.hostname) || !PROPERTY_PATH.test(u.pathname)) return "";
    u.hash = "";
    return u.href;
  } catch { return ""; }
}
function listingId(url: string) {
  const parts = new URL(url).pathname.split("/").filter(Boolean);
  return parts[parts.length - 1] || "listing";
}
function imageUrls(html: string, pageUrl: string) {
  const $ = load(html);
  const found = new Set<string>();
  const add = (raw?: string) => {
    if (!raw || /^(data:|blob:)/i.test(raw)) return;
    try {
      const u = new URL(raw.trim(), pageUrl);
      if (/^https?:$/.test(u.protocol)) found.add(u.href);
    } catch {}
  };
  add($('meta[property="og:image"]').attr("content"));
  $("img").each((_, el) => {
    const node = $(el);
    add(node.attr("data-src")); add(node.attr("data-lazy-src")); add(node.attr("data-original")); add(node.attr("src"));
    for (const attr of ["srcset", "data-srcset"]) {
      const srcset = node.attr(attr);
      if (srcset) {
        const candidates = srcset.split(",").map(x => x.trim().split(/\s+/)[0]).filter(Boolean);
        add(candidates[candidates.length - 1]);
      }
    }
  });
  $("source[srcset]").each((_, el) => {
    const values = ($(el).attr("srcset") || "").split(",").map(x => x.trim().split(/\s+/)[0]).filter(Boolean);
    add(values[values.length - 1]);
  });
  return [...found].filter(url => !/logo|icon|avatar|placeholder/i.test(url));
}
function safeExt(url: string, contentType: string) {
  const ext = new URL(url).pathname.match(/\.(jpe?g|png|webp|gif|avif)$/i)?.[0]?.toLowerCase();
  if (ext) return ext === ".jpeg" ? ".jpg" : ext;
  if (contentType.includes("png")) return ".png";
  if (contentType.includes("webp")) return ".webp";
  if (contentType.includes("gif")) return ".gif";
  return ".jpg";
}

export async function POST(req: NextRequest) {
  try {
    const body = await req.json() as { agentUrl?: string; startPage?: number; endPage?: number; githubToken?: string; repository?: string; branch?: string };
    const agent = new URL(body.agentUrl || "");
    if (!HOSTS.has(agent.hostname) || !agent.pathname.includes("/results/agent/")) {
      return NextResponse.json({ error: "Enter a DPG agent results URL, such as https://www.dpgprop.co.za/results/agent/18431/." }, { status: 400 });
    }
    const githubToken = (body.githubToken || "").trim();
    const repository = (body.repository || "studio23webdezign/PropertyDesk").trim();
    const branch = (body.branch || "main").trim();
    if (githubToken && !/^[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+$/.test(repository)) return NextResponse.json({ error: "Repository must use owner/name format." }, { status: 400 });
    const start = Math.max(1, Math.floor(Number(body.startPage) || 1));
    const end = Math.min(start + 12, Math.max(start, Math.floor(Number(body.endPage) || start)));
    const headers = { "User-Agent": UA, "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8" };
    const urls = new Set<string>();
    const errors: string[] = [];
    for (let n = start; n <= end; n++) {
      const listingPage = new URL(agent.href);
      listingPage.searchParams.set("page", String(n));
      try {
        const response = await fetch(listingPage, { headers, redirect: "follow", signal: AbortSignal.timeout(14000) });
        if (!response.ok) { errors.push(`Results page ${n}: HTTP ${response.status}`); continue; }
        const html = await response.text();
        const $ = load(html);
        $("a[href]").each((_, el) => {
          const found = propertyUrl($(el).attr("href") || "", listingPage.href);
          if (found) urls.add(found);
        });
      } catch (e) {
        errors.push(`Results page ${n}: ${e instanceof Error ? e.message : "request failed"}`);
      }
      await sleep(250);
    }
    const targets = [...urls].slice(0, 80);
    if (!targets.length) {
      return NextResponse.json({
        error: errors.length
          ? "No property detail links were found. DPG may be blocking server-side requests or rendering its results with JavaScript. " + errors.slice(0, 3).join("; ")
          : "No individual property URLs were found in the selected agent pages. The site may be rendering the links dynamically."
      }, { status: 502 });
    }

    const zip = new JSZip();
    const manifest: Array<{ id: string; url: string; title: string; htmlFile: string; htmlContent?: string; images: Array<{ url: string; file: string }>; error?: string }> = [];
    let imageCount = 0;
    for (let i = 0; i < targets.length; i++) {
      const url = targets[i];
      const id = listingId(url);
      try {
        const response = await fetch(url, { headers: { ...headers, "Referer": agent.href }, redirect: "follow", signal: AbortSignal.timeout(14000) });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const html = await response.text();
        const $ = load(html);
        const title = $('meta[property="og:title"]').attr("content") || $("h1").first().text().trim() || $("title").text().trim() || id;
        const htmlFile = `pages/${id}.html`;
        zip.file(htmlFile, html);
        const images: Array<{ url: string; file: string }> = [];
        const candidates = imageUrls(html, url);
        if (githubToken) {
          for (const imageUrl of candidates) images.push({ url: imageUrl, file: "" });
        }
        for (let j = 0; !githubToken && j < candidates.length; j += 4) {
          const batch = await Promise.all(candidates.slice(j, j + 4).map(async (imageUrl, offset) => {
            try {
              const img = await fetch(imageUrl, { headers: { "User-Agent": UA, "Referer": url }, signal: AbortSignal.timeout(10000) });
              if (!img.ok) return null;
              const type = img.headers.get("content-type") || "";
              if (!type.startsWith("image/")) return null;
              const data = await img.arrayBuffer();
              if (data.byteLength < 1000 || data.byteLength > 8 * 1024 * 1024) return null;
              const filename = `images/${id}/image_${String(j + offset + 1).padStart(3, "0")}${safeExt(imageUrl, type)}`;
              zip.file(filename, data);
              return { url: imageUrl, file: filename };
            } catch { return null; }
          }));
          for (const item of batch) if (item) { images.push(item); imageCount++; }
        }
        manifest.push({ id, url, title: String(title).replace(/\s+/g, " ").trim(), htmlFile, htmlContent: html, images });
      } catch (e) {
        manifest.push({ id, url, title: id, htmlFile: "", images: [], error: e instanceof Error ? e.message : "Page could not be saved" });
      }
      await sleep(200);
    }
    const publicManifest = manifest.map(({ htmlContent, ...entry }) => entry);
    const manifestJson = JSON.stringify({ source: agent.href, pagesRequested: targets.length, pagesSaved: manifest.filter(x => x.htmlFile).length, imageFilesSaved: imageCount, imageHandling: githubToken ? "Image URLs are preserved in the archived HTML; image binaries are not copied into the repository." : "Image binaries are included in the ZIP archive.", scanErrors: errors, listings: publicManifest }, null, 2);
    if (githubToken) {
      const api = "https://api.github.com";
      const authHeaders = { "Authorization": `Bearer ${githubToken}`, "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", "Content-Type": "application/json" };
      const request = async (url: string, init?: RequestInit) => {
        const response = await fetch(url, { ...init, headers: { ...authHeaders, ...(init?.headers || {}) }, signal: AbortSignal.timeout(25000) });
        const data = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(data.message || `GitHub API returned HTTP ${response.status}`);
        return data;
      };
      try {
        const ref = await request(`${api}/repos/${repository}/git/ref/heads/${encodeURIComponent(branch)}`);
        const parentSha = ref.object.sha as string;
        const parent = await request(`${api}/repos/${repository}/git/commits/${parentSha}`);
        const treeEntries = manifest.filter(x => x.htmlFile && x.htmlContent).map(x => ({
          path: `dpg-archive/agent-18431/pages/${x.id}.html`, mode: "100644", type: "blob", content: x.htmlContent as string
        }));
        treeEntries.push({ path: "dpg-archive/agent-18431/manifest.json", mode: "100644", type: "blob", content: manifestJson });
        const newTree = await request(`${api}/repos/${repository}/git/trees`, {
          method: "POST", body: JSON.stringify({ base_tree: parent.tree.sha, tree: treeEntries })
        });
        const commit = await request(`${api}/repos/${repository}/git/commits`, {
          method: "POST", body: JSON.stringify({ message: `Archive DPG agent 18431 listings (${treeEntries.length - 1} HTML pages)`, tree: newTree.sha, parents: [parentSha] })
        });
        await request(`${api}/repos/${repository}/git/refs/heads/${encodeURIComponent(branch)}`, {
          method: "PATCH", body: JSON.stringify({ sha: commit.sha, force: false })
        });
        return NextResponse.json({ savedPages: treeEntries.length - 1, repository, branch, commit: commit.sha, manifest: "dpg-archive/agent-18431/manifest.json", message: "HTML pages and manifest committed to GitHub. Image URLs remain in the HTML; image files were not copied." });
      } catch (e) {
        return NextResponse.json({ error: `GitHub archive save failed: ${e instanceof Error ? e.message : "unknown error"}` }, { status: 502 });
      }
    }
    zip.file("manifest.json", manifestJson);
    zip.file("README.txt", "DPG property page archive\n\nEach pages/<listing-id>.html file is the fetched property detail page. Images referenced by those pages are also saved under images/<listing-id>/. See manifest.json for source URLs and local file mappings.\n");
    const archive = await zip.generateAsync({ type: "nodebuffer", compression: "DEFLATE", compressionOptions: { level: 5 } });
    const filename = `dpg-property-pages-${start}-to-${end}.zip`;
    return new NextResponse(new Uint8Array(archive), {
      status: 200,
      headers: {
        "Content-Type": "application/zip",
        "Content-Disposition": `attachment; filename="${filename}"`,
        "Content-Length": String(archive.length),
        "x-dpg-saved-pages": String(manifest.filter(x => x.htmlFile).length),
        "x-dpg-saved-images": String(imageCount),
        "Cache-Control": "no-store"
      }
    });
  } catch (e) {
    return NextResponse.json({ error: e instanceof Error ? e.message : "Unexpected page-saving error" }, { status: 500 });
  }
}
