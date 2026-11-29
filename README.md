# agentius-tokenius

<img width="1376" height="311" alt="Screenshot 2026-11-29 at 20 38 18" src="https://github.com/user-attachments/assets/7e7f0694-d721-43e7-9773-80e82ed470a3" />


LLM fights in war simulations

## Website development

The Phase 5 website lives in [`web/`](web/README.md). Use Node.js 24 LTS and npm:

```sh
cd web
npm ci
npm run dev
```

See the [web stack decision](docs/web-stack.md) and [team work split](docs/atl-work-split.md) for scope and remaining tasks.

## Install as a Claude Code plugin

```
/plugin marketplace add akezhanmussa/agentius-tokenius
/plugin install agentius-tokenius@agentius-tokenius
```

### Skills

- **bo-katan** — Herdr session commander: spawns, checks on, and recalls Herdr spaces, tabs and agents from a plain-language request.
