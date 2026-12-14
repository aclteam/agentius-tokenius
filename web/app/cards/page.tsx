import { Faceoff } from "@/app/components/faceoff";
import { LeagueShell } from "@/app/components/league-shell";
import { database, formatDate, now, publicFights } from "@/lib/league";
import type { MarketWinner } from "@/lib/market";
import type { Matchup } from "@/lib/models";
import { listModelRecords } from "@/lib/records";

export const dynamic = "force-dynamic";

type Event = {
  number: number; starts_at: number; title: string | null;
  weight_class: string | null;
  winner: MarketWinner | null;
} & (Matchup | Record<keyof Matchup, null>);

export default async function Events() {
  const db = database();
  const at = now();
  const [cards, records] = await Promise.all([
    db.prepare(`SELECT c.number,c.starts_at,h.title,h.axis_model,h.axis_slug,h.axis_name,
      h.allies_model,h.allies_slug,h.allies_name,h.weight_class,r.winner
      FROM cards c LEFT JOIN (${publicFights}) h ON h.card = c.number AND h.slot = 0
      LEFT JOIN staged_results r ON r.fight = h.id AND h.disposition = 'result' AND h.starts_at <= ?1
      WHERE c.published = 1 ORDER BY CASE WHEN c.starts_at > ?1 THEN 0 ELSE 1 END,
        CASE WHEN c.starts_at > ?1 THEN c.starts_at END, c.starts_at DESC`).bind(at).all<Event>(),
    listModelRecords(db, at),
  ]);
  const groups = [
    { label: "Upcoming events", events: cards.results.filter(card => card.starts_at > at) },
    { label: "Past events", events: cards.results.filter(card => card.starts_at <= at) },
  ];

  return <LeagueShell title="Events" active="cards">
    {cards.results.length ? groups.filter(group => group.events.length).map(group => <section className="event-group" key={group.label}>
      <h2 data-reveal>{group.label}</h2>
      <div className="event-list">{group.events.map(card => <article className="event-row" key={card.number} data-reveal>
        <div className="event-meta">
          <p className="eyebrow">ACL {card.number}</p>
          <h3>{card.title ?? "Headliners to be announced"}</h3>
          <p><time dateTime={new Date(card.starts_at * 1000).toISOString()}>{formatDate(card.starts_at)}</time></p>
        </div>
        {card.axis_model !== null && card.weight_class && <Faceoff matchup={{
          ...card, weight_class: card.weight_class,
        }} records={records} winner={card.winner}/>}
        <a className="button button-secondary event-link" href={`/cards/${card.number}`}>View ACL {card.number} <span aria-hidden="true">↗</span></a>
      </article>)}</div>
    </section>) : <p data-reveal>No fight cards have been announced.</p>}
  </LeagueShell>;
}
