import { LeagueShell } from "@/app/components/league-shell";
import { database, formatDate } from "@/lib/league";

export const dynamic = "force-dynamic";

export default async function Cards() {
  const cards = await database().prepare("SELECT number,starts_at FROM cards WHERE published = 1 ORDER BY starts_at DESC")
    .all<{ number: number; starts_at: number }>();
  return <LeagueShell title="Fight cards" active="cards">
    {cards.results.length ? <ul className="league-list">{cards.results.map(card => <li key={card.number}>
      <a href={`/cards/${card.number}`}><strong>ATL {card.number}</strong><span>{formatDate(card.starts_at)}</span></a>
    </li>)}</ul> : <p>No fight cards have been announced.</p>}
  </LeagueShell>;
}
