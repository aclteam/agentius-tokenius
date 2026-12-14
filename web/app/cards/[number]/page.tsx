import { notFound } from "next/navigation";
import { LeagueShell } from "@/app/components/league-shell";
import { FightRow } from "@/app/components/market-card";
import { database, formatDate, now } from "@/lib/league";
import { listMarkets } from "@/lib/market";
import { listModelRecords } from "@/lib/records";

export const dynamic = "force-dynamic";

export default async function Card({ params }: { params: Promise<{ number: string }> }) {
  const { number } = await params;
  if (!/^[1-9]\d{0,8}$/.test(number)) notFound();
  const db = database();
  const card = await db.prepare("SELECT starts_at FROM cards WHERE number = ? AND published = 1")
    .bind(Number(number)).first<number>("starts_at");
  if (card === null) notFound();
  const at = now();
  const [markets, records] = await Promise.all([listMarkets(db, at, Number(number)), listModelRecords(db, at)]);
  const headliners = markets.filter(market => market.slot === 0);
  const prelims = markets.filter(market => market.slot > 0);

  return <LeagueShell title={`ACL ${number}`} label="Fight card" active="cards">
    <p className="page-subtitle" data-reveal><a className="text-link" href="/cards">All events</a> <span aria-hidden="true">·</span> {formatDate(card)}</p>
    {[
      { heading: "Main event", fights: headliners }, { heading: "Prelims", fights: prelims },
    ].filter(group => group.fights.length).map(group => <section className="event-group" key={group.heading}>
      <h2 data-reveal>{group.heading}</h2>
      <div className="fight-list">{group.fights.map(market => <FightRow key={market.id} market={market} at={at} records={records} showCard={false}/>)}</div>
    </section>)}
  </LeagueShell>;
}
