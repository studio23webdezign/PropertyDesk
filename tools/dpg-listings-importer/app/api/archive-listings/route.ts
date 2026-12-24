import { NextResponse } from "next/server";
import { parseDetail } from "../scrape/route";

export const runtime = "nodejs";
export const maxDuration = 60;

const OWNER = "studio23webdezign";
const REPO = "PropertyDesk";
const BRANCH = "main";
const ROOT = "dpg-archive/agent-18431";

export async function GET() {
  try {
    const base = `https://raw.githubusercontent.com/${OWNER}/${REPO}/${BRANCH}/${ROOT}`;
    const manifestResponse = await fetch(`${base}/manifest.json`, { cache: "no-store", signal: AbortSignal.timeout(15000) });
    if (!manifestResponse.ok) {
      return NextResponse.json({ error: "No DPG HTML archive manifest found in GitHub yet. Archive the agent listings first." }, { status: 404 });
    }
    const manifest = await manifestResponse.json() as { listings?: Array<{ id: string; url: string; htmlFile?: string; error?: string }> };
    const entries = (manifest.listings || []).filter(x => x.id && x.url && x.htmlFile && !x.error).slice(0, 80);
    if (!entries.length) return NextResponse.json({ error: "The archive manifest contains no saved listing HTML files." }, { status: 404 });
    const listings = [];
    const errors: string[] = [];
    for (let i = 0; i < entries.length; i += 8) {
      const batch = await Promise.all(entries.slice(i, i + 8).map(async entry => {
        const response = await fetch(`${base}/pages/${encodeURIComponent(entry.id)}.html`, { cache: "no-store", signal: AbortSignal.timeout(15000) });
        if (!response.ok) throw new Error(`${entry.id}: archived HTML returned HTTP ${response.status}`);
        return parseDetail(await response.text(), entry.url);
      }).map(p => p.catch(error => {
        errors.push(error instanceof Error ? error.message : "Could not parse archived page");
        return null;
      })));
      listings.push(...batch.filter(Boolean));
    }
    return NextResponse.json({ listings, discovered: entries.length, extracted: listings.length, pageErrors: errors, source: "github-html-archive" });
  } catch (error) {
    return NextResponse.json({ error: error instanceof Error ? error.message : "Could not load archived HTML listings." }, { status: 500 });
  }
}
