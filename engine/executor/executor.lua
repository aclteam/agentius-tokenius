--[[
  ATL executor.lua (Phase 2 EXEC track: P6 squads/orders, P7 regroup/leash, P8 triggers, P9 fog).

  Generic plan executor for OpenRA's Lua sandbox. It consumes the Lua `PLAN` table produced by
  engine/plan-protocol/compile_plan.py (atl-plan/0) and contains NO mission data.

  INPUTS (globals set by other map scripts, loaded BEFORE this file in rules.yaml `Scripts:`):
    PLAN        a single compiled plan (the compiler's output file, unmodified), or
    ATL_PLANS   an array of compiled plans, one per side (two-side matches). Wins over PLAN.
                tools/build_map.py makes it by rewriting each file's leading `PLAN = {`.
    ATL_SIDES   optional { sideId = "EnginePlayerName" }, e.g. { germany = "USSR", usa = "Greece" }.
                A side id with no entry is used as the player name itself.
    ATL_CONFIG  optional executor tuning (all optional):
                  leash         cells; units this far ahead of the squad's slowest unit wait (0 = off, default 10)
                  leashMaxWait  ticks; give up waiting for stragglers on a leg after this long (default 300)
                  holdLeash     cells; an idle unit holding further than this from its anchor walks back (0 = off, default 6)
                  timeLimit     ticks; at this tick the side with the lower remaining-HP fraction loses (0/nil = none)
                  camera        { x, y } cell the (GUI) camera starts on
                  tag           log prefix (default "[ATL]")
                  judge         false = the executor adds no objectives and never ends the match: the mod's own
                                win condition (ATL: the AtlBattle world trait) is the only judge. Default true.

  PLAN SHAPE (see engine/plan-protocol/README.md "Compiled Lua"):
    side, enemy, pollInterval, arriveRadius, legTimeout, retreatTo?, waypoints = { ["Name"] = {x=,y=} },
    squads = { { id, startDelay, stance, units = {actor names},
                 orders   = { { kind = move|attack_move|hunt|hold, to?, stance?, ticks? } },
                 triggers = { { id, when = { <one condition> }, ["do"] = { kind, to?, stance? } } } } }
    conditions: strength_below | tick_after | enemy_spotted = {radius, near?} | area_taken = {at, radius}
                | squad_destroyed = "squadId"

  SEMANTICS
    * Names: waypoint names resolve in PLAN.waypoints first, then Map.NamedActor(name).Location.
      Unit names are Map.NamedActor names and must be owned by the plan's side.
    * A squad waits `startDelay` ticks, then runs its orders one leg at a time. A move/attack_move leg ends
      when every live unit is within arriveRadius cells of the target (or idle), or after legTimeout ticks.
      `hunt` never ends; `hold` never ends unless it has `ticks` (then it is a wait of that many ticks).
    * Stances: the squad `stance` is applied to its units at world load, an order `stance` from that leg on,
      a trigger `do.stance` when the trigger fires. Names: hold_fire, return_fire, defend, attack_anything.
    * Triggers: checked every poll, in list order, for a started squad that is `active` (running orders) or `done`
      (all orders finished and standing still). A trigger fires at most once; the first to fire takes the squad over
      for good: remaining orders are dropped, units Stop(), then `do` is issued. After a move/attack_move arrives
      (or legTimeout passes) the squad holds there. (S7 semantics, extended: `done` squads stay armed.)
    * P7 regroup/leash (executor option, not plan content): during a move/attack_move leg of an `active` squad, a
      unit more than `leash` cells ahead of the squad's slowest unit (by distance to the target) Stop()s and waits
      (REGROUP wait); it resumes once the slowest is within leash/2 (REGROUP go) or after leashMaxWait ticks
      (REGROUP giveup, leash off for the rest of that leg). Triggered retreats are not leashed (units just run).
      While a squad holds, an idle unit farther than holdLeash from its anchor (the last move target, or the
      squad centroid when the hold started) walks back (LEASH).
    * Two sides: every plan gets its own runner; players are enemies per `PLAN.enemy`. The match ends when one side's
      ground attackers are all dead (RESULT line + objectives completed/failed) or at ATL_CONFIG.timeLimit.

  FOG (P9): a side's conditions use only what that side can see. `enemy_spotted` and `area_taken` count an enemy only
  while `actor.CanBeViewedByPlayer(<the side's player>)` is true, i.e. the engine's own fog/shroud/cloak rules, with
  vision from every unit of the side (not just the squad). The other conditions read own units and the clock only.
  So `area_taken` means "no enemy I can see in there": an unseen one does not block it. There is no memory: an enemy
  that went back into the fog no longer counts. With fog off the engine reports every explored enemy as visible.
  Requires the engine's CanBeViewedByPlayer Lua binding; the match cannot load without it (no ground-truth fallback).
  NOT covered: the `hunt` order is the engine's Hunt activity, which seeks targets regardless of visibility.

  DETERMINISM: runs in lockstep on every client. Only arrays + ipairs (never pairs/next), no randomness, only
  DateTime.GameTime for time, no actor userdata as table keys (per-unit state is indexed by position in the squad).
  math.sqrt is used for distances: IEEE correctly rounded, identical everywhere. Output lines are tick-stamped.
]]

local Cfg = ATL_CONFIG or {}
local TAG = Cfg.tag or "[ATL]"

local STANCES = { hold_fire = "HoldFire", return_fire = "ReturnFire", defend = "Defend", attack_anything = "AttackAnything" }
local KINDS = { move = true, attack_move = true, hunt = true, hold = true }
local CONDS = { strength_below = true, tick_after = true, enemy_spotted = true, area_taken = true, squad_destroyed = true }

local Runs = {}          -- one runner per plan, in plan order
local matchOver = false

local function log(msg)
	print(TAG .. " t=" .. DateTime.GameTime .. " " .. msg)
end

local function Fatal(msg)
	FatalError("ATL: " .. msg)
end

-- ---------------------------------------------------------------------------------------------------------
-- helpers
-- ---------------------------------------------------------------------------------------------------------

local function Opt(run, key, default)
	local v = Cfg[key]
	if v == nil then v = run.plan[key] end
	if v == nil then v = default end
	return v
end

local function Cell(run, name)
	local c = run.cells[name]
	if c ~= nil then return c end
	local wp = run.plan.waypoints and run.plan.waypoints[name]
	if wp ~= nil then
		c = CPos.New(wp.x, wp.y)
	else
		local a = Map.NamedActor(name)
		if a == nil then Fatal("side " .. run.side .. ": unknown waypoint '" .. tostring(name) .. "'") end
		c = a.Location
	end
	run.cells[name] = c
	return c
end

local function Dist(a, b)
	local dx, dy = a.X - b.X, a.Y - b.Y
	return math.sqrt(dx * dx + dy * dy)
end

local function LiveUnits(squad)
	local live = {}
	for _, u in ipairs(squad.units) do
		if not u.IsDead then live[#live + 1] = u end
	end
	return live
end

local function SquadStrength(squad)
	local hp = 0
	for _, u in ipairs(squad.units) do
		if not u.IsDead then hp = hp + u.Health end
	end
	if squad.initialHp <= 0 then return 0 end
	return hp / squad.initialHp
end

local function MaxDist(squad, cell)
	local m = 0
	for _, u in ipairs(squad.units) do
		if not u.IsDead then
			local d = Dist(u.Location, cell)
			if d > m then m = d end
		end
	end
	return m
end

local function Centroid(squad)
	local sx, sy, n = 0, 0, 0
	for _, u in ipairs(squad.units) do
		if not u.IsDead then
			sx = sx + u.Location.X; sy = sy + u.Location.Y; n = n + 1
		end
	end
	if n == 0 then return nil end
	return CPos.New(math.floor(sx / n + 0.5), math.floor(sy / n + 0.5))
end

local function SetStance(squad, stance)
	if stance == nil then return end
	local s = STANCES[stance]
	if s == nil then Fatal("unknown stance '" .. tostring(stance) .. "'") end
	squad.stance = stance
	for _, u in ipairs(squad.units) do
		if not u.IsDead then u.Stance = s end
	end
end

-- Fog (P9): the only place that decides which enemy actors a side may react to. Limited to armed mobile units (the
-- things a battle plan reacts to; buildings/props never count) that the side's player can currently see.
-- Cached per tick so several triggers in one poll scan the world once.
local function VisibleEnemies(run)
	local t = DateTime.GameTime
	if run.visT ~= t then
		run.visT = t
		local vis = {}
		-- GetActors() would also return the Player actor, which has no Location
		for _, e in ipairs(run.enemyPlayer.GetGroundAttackers()) do
			if not e.IsDead and e.CanBeViewedByPlayer(run.player) then vis[#vis + 1] = e end
		end
		run.vis = vis
	end
	return run.vis
end

local function AnyEnemyWithin(run, center, radius)
	for _, e in ipairs(VisibleEnemies(run)) do
		if not e.IsDead and Dist(e.Location, center) <= radius then return true end
	end
	return false
end

-- ---------------------------------------------------------------------------------------------------------
-- orders
-- ---------------------------------------------------------------------------------------------------------

local function IssueUnit(run, u, order)
	local reach = math.max(run.arriveRadius - 1, 0)
	if order.kind == "move" then
		u.Move(Cell(run, order.to), reach)
	elseif order.kind == "attack_move" then
		u.AttackMove(Cell(run, order.to), reach)
	elseif order.kind == "hunt" then
		u.Hunt()
	end
end

-- Replace the squad's activity with one order (Stop first: actor orders queue).
local function IssueOrder(run, squad, order)
	squad.current = order
	squad.legStart = DateTime.GameTime
	squad.waiting = {}          -- leash state per unit index
	squad.waitSince = nil
	squad.leashOff = false
	SetStance(squad, order.stance)
	if order.to ~= nil and (order.kind == "move" or order.kind == "attack_move") then
		squad.anchor = Cell(run, order.to)
	elseif order.kind == "hold" and squad.anchor == nil then
		squad.anchor = Centroid(squad)
	end
	for _, u in ipairs(squad.units) do
		if not u.IsDead then
			u.Stop()
			IssueUnit(run, u, order)
		end
	end
end

local function StartLeg(run, squad)
	squad.leg = squad.leg + 1
	local order = squad.def.orders[squad.leg]
	if order == nil then
		squad.state = "done"
		log(string.format("FINISHED side=%s squad=%s all orders done (live %d/%d, strength %.2f)", run.side, squad.id,
			#LiveUnits(squad), #squad.units, SquadStrength(squad)))
		return
	end
	log(string.format("LEG side=%s squad=%s %d/%d %s %s%s (live %d/%d, strength %.2f)", run.side, squad.id, squad.leg,
		#squad.def.orders, order.kind, order.to or "-", order.ticks and (" ticks=" .. order.ticks) or "",
		#LiveUnits(squad), #squad.units, SquadStrength(squad)))
	IssueOrder(run, squad, order)
end

-- Has the current move/attack_move/hold leg finished? Returns done(bool), why("ARRIVED"|"TIMEOUT"|"WAITED"|nil)
local function LegDone(run, squad)
	local order = squad.current
	local age = DateTime.GameTime - squad.legStart
	if order.kind == "hunt" then return false end
	if order.kind == "hold" then
		if order.ticks ~= nil and age >= order.ticks then return true, "WAITED" end
		return false
	end
	if age >= run.legTimeout then return true, "TIMEOUT" end
	local target = Cell(run, order.to)
	local r = run.arriveRadius
	for _, u in ipairs(squad.units) do
		if not u.IsDead and not u.IsIdle and Dist(u.Location, target) > r then return false end
	end
	return true, "ARRIVED"
end

-- ---------------------------------------------------------------------------------------------------------
-- P7: regroup (leash) while moving, leash to the anchor while holding
-- ---------------------------------------------------------------------------------------------------------

local function Regroup(run, squad)
	local leash = Opt(run, "leash", 10)
	local order = squad.current
	if leash <= 0 or squad.leashOff or (order.kind ~= "move" and order.kind ~= "attack_move") then return end
	local target = Cell(run, order.to)
	local dmax, n = 0, 0
	for _, u in ipairs(squad.units) do
		if not u.IsDead then
			n = n + 1
			local d = Dist(u.Location, target)
			if d > dmax then dmax = d end
		end
	end
	if n < 2 then return end
	local anyWaiting = false
	for i, u in ipairs(squad.units) do
		if not u.IsDead then
			local d = Dist(u.Location, target)
			if squad.waiting[i] then
				if dmax - d <= leash / 2 then
					squad.waiting[i] = false
					IssueUnit(run, u, order)
					log(string.format("REGROUP go side=%s squad=%s unit=%d (spread %.1f)", run.side, squad.id, i, dmax - d))
				else
					anyWaiting = true
				end
			elseif d > run.arriveRadius and dmax - d > leash then
				squad.waiting[i] = true
				anyWaiting = true
				u.Stop()
				if squad.waitSince == nil then squad.waitSince = DateTime.GameTime end
				log(string.format("REGROUP wait side=%s squad=%s unit=%d (%.1f cells ahead of slowest)", run.side, squad.id, i, dmax - d))
			end
		end
	end
	if not anyWaiting then
		squad.waitSince = nil
	elseif DateTime.GameTime - squad.waitSince >= Opt(run, "leashMaxWait", 300) then
		squad.leashOff = true
		squad.waitSince = nil
		for i, u in ipairs(squad.units) do
			if not u.IsDead and squad.waiting[i] then
				squad.waiting[i] = false
				IssueUnit(run, u, order)
			end
		end
		log(string.format("REGROUP giveup side=%s squad=%s leg %d (leash off for this leg)", run.side, squad.id, squad.leg))
	end
end

local function HoldLeash(run, squad)
	local r = Opt(run, "holdLeash", 6)
	if r <= 0 or squad.anchor == nil then return end
	if r < run.arriveRadius then r = run.arriveRadius end   -- never ask for less than a move can deliver
	for i, u in ipairs(squad.units) do
		if not u.IsDead and u.IsIdle and Dist(u.Location, squad.anchor) > r then
			u.Move(squad.anchor, math.max(run.arriveRadius - 1, 0))
			log(string.format("LEASH side=%s squad=%s unit=%d returns to anchor (%.1f cells away)", run.side, squad.id, i,
				Dist(u.Location, squad.anchor)))
		end
	end
end

-- ---------------------------------------------------------------------------------------------------------
-- P8: triggers
-- ---------------------------------------------------------------------------------------------------------

local function FindSquad(run, id)
	for _, s in ipairs(run.squads) do
		if s.id == id then return s end
	end
	return nil
end

-- Returns a human-readable reason when the trigger's condition holds, else nil.
local function Condition(run, squad, trig)
	local w = trig.when
	if w.strength_below ~= nil then
		local s = SquadStrength(squad)
		if s < w.strength_below then return string.format("strength %.2f < %.2f", s, w.strength_below) end
	elseif w.tick_after ~= nil then
		if DateTime.GameTime >= w.tick_after then return "tick " .. DateTime.GameTime .. " >= " .. w.tick_after end
	elseif w.enemy_spotted ~= nil then
		local es = w.enemy_spotted
		if es.near ~= nil then
			if AnyEnemyWithin(run, Cell(run, es.near), es.radius) then
				return string.format("enemy within %d of %s", es.radius, es.near)
			end
		else
			for _, u in ipairs(squad.units) do
				if not u.IsDead and AnyEnemyWithin(run, u.Location, es.radius) then
					return string.format("enemy within %d of squad", es.radius)
				end
			end
		end
	elseif w.area_taken ~= nil then
		local at = w.area_taken
		local c = Cell(run, at.at)
		local own = false
		for _, u in ipairs(squad.units) do
			if not u.IsDead and Dist(u.Location, c) <= at.radius then own = true end
		end
		if own and not AnyEnemyWithin(run, c, at.radius) then
			return string.format("area %s r=%d taken", at.at, at.radius)
		end
	elseif w.squad_destroyed ~= nil then
		local other = FindSquad(run, w.squad_destroyed)
		if other ~= nil and #LiveUnits(other) == 0 then return "squad " .. other.id .. " destroyed" end
	end
	return nil
end

local function FireTrigger(run, squad, trig, why)
	local act = trig["do"]
	local order = { kind = act.kind, to = act.to, stance = act.stance }
	if order.to == nil and (order.kind == "move" or order.kind == "attack_move") then order.to = run.plan.retreatTo end
	squad.state = "triggered"
	squad.trigger = trig
	squad.anchor = nil
	log(string.format("TRIGGER %s side=%s squad=%s %s at leg %d/%d (live %d/%d) -> %s %s", trig.id or "?", run.side,
		squad.id, why, squad.leg, #squad.def.orders, #LiveUnits(squad), #squad.units, order.kind, order.to or "-"))
	Media.DisplayMessage(run.side .. "/" .. squad.id .. ": " .. (trig.id or "trigger") .. " -> " .. order.kind .. " " .. (order.to or ""), TAG)
	IssueOrder(run, squad, order)
end

local function CheckTriggers(run, squad)
	for _, trig in ipairs(squad.def.triggers or {}) do
		if not trig.fired then
			local why = Condition(run, squad, trig)
			if why ~= nil then
				trig.fired = true
				FireTrigger(run, squad, trig, why)
				return true
			end
		end
	end
	return false
end

-- ---------------------------------------------------------------------------------------------------------
-- per-squad update
-- ---------------------------------------------------------------------------------------------------------

local function UpdateSquad(run, squad)
	if squad.state == "dead" then return end
	if #LiveUnits(squad) == 0 then
		squad.state = "dead"
		log(string.format("DESTROYED side=%s squad=%s (state was %s)", run.side, squad.id, squad.prevState or "?"))
		return
	end
	squad.prevState = squad.state
	local now = DateTime.GameTime

	if squad.state == "waiting" then
		if now >= squad.def.startDelay then
			squad.state = "active"
			StartLeg(run, squad)
		end
		return
	end

	if squad.state == "active" or squad.state == "done" then
		if CheckTriggers(run, squad) then return end
	end

	if squad.state == "active" then
		local done, why = LegDone(run, squad)
		if done then
			local order = squad.current
			if why ~= "WAITED" then
				log(string.format("%s side=%s squad=%s %s %s after %d ticks (live %d/%d, strength %.2f)", why, run.side, squad.id,
					order.kind, order.to or "-", now - squad.legStart, #LiveUnits(squad), #squad.units, SquadStrength(squad)))
			else
				log(string.format("WAITED side=%s squad=%s hold %d ticks", run.side, squad.id, order.ticks))
			end
			StartLeg(run, squad)
		else
			Regroup(run, squad)
			if squad.current.kind == "hold" then HoldLeash(run, squad) end
		end
	elseif squad.state == "done" then
		HoldLeash(run, squad)
	elseif squad.state == "triggered" then
		local order = squad.current
		if order.kind == "hunt" then return end
		if order.kind == "hold" then
			HoldLeash(run, squad)
			return
		end
		local done, why = LegDone(run, squad)
		if done then
			squad.state = "holding"
			squad.anchor = Cell(run, order.to)
			log(string.format("%s side=%s squad=%s %s %s after %d ticks (live %d/%d, strength %.2f, max dist %.1f cells) -> holding",
				why, run.side, squad.id, order.kind, order.to, now - squad.legStart, #LiveUnits(squad), #squad.units,
				SquadStrength(squad), MaxDist(squad, squad.anchor)))
			Media.DisplayMessage(run.side .. "/" .. squad.id .. ": holding at " .. order.to, TAG)
			for _, u in ipairs(squad.units) do
				if not u.IsDead then u.Stop() end
			end
		end
	elseif squad.state == "holding" then
		HoldLeash(run, squad)
	end
end

-- ---------------------------------------------------------------------------------------------------------
-- load-time validation + setup
-- ---------------------------------------------------------------------------------------------------------

local function CheckAction(run, squad, where, act, needTarget)
	if type(act) ~= "table" or not KINDS[act.kind] then Fatal(where .. ": bad kind '" .. tostring(act and act.kind) .. "'") end
	if act.stance ~= nil and STANCES[act.stance] == nil then Fatal(where .. ": unknown stance '" .. tostring(act.stance) .. "'") end
	if act.to ~= nil then Cell(run, act.to) end
	if needTarget and (act.kind == "move" or act.kind == "attack_move") and act.to == nil and run.plan.retreatTo == nil then
		Fatal(where .. ": " .. act.kind .. " needs 'to' (and plan has no retreatTo)")
	end
	if act.kind == "hold" and act.ticks ~= nil and type(act.ticks) ~= "number" then Fatal(where .. ": ticks must be a number") end
end

local function CheckWhen(run, squad, where, w)
	if type(w) ~= "table" then Fatal(where .. ": 'when' must be a table") end
	local found
	for _, key in ipairs({ "strength_below", "tick_after", "enemy_spotted", "area_taken", "squad_destroyed" }) do
		if w[key] ~= nil then
			if found ~= nil then Fatal(where .. ": more than one condition (" .. found .. ", " .. key .. ")") end
			found = key
		end
	end
	if found == nil then Fatal(where .. ": no known condition (" .. "strength_below, tick_after, enemy_spotted, area_taken, squad_destroyed)") end
	local v = w[found]
	if found == "strength_below" or found == "tick_after" then
		if type(v) ~= "number" then Fatal(where .. ": " .. found .. " must be a number") end
	elseif found == "enemy_spotted" then
		if type(v) ~= "table" or type(v.radius) ~= "number" then Fatal(where .. ": enemy_spotted needs radius") end
		if v.near ~= nil then Cell(run, v.near) end
	elseif found == "area_taken" then
		if type(v) ~= "table" or type(v.radius) ~= "number" or v.at == nil then Fatal(where .. ": area_taken needs at + radius") end
		Cell(run, v.at)
	elseif found == "squad_destroyed" then
		if FindSquad(run, v) == nil then Fatal(where .. ": squad_destroyed refers to unknown squad '" .. tostring(v) .. "'") end
	end
end

local function PlayerFor(sideId)
	local sides = ATL_SIDES
	local name = sideId
	if sides ~= nil and sides[sideId] ~= nil then name = sides[sideId] end
	local p = Player.GetPlayer(name)
	if p == nil then Fatal("side '" .. tostring(sideId) .. "': no engine player '" .. tostring(name) .. "'") end
	return p
end

local function BuildRun(plan, index)
	if type(plan) ~= "table" or type(plan.squads) ~= "table" then Fatal("plan " .. index .. " has no squads") end
	local run = {
		plan = plan, side = plan.side or ("plan" .. index), cells = {}, squads = {},
		arriveRadius = plan.arriveRadius or 3, legTimeout = plan.legTimeout or 1500, poll = plan.pollInterval or 10,
		visT = -1,
	}
	run.player = PlayerFor(run.side)
	if plan.enemy == nil then Fatal("side " .. run.side .. ": plan.enemy missing") end
	run.enemyPlayer = PlayerFor(plan.enemy)
	if plan.retreatTo ~= nil then Cell(run, plan.retreatTo) end

	for i, def in ipairs(plan.squads) do
		local squad = { id = def.id, def = def, units = {}, leg = 0, state = "waiting", initialHp = 0, waiting = {} }
		def.startDelay = def.startDelay or 0
		for _, name in ipairs(def.units) do
			local a = Map.NamedActor(name)
			if a == nil or a.Owner ~= run.player then Fatal("side " .. run.side .. " squad " .. def.id .. ": bad unit '" .. name .. "'") end
			if not a.HasProperty("CanBeViewedByPlayer") then
				Fatal("engine has no CanBeViewedByPlayer Lua binding; fog-honest triggers cannot be evaluated")
			end
			squad.units[#squad.units + 1] = a
			squad.initialHp = squad.initialHp + a.Health
		end
		run.squads[i] = squad
	end
	-- validate orders/triggers after all squads exist (squad_destroyed refers to siblings)
	for _, squad in ipairs(run.squads) do
		local def = squad.def
		for n, o in ipairs(def.orders or {}) do CheckAction(run, squad, "side " .. run.side .. " squad " .. squad.id .. " order " .. n, o, false) end
		for _, trig in ipairs(def.triggers or {}) do
			local where = "side " .. run.side .. " squad " .. squad.id .. " trigger " .. tostring(trig.id)
			CheckWhen(run, squad, where, trig.when)
			CheckAction(run, squad, where .. " do", trig["do"], true)
		end
		if def.stance ~= nil then SetStance(squad, def.stance) end
		log(string.format("SQUAD side=%s id=%s units=%d orders=%d triggers=%d delay=%d stance=%s", run.side, squad.id,
			#squad.units, #(def.orders or {}), #(def.triggers or {}), def.startDelay, def.stance or "-"))
	end
	return run
end

local function SideFraction(run)
	local hp, start = 0, 0
	for _, squad in ipairs(run.squads) do
		start = start + squad.initialHp
		for _, u in ipairs(squad.units) do
			if not u.IsDead then hp = hp + u.Health end
		end
	end
	if start <= 0 then return 0 end
	return hp / start
end

local function LogSummary()
	for _, run in ipairs(Runs) do
		for _, squad in ipairs(run.squads) do
			local extra = ""
			if squad.trigger ~= nil and squad.anchor ~= nil and #LiveUnits(squad) > 0 then
				extra = string.format(", trigger %s, max dist from anchor %.1f cells", squad.trigger.id or "?", MaxDist(squad, squad.anchor))
			end
			log(string.format("SUMMARY side=%s squad=%s state=%s live %d/%d strength %.2f%s", run.side, squad.id, squad.state,
				#LiveUnits(squad), #squad.units, SquadStrength(squad), extra))
		end
		log(string.format("SUMMARY side=%s remaining %.3f", run.side, SideFraction(run)))
	end
end

-- winner/loser are runs (either may be nil: one-plan matches have no runner for the other side).
-- Loser only: every other side wins. Neither: draw, every side fails its objective.
local function EndMatch(winnerRun, loserRun, reason)
	if matchOver then return end
	matchOver = true
	if winnerRun == nil and loserRun ~= nil then
		for _, run in ipairs(Runs) do
			if run ~= loserRun then winnerRun = run end
		end
	end
	if winnerRun ~= nil then
		log("RESULT: " .. winnerRun.side .. " wins (" .. reason .. ")")
	elseif loserRun ~= nil then
		log("RESULT: " .. loserRun.side .. " loses (" .. reason .. ")")
	else
		log("RESULT: draw (" .. reason .. ")")
	end
	LogSummary()
	for _, run in ipairs(Runs) do
		if run == winnerRun then run.player.MarkCompletedObjective(run.objective) else run.player.MarkFailedObjective(run.objective) end
	end
end

WorldLoaded = function()
	local plans = ATL_PLANS
	if plans == nil then
		if PLAN == nil then Fatal("neither ATL_PLANS nor PLAN is defined (load the compiled plan before executor.lua)") end
		plans = { PLAN }
	end
	for i, plan in ipairs(plans) do Runs[i] = BuildRun(plan, i) end
	if #Runs == 0 then Fatal("no plans") end

	if Cfg.camera ~= nil then Camera.Position = Map.CenterOfCell(CPos.New(Cfg.camera.x, Cfg.camera.y)) end
	if Cfg.judge == false then return end
	for _, run in ipairs(Runs) do
		run.objective = run.player.AddPrimaryObjective("Destroy all " .. run.enemyPlayer.Name .. " forces.")
	end
	-- a side wins when every ground attacker of its enemy is dead; it loses when all of its own are dead
	for _, run in ipairs(Runs) do
		local foes = run.enemyPlayer.GetGroundAttackers()
		local own = run.player.GetGroundAttackers()
		log("side " .. run.side .. ": ground attackers own " .. #own .. ", enemy " .. #foes)
		Trigger.OnAllKilled(foes, function()
			EndMatch(run, nil, run.plan.enemy .. " ground attackers all destroyed")
		end)
		Trigger.OnAllKilled(own, function()
			EndMatch(nil, run, run.side .. " ground attackers all destroyed")
		end)
	end
end

Tick = function()
	if matchOver then return end
	local now = DateTime.GameTime
	for _, run in ipairs(Runs) do
		if now % run.poll == 0 then
			for _, squad in ipairs(run.squads) do UpdateSquad(run, squad) end
		end
	end
	local limit = Cfg.timeLimit
	if Cfg.judge ~= false and limit ~= nil and limit > 0 and now >= limit and #Runs >= 2 then
		local a, b = Runs[1], Runs[2]
		local fa, fb = SideFraction(a), SideFraction(b)
		if fa > fb then EndMatch(a, b, string.format("time limit, remaining %.3f vs %.3f", fa, fb))
		elseif fb > fa then EndMatch(b, a, string.format("time limit, remaining %.3f vs %.3f", fb, fa))
		else EndMatch(nil, nil, "time limit, equal remaining strength") end
	end
end
