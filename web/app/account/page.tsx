import { LeagueShell, Status } from "@/app/components/league-shell";
import { currentUser } from "@/lib/auth";
import { allowance, database, now, weekOf } from "@/lib/league";

export const dynamic = "force-dynamic";

export default async function Account({ searchParams }: { searchParams: Promise<{ message?: string }> }) {
  const { message } = await searchParams;
  const user = await currentUser();
  let balance = 0;
  if (user) {
    const db = database();
    const at = now();
    await allowance(db, user.id, at).run();
    balance = await db.prepare("SELECT COALESCE(SUM(amount),0) AS balance FROM ledger WHERE user_id = ? AND week = ?")
      .bind(user.id, weekOf(at)).first<number>("balance") ?? 0;
  }

  return <LeagueShell title={user ? user.handle : "League account"} active="account">
    <Status message={message} />
    {user ? <section className="league-panel" data-reveal>
      <h2>{balance} play tokens</h2>
      <p>Balances reset on Monday at 00:00 UTC. Refunds and payouts credit the week they’re issued.</p>
      {user.role === "admin" && <p><a className="text-link" href="/admin">Open league administration</a></p>}
      <form action="/api/account" method="post"><button className="button button-secondary" name="action" value="logout">Log out</button></form>
    </section> : <div className="league-columns">{([
      ["login", "Log in"], ["signup", "Sign up"],
    ] as const).map(([action, title]) => <section className="league-panel" key={action} data-reveal>
      <h2>{title}</h2>
      <form className="league-form" action="/api/account" method="post">
        <input type="hidden" name="action" value={action}/>
        <label>Handle<input name="handle" minLength={3} maxLength={30} autoComplete="username" required /></label>
        <label>Passphrase<input name="password" type="password" minLength={12} maxLength={128}
          autoComplete={action === "login" ? "current-password" : "new-password"} required /></label>
        {action === "signup" && <p>Use at least 12 characters for your passphrase.</p>}
        <button className="button button-primary">{title}</button>
      </form>
    </section>)}</div>}
  </LeagueShell>;
}
