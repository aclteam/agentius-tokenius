import type { ReactNode } from "react";

export function LeagueNav() {
  return <nav aria-label="League navigation">
    <a href="/cards">Fight cards</a>
    <a href="/results">Results</a>
    <a href="/leaderboard">Leaderboard</a>
    <a href="/account">Account</a>
  </nav>;
}

export function LeagueShell({ title, label, children }: { title: string; label?: string; children: ReactNode }) {
  return <>
    <a className="skip-link" href="#main">Skip to content</a>
    <header className="site-header league-header shell">
      <a className="wordmark" href="/" aria-label="Agentius Tokenius League home">
        <span className="logo-mark" aria-hidden="true">A</span><span>AGENTIUS<br />TOKENIUS LEAGUE</span>
      </a>
      <LeagueNav />
    </header>
    <main id="main" className="league shell">
      {label && <p className="eyebrow">{label}</p>}
      <h1>{title}</h1>
      {children}
    </main>
  </>;
}

export function Status({ message }: { message?: string }) {
  return message ? <p role="status" className="league-status">{message}</p> : null;
}
