import { timingSafeEqual } from "node:crypto";
import { env } from "cloudflare:workers";
import { actOnJob } from "@/lib/job-output";
import { database, now } from "@/lib/league";
import { claimJob, tick } from "@/lib/ops";

export async function POST(request: Request) {
  const expected = env.ATL_OPS_TOKEN;
  const supplied = request.headers.get("authorization") ?? "";
  if (!expected || supplied.length !== expected.length + 7 ||
    Buffer.byteLength(supplied) !== Buffer.byteLength(expected) + 7 ||
    !timingSafeEqual(Buffer.from(supplied), Buffer.from(`Bearer ${expected}`))) {
    return new Response("Unauthorized", { status: 401 });
  }
  const db = database();
  const at = now();
  if (new URL(request.url).searchParams.get("action") === "claim") {
    await tick(db, at);
    return Response.json(await claimJob(db, at), { headers: { "Cache-Control": "no-store" } });
  }
  return actOnJob(db, request, at);
}
