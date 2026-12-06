import handler from "vinext/server/fetch-handler";
import { deliverAlerts } from "../lib/alerts";
import { now } from "../lib/league";
import { tick } from "../lib/ops";

export default {
  fetch: handler.fetch,
  async scheduled(_controller, env) {
    if (!env.DB) throw new Error("Missing DB binding");
    const at = now();
    await tick(env.DB, at);
    if (env.ATL_ALERT_WEBHOOK) await deliverAlerts(env.DB, env.ATL_ALERT_WEBHOOK, at);
  },
} satisfies ExportedHandler<Cloudflare.Env>;
