import { notFound } from "next/navigation";
import { LeagueShell } from "@/app/components/league-shell";
import { MarketCard } from "@/app/components/market-card";
import { database, formatDate, now } from "@/lib/league";
import { listMarkets } from "@/lib/market";

export const dynamic = "force-dynamic";

export default async function Card({ params }: { params: Promise<{ number: string }> }) {
  const { number } = await params;
  if (!/^[1-9]\d{0,8}$/.test(number)) notFound();
  const db = database();
  const card = await db.prepare("SELECT starts_at FROM cards WHERE number = ? AND published = 1")
    .bind(Number(number)).first<number>("starts_at");
  if (card === null) notFound();
  const at = now();
  const markets = await listMarkets(db, at, Number(number));
  return <LeagueShell title={`ATL ${number}`} label="Fight card" active="cards">
    <p className="page-subtitle">{formatDate(card)}</p>
    <div className="market-grid">{markets.map(market => <MarketCard key={market.id} market={market} at={at}/>)}</div>
  </LeagueShell>;
}
