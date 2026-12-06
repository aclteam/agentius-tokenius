declare namespace Cloudflare {
  interface Env {
    DB?: D1Database;
    BUCKET?: R2Bucket;
    ATL_INTERNAL?: string;
    ATL_DEMO?: string;
    ATL_OPS_TOKEN?: string;
    ATL_ALERT_WEBHOOK?: string;
  }
}
