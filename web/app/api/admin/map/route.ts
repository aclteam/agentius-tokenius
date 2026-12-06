import { env } from "cloudflare:workers";
import { currentUser } from "@/lib/auth";
import { database } from "@/lib/league";

export async function GET(request: Request) {
  if ((await currentUser())?.role !== "admin") return new Response("Forbidden", { status: 403 });
  const id = new URL(request.url).searchParams.get("id");
  const key = await database().prepare("SELECT map_key FROM fights WHERE id = ?").bind(id).first<string>("map_key");
  const object = key && await env.BUCKET?.get(key);
  if (!object) return new Response("Map unavailable", { status: 404 });
  return new Response(object.body, { headers: { "Content-Type": "image/png", "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff" } });
}
