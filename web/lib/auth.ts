import { randomBytes, scrypt, timingSafeEqual } from "node:crypto";
import { cookies } from "next/headers";
import { database, now } from "./league";

export const SESSION = "atl_session";
export const SESSION_AGE = 7 * 86_400;

export type User = { id: string; handle: string; role: "viewer" | "admin" };

async function derive(password: string, salt: string) {
  return new Promise<Buffer>((resolve, reject) => {
    scrypt(password, salt, 64, { N: 32768, r: 8, p: 3, maxmem: 64 * 1024 * 1024 },
      (error, key) => error ? reject(error) : resolve(key));
  });
}

export async function hashPassword(password: string) {
  const salt = randomBytes(16).toString("hex");
  return `${salt}:${(await derive(password, salt)).toString("hex")}`;
}

export async function verifyPassword(password: string, stored?: string) {
  const [salt, hash] = (stored || `${"0".repeat(32)}:${"0".repeat(128)}`).split(":");
  const key = await derive(password, salt);
  return timingSafeEqual(key, Buffer.from(hash, "hex")) && Boolean(stored);
}

async function digest(token: string) {
  const hash = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(token));
  return Buffer.from(hash).toString("hex");
}

export async function createSession(db: D1Database, userId: string) {
  const token = randomBytes(32).toString("hex");
  await db.prepare("INSERT INTO sessions VALUES (?, ?, ?)").bind(
    await digest(token), userId, now() + SESSION_AGE,
  ).run();
  return token;
}

export async function revokeSession(token: string | undefined) {
  if (!token) return;
  await database().prepare("DELETE FROM sessions WHERE token_hash = ?").bind(await digest(token)).run();
}

export async function currentUser() {
  const token = (await cookies()).get(SESSION)?.value;
  if (!token || !/^[a-f0-9]{64}$/.test(token)) return null;
  return database().prepare(`SELECT u.id,u.handle,u.role FROM sessions s
    JOIN users u ON u.id = s.user_id WHERE s.token_hash = ? AND s.expires_at > ?`)
    .bind(await digest(token), now()).first<User>();
}
