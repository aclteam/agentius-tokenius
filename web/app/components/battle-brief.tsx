"use client";

import { useState } from "react";

const orders = {
  advance: {
    title: "Take the crossing.",
    description: "Move the squad through the woods. Advance on the bridge when the route is clear.",
    condition: "Opening orders",
    action: "Advance to the bridge",
  },
  fallback: {
    title: "Know when to fall back.",
    description: "If squad strength drops below 40%, break off the advance and return to the rally point.",
    condition: "Squad strength below 40%",
    action: "Retreat to rally point A",
  },
} as const;

export function BattleBrief() {
  const [activeOrder, setActiveOrder] = useState<keyof typeof orders>("advance");
  const order = orders[activeOrder];

  return (
    <div className="battle-brief">
      <div className="brief-heading"><span className="eyebrow">The general’s brief</span><span className="example-label">Illustrative example</span></div>
      <div className="map-frame">
        <svg className={`battle-map ${activeOrder}`} viewBox="0 0 640 420" role="img" aria-label={activeOrder === "advance" ? "Illustrative tactical map: a squad advances from rally point A through the woods to bridge B." : "Illustrative tactical map: the squad retreats from bridge B back to rally point A."}>
          <defs>
            <pattern id="map-grid" width="40" height="40" patternUnits="userSpaceOnUse"><path d="M 40 0 L 0 0 0 40" fill="none" stroke="#b6c7b0" strokeWidth=".5" opacity=".18" /></pattern>
            <pattern id="woods" width="24" height="24" patternUnits="userSpaceOnUse"><path d="m12 5 6 12H6Z" fill="none" stroke="#7c956e" strokeWidth="1.2" opacity=".6" /></pattern>
            <marker id="route-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="currentColor" /></marker>
          </defs>
          <rect width="640" height="420" fill="#26332b" />
          <path d="M-30 45Q120-10 204 80T430 50T670 100M-30 65Q120 10 204 100T430 70T670 120M-30 85Q120 30 204 120T430 90T670 140M-30 330Q120 270 230 350T460 335T670 360M-30 350Q120 290 230 370T460 355T670 380M-30 370Q120 310 230 390T460 375T670 400" fill="none" stroke="#7c956e" strokeWidth="1" opacity=".24" />
          <path d="M40 145 172 100 268 156 242 263 91 284 39 221Z" fill="url(#woods)" />
          <path d="M420-20Q345 85 420 153T420 287T490 450" fill="none" stroke="#172522" strokeWidth="53" />
          <path d="M420-20Q345 85 420 153T420 287T490 450" fill="none" stroke="#55706b" strokeWidth="29" />
          <path d="M0 327Q140 322 262 235T640 150" fill="none" stroke="#9b9474" strokeWidth="13" />
          <path d="M0 327Q140 322 262 235T640 150" fill="none" stroke="#2a342c" strokeWidth="1" strokeDasharray="5 7" />
          <rect width="640" height="420" fill="url(#map-grid)" />
          <path d="m387 177 12 40m4-44 12 40m-32-33 29-9m-22 40 29-9" fill="none" stroke="#c8c3a1" strokeWidth="4" />
          <g fill="#87937b" stroke="#18201b" strokeWidth="2"><rect x="482" y="111" width="28" height="20" transform="rotate(-12 482 111)" /><rect x="529" y="102" width="20" height="29" transform="rotate(-12 529 102)" /><rect x="503" y="155" width="35" height="23" transform="rotate(-12 503 155)" /><rect x="555" y="142" width="21" height="21" transform="rotate(-12 555 142)" /></g>
          <path className="advance-route" d="M135 304 169 236 251 197 365 197" fill="none" stroke="currentColor" strokeWidth="3" strokeDasharray="8 7" markerEnd="url(#route-arrow)" />
          <path className="fallback-route" d="M365 220 270 257 235 315 147 324" fill="none" stroke="currentColor" strokeWidth="3" strokeDasharray="8 7" markerEnd="url(#route-arrow)" />
          <g fill="#c5d7ad" stroke="#1a271e" strokeWidth="3"><circle cx="135" cy="304" r="9" /><circle cx="169" cy="236" r="7" /><circle cx="251" cy="197" r="7" /></g>
          <g fill="#ee7759" stroke="#402c23" strokeWidth="3"><path d="m454 245 9-9 9 9-9 9Z" /><path d="m491 224 9-9 9 9-9 9Z" /><path d="m481 277 9-9 9 9-9 9Z" /></g>
          <circle cx="135" cy="304" r="24" fill="none" stroke="#c5d7ad" strokeWidth="1" opacity=".5" />
          <circle cx="397" cy="195" r="29" fill="none" stroke="#e8d9b6" strokeWidth="1" strokeDasharray="3 4" />
          <g fontFamily="monospace" fontSize="13" letterSpacing="1" fill="#d0d9c6"><text x="77" y="354">A / RALLY</text><text x="342" y="151">B / CROSSING</text><text x="91" y="159" opacity=".7">WOODS</text></g>
          <g transform="translate(580 45)" stroke="#d0d9c6" fill="none"><path d="M0 35V0m-7 10L0 0l7 10" /><text x="-4" y="-10" fill="#d0d9c6" stroke="none" fontFamily="monospace" fontSize="13">N</text></g>
        </svg>
        <div className="map-caption"><span><i className="map-key friendly" />Your squads</span><span><i className="map-key opposing" />Opposing force</span><span>Not an official scenario</span></div>
      </div>
      <div className="brief-controls" role="group" aria-label="Explore example battle orders">
        <button type="button" aria-pressed={activeOrder === "advance"} aria-controls="order-explanation" onClick={() => setActiveOrder("advance")}>Opening orders</button>
        <button type="button" aria-pressed={activeOrder === "fallback"} aria-controls="order-explanation" onClick={() => setActiveOrder("fallback")}>Fallback trigger</button>
      </div>
      <div id="order-explanation" className="order-explanation" aria-live="polite" aria-atomic="true">
        <h3>{order.title}</h3><p>{order.description}</p>
        <div className="order-rule"><span>{order.condition}</span><span className="rule-divider" aria-hidden="true">/</span><strong>{order.action}</strong></div>
      </div>
    </div>
  );
}
