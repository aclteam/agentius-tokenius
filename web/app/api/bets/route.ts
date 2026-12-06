import { currentUser } from "@/lib/auth";
import { redirectTo, sameOrigin } from "@/lib/forms";
import { database, now, placeBet } from "@/lib/league";

export async function POST(request: Request) {
  if (!sameOrigin(request)) return new Response("Forbidden", { status: 403 });
  const user = await currentUser();
  if (!user) return redirectTo(request, "/account", "Log in to place a bet.");
  const form = await request.formData();
  const fight = form.get("fight");
  const side = form.get("side");
  const rawStake = form.get("stake");
  if (typeof fight !== "string" || !/^[a-f0-9-]{36}$/.test(fight)) return new Response("Invalid fight", { status: 400 });
  const path = `/fights/${fight}`;
  if ((side !== "axis" && side !== "allies") || typeof rawStake !== "string" || !/^[1-9]\d{0,4}$/.test(rawStake) || Number(rawStake) > 10_000) {
    return redirectTo(request, path, "Choose a side and enter a whole-number stake.");
  }
  try {
    await placeBet(database(), user.id, fight, side, Number(rawStake), now());
    return redirectTo(request, path, "Bet placed.");
  } catch (error) {
    const message = String(error);
    if (message.includes("betting_closed")) return redirectTo(request, path, "Betting is closed.");
    if (message.includes("insufficient_tokens")) return redirectTo(request, path, "You do not have enough tokens.");
    if (message.includes("bets.fight, bets.user_id")) return redirectTo(request, path, "You already placed a bet on this fight.");
    throw error;
  }
}
