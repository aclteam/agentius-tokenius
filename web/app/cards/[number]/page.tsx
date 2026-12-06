import { notFound } from "next/navigation";
import { LeagueShell } from "@/app/components/league-shell";
import { database, type Fight, formatDate, publicFights } from "@/lib/league";

export const dynamic = "force-dynamic";

export default async function Card({ params }: { params: Promise<{ number: string }> }) {
  const { number } = await params;
  if (!/^[1-9]\d{0,8}$/.test(number)) notFound();
  const db = database();
  const card = await db.prepare("SELECT starts_at FROM cards WHERE number = ? AND published = 1")
    .bind(Number(number)).first<number>("starts_at");
  if (card === null) notFound();
  const fights = await db.prepare(publicFights + " AND f.card = ? ORDER BY f.slot")
    .bind(Number(number)).all<Fight>();
  return <LeagueShell title={`ATL ${number}`} label="Fight card">
    <p>{formatDate(card)}</p>
    <ol className="league-list">{fights.results.map(fight => <li key={fight.id}>
      <a href={`/fights/${fight.id}`}>
        <span className="eyebrow">{fight.slot === 0 ? "Headline" : "Prelim"} · {fight.weight_class}</span>
        <strong>{fight.title}</strong>
        <span>{fight.axis_model} vs {fight.allies_model}</span>
        {fight.disposition === "postponed" && <span>Postponed</span>}
      </a>
    </li>)}</ol>
  </LeagueShell>;
}
