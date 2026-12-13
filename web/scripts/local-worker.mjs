import { readFile, readdir } from "node:fs/promises";
import { resolve } from "node:path";

export async function builtWorker() {
  const modulesRoot = resolve("dist/server");
  const files = await readdir(modulesRoot, { recursive: true });
  const modules = ["index.js", ...files.filter(file => file !== "index.js" && /\.(?:m)?js$/.test(file))];
  return {
    modules: modules.map(path => ({ type: "ESModule", path: resolve(modulesRoot, path) })),
    modulesRoot,
    compatibilityDate: "2026-05-15",
    compatibilityFlags: ["nodejs_compat"],
    d1Databases: ["DB"],
    r2Buckets: ["BUCKET"],
  };
}

export async function migrateLocal(db) {
  for (const file of ["0001_league.sql", "0002_models.sql"]) {
    const sql = await readFile(new URL(`../migrations/${file}`, import.meta.url), "utf8");
    // Top-level statements are separated by an empty line. Keep trigger bodies together.
    for (const statement of sql.trim().split(/\r?\n\r?\n(?=CREATE |INSERT )/)) {
      await db.prepare(statement).run();
    }
  }
}
