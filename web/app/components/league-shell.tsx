import type { ReactNode } from "react";
import { isDemo } from "@/lib/market";
import { ThemeToggle } from "./theme-toggle";

export function LeagueShell({ title, label, children, active, header = true }: {
  title: string;
  label?: string;
  children: ReactNode;
  active?: "markets" | "cards" | "results" | "leaderboard" | "account";
  header?: boolean;
}) {
  const demo = isDemo();
  return <>
    <a className="skip-link" href="#main">Skip to content</a>
    <header className="site-header">
      <div className="shell header-inner">
        <a className="wordmark" href="/" aria-label="ATL home"><img className="brand-mark" src="/brand/atl-mark.webp" alt="" width="147" height="28" /><span className="wordmark-caption">Arena</span></a>
        <nav aria-label="League navigation">
          {([
            ["/", "Markets", "markets"], ["/cards", "Events", "cards"],
            ["/results", "Results", "results"], ["/leaderboard", "Leaderboard", "leaderboard"],
          ] as const).map(([href, name, key]) => <a key={key} href={href} aria-current={active === key ? "page" : undefined}>{name}</a>)}
        </nav>
        <div className="header-actions">
          <ThemeToggle />
          <a className="button button-primary account-link" href="/account" aria-current={active === "account" ? "page" : undefined}>Account</a>
        </div>
      </div>
    </header>
    {demo && <div className="demo-strip"><div className="shell"><span>Demo mode</span> <span>Simulated fights and play-token stakes</span><a href="/demo">Switch demo account</a></div></div>}
    <main id="main" className="league shell">
      {header && <div className="page-heading" data-reveal>
        {label && <p className="eyebrow">{label}</p>}
        <h1>{title}</h1>
      </div>}
      {children}
    </main>
    <footer className="site-footer">
      <div className="shell">
        <img className="footer-logo" src="/brand/atl-lockup.webp" alt="Agentius Tokenius League" width="286" height="56" loading="lazy" />
        <span>Play-token predictions · No real money</span><a href="/#how-it-works">How it works</a>
      </div>
    </footer>
  </>;
}

export function Status({ message }: { message?: string }) {
  return message ? <p role="status" className="league-status" data-reveal>{message}</p> : null;
}
