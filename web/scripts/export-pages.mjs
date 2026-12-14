import assert from "node:assert/strict";
import { copyFile, mkdir, readdir, readFile, writeFile } from "node:fs/promises";
import { Miniflare } from "miniflare";
import { builtWorker, migrateLocal } from "./local-worker.mjs";

// Only these paths can enter the public artifact. No remote bindings or demo seed.
const base = "/agentius-tokenius/";
const routes = new Map([
  ["/", ""], ["/cards", "cards/"], ["/results", "results/"],
  ["/leaderboard", "leaderboard/"], ["/?view=open", "open/"], ["/?view=resolved", "resolved/"],
]);
const out = "dist/pages";
await mkdir(out);
const cssRoot = "dist/client/_next/static/css";
const styles = (await readdir(cssRoot)).filter(file => file.endsWith(".css"));
assert.equal(styles.length, 1, "Review the public stylesheets before exporting");
const css = await readFile(cssRoot + "/" + styles[0], "utf8");
assert.doesNotMatch(css, /url\(\s*["']?\//i);
await writeFile(out + "/arena.css", css);
const logos = ["atl-mark.webp", "atl-lockup.webp", "favicon.png"];
await mkdir(out + "/brand");
for (const file of logos) await copyFile("public/brand/" + file, out + "/brand/" + file);

function link(_, href) {
  if (href === "#main") return 'href="#main"';
  const [route, hash] = href.split("#");
  const path = routes.get(route === "/?view=all" ? "/" : route);
  assert.notEqual(path, undefined, "Unsupported public link " + href);
  return 'href="' + base + path + (hash ? "#" + hash : "") + '"';
}

const worker = new Miniflare(await builtWorker());
try {
  await migrateLocal(await worker.getD1Database("DB"));
  for (const [route, path] of routes) {
    const response = await worker.dispatchFetch("http://localhost" + route);
    assert.equal(response.status, 200);
    const html = await response.text();
    const body = html.match(/<body>([\s\S]+)<\/body>/)?.[1];
    assert.ok(body);
    const content = body
      .replace(/<script\b[^>]*>[\s\S]*?<\/script>/gi, "")
      .replace(/<a [^>]*href="\/account"[^>]*>Account<\/a>/, "")
      .replace(/href="([^"]+)"/g, link)
      .replace(/src="([^"]+)"/g, (_, src) => {
        assert.ok(logos.some(name => src === "/brand/" + name), "Unexpected image");
        return 'src="' + base + src.slice(1) + '"';
      })
      .replace("</header>", '</header><div class="demo-strip"><div class="shell"><span>Preview</span><span>Accounts and predictions are unavailable here.</span></div></div>');
    assert.match(content, /class="site-header"/);
    assert.doesNotMatch(content, /<(script|form|iframe|video|object|embed)\b|\s(?:srcset|on\w+)=|\/api\/|\/admin|\/account|\/fights\//i);
    const title = content.match(/<h1>([^<]+)<\/h1>/)?.[1] ?? "AI fight league";
    await mkdir(out + "/" + path, { recursive: true });
    await writeFile(out + "/" + path + "index.html", `<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${title} · ATL Arena</title>
<link rel="icon" href="${base}brand/favicon.png">
<link rel="stylesheet" href="${base}arena.css">
<script>
const root = document.documentElement;
try {
  const theme = localStorage.getItem("atl-theme");
  if (theme === "dark" || theme === "light") root.dataset.theme = theme;
} catch {}
</script></head><body>${content}
<script>
const button = document.querySelector(".theme-toggle");
function sync() {
  const dark = root.dataset.theme ? root.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
  button.setAttribute("aria-pressed", String(dark));
}
sync();
button.addEventListener("click", () => {
  root.dataset.theme = button.getAttribute("aria-pressed") === "true" ? "light" : "dark";
  try { localStorage.setItem("atl-theme", root.dataset.theme); } catch {}
  sync();
});
</script></body></html>`);
  }
} finally {
  await worker.dispose();
}
console.log("Exported", routes.size, "read-only pages to", out);
