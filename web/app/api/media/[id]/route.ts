import { env } from "cloudflare:workers";
import { database, now, publicFights } from "@/lib/league";

export async function GET(request: Request, { params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const kind = new URL(request.url).searchParams.get("kind");
  const db = database();
  const key = kind === "map"
    ? await db.prepare(`SELECT map_key FROM (${publicFights}) WHERE id = ?`).bind(id).first<string>("map_key")
    : kind === "replay"
      ? await db.prepare(`SELECT r.replay_key FROM staged_results r JOIN (${publicFights}) f ON f.id = r.fight
        WHERE f.id = ? AND f.disposition = 'result' AND f.starts_at <= ?`).bind(id, now()).first<string>("replay_key")
      : null;
  if (!key || !env.BUCKET) return new Response("Media unavailable", { status: 404 });
  const type = kind === "map" ? "image/png" : "video/mp4";
  const headers = new Headers({ "Content-Type": type, "Cache-Control": "no-store", "Accept-Ranges": "bytes",
    "X-Content-Type-Options": "nosniff" });
  const range = request.headers.get("range");
  if (range && kind === "replay") {
    const metadata = await env.BUCKET.head(key);
    if (!metadata) return new Response("Media unavailable", { status: 404 });
    const { size } = metadata;
    const parts = /^bytes=(\d*)-(\d*)$/.exec(range);
    if (parts && (parts[1] || parts[2])) {
      const start = parts[1] ? Number(parts[1]) : Math.max(0, size - Number(parts[2]));
      const end = parts[1] && parts[2] ? Math.min(size - 1, Number(parts[2])) : size - 1;
      if (Number.isSafeInteger(start) && Number.isSafeInteger(end) && start <= end && end < size) {
        const length = end - start + 1;
        const object = await env.BUCKET.get(key, { range: { offset: start, length } });
        if (!object) return new Response("Media unavailable", { status: 404 });
        headers.set("Content-Range", `bytes ${start}-${end}/${size}`);
        headers.set("Content-Length", String(length));
        return new Response(object.body, { status: 206, headers });
      }
    }
    headers.set("Content-Range", `bytes */${size}`);
    return new Response(null, { status: 416, headers });
  }
  const object = await env.BUCKET.get(key);
  if (!object) return new Response("Media unavailable", { status: 404 });
  headers.set("Content-Length", String(object.size));
  return new Response(object.body, { headers });
}
