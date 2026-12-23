import { NextRequest, NextResponse } from "next/server";
import sharp from "sharp";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
export const maxDuration = 30;

const ALLOWED_HOST = "d21tw07c6rnmp0.cloudfront.net";
const MAX_BYTES = 20 * 1024 * 1024;

export async function GET(request: NextRequest, context: { params: Promise<{ filename: string }> }) {
  const { filename } = await context.params;
  const source = request.nextUrl.searchParams.get("src");
  if (!source) return NextResponse.json({ error: "Missing source image URL." }, { status: 400 });

  let url: URL;
  try { url = new URL(source); } catch { return NextResponse.json({ error: "Invalid source image URL." }, { status: 400 }); }
  if (url.protocol !== "https:" || url.hostname !== ALLOWED_HOST || !url.pathname.startsWith("/media/uploads/")) {
    return NextResponse.json({ error: "Image source is not allowed." }, { status: 400 });
  }

  try {
    const upstream = await fetch(url.toString(), {
      headers: { "User-Agent": "Mozilla/5.0 PropertyDesk Image Converter" },
      signal: AbortSignal.timeout(20000),
      cache: "force-cache"
    });
    if (!upstream.ok) return NextResponse.json({ error: `Source image returned HTTP ${upstream.status}.` }, { status: 502 });
    const length = Number(upstream.headers.get("content-length") || 0);
    if (length > MAX_BYTES) return NextResponse.json({ error: "Source image exceeds the 20 MB limit." }, { status: 413 });
    const input = Buffer.from(await upstream.arrayBuffer());
    if (input.length > MAX_BYTES) return NextResponse.json({ error: "Source image exceeds the 20 MB limit." }, { status: 413 });

    const jpeg = await sharp(input, { limitInputPixels: 40000000 })
      .rotate()
      .jpeg({ quality: 88, mozjpeg: true })
      .toBuffer();

    const safeName = filename.replace(/[^a-zA-Z0-9._-]/g, "_").replace(/\.jpe?g$/i, "") + ".jpg";
    return new NextResponse(new Uint8Array(jpeg), {
      headers: {
        "Content-Type": "image/jpeg",
        "Content-Length": String(jpeg.length),
        "Content-Disposition": `inline; filename="${safeName}"`,
        "Cache-Control": "public, max-age=31536000, immutable",
        "X-Content-Type-Options": "nosniff"
      }
    });
  } catch {
    return NextResponse.json({ error: "Could not convert the source image to JPEG." }, { status: 502 });
  }
}
