import { cookies } from "next/headers";
import { createSession, hashPassword, revokeSession, SESSION, SESSION_AGE, verifyPassword } from "@/lib/auth";
import { redirectTo, sameOrigin } from "@/lib/forms";
import { allowance, database, now } from "@/lib/league";

export async function POST(request: Request) {
  if (!sameOrigin(request)) return new Response("Forbidden", { status: 403 });
  const form = await request.formData();
  const action = form.get("action");
  const secure = new URL(request.url).protocol === "https:";
  if (action === "logout") {
    await revokeSession((await cookies()).get(SESSION)?.value);
    const response = redirectTo(request, "/account");
    response.cookies.set(SESSION, "", { path: "/", maxAge: 0, secure, httpOnly: true, sameSite: "lax" });
    return response;
  }
  if (action !== "signup" && action !== "login") return new Response("Unsupported action", { status: 400 });
  const rawHandle = form.get("handle");
  const handle = typeof rawHandle === "string" ? rawHandle.trim().toLowerCase() : "";
  const password = form.get("password");
  if (!/^[a-z0-9][a-z0-9_-]{2,29}$/.test(handle) || typeof password !== "string" ||
    password.length < 12 || password.length > 128) {
    return redirectTo(request, "/account", "Use a 3–30 character handle and a 12–128 character passphrase.");
  }

  const db = database();
  const at = now();
  const window = Math.floor(at / 300);
  const client = request.headers.get("cf-connecting-ip") ?? "local";
  const attempts = await db.prepare(`INSERT INTO auth_attempts VALUES (?, ?, 1)
    ON CONFLICT(client, window) DO UPDATE SET attempts = attempts + 1 RETURNING attempts`)
    .bind(client, window).first<number>("attempts");
  if ((attempts ?? 0) > 20) return redirectTo(request, "/account", "Too many attempts. Try again in a few minutes.");

  let userId: string;
  if (action === "signup") {
    userId = crypto.randomUUID();
    const created = await db.prepare(`INSERT INTO users (id,handle,password) VALUES (?, ?, ?)
      ON CONFLICT(handle) DO NOTHING RETURNING id`).bind(userId, handle, await hashPassword(password)).first();
    if (!created) return redirectTo(request, "/account", "That handle is unavailable.");
  } else {
    const user = await db.prepare("SELECT id,password FROM users WHERE handle = ?")
      .bind(handle).first<{ id: string; password: string }>();
    if (!(await verifyPassword(password, user?.password)) || !user) {
      return redirectTo(request, "/account", "Check your handle and passphrase.");
    }
    userId = user.id;
  }
  await allowance(db, userId, at).run();
  await revokeSession((await cookies()).get(SESSION)?.value);
  const token = await createSession(db, userId);
  const response = redirectTo(request, "/account");
  response.cookies.set(SESSION, token, { path: "/", maxAge: SESSION_AGE, secure, httpOnly: true, sameSite: "lax" });
  return response;
}
