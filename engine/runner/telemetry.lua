-- Appended after the executor in runner-generated maps. Observes only; never issues orders.
local telemetryLoaded, telemetryTick = WorldLoaded, Tick
local roster, squads, zones, previous = {}, {}, {}, {}

local function Event(kind, ...)
	local values = { "[ATL_EVENT]", tostring(DateTime.GameTime), kind, ... }
	print(table.concat(values, "\t"))
end

local function Changed(key, value)
	if previous[key] == value then return false end
	previous[key] = value
	return true
end

local function Sample()
	local current = {}
	for _, run in ipairs(Runs) do current[run.side] = 0 end
	for _, item in ipairs(roster) do
		if not item.actor.IsDead then
			current[item.side] = current[item.side] + item.points
		elseif Changed("unit:" .. item.id, true) then
			Event("unit_destroyed", item.side, item.id)
		end
	end
	for _, run in ipairs(Runs) do
		local value = current[run.side]
		if Changed("army:" .. run.side, value) then Event("army_value", run.side, value) end
	end
	for _, item in ipairs(squads) do
		local strength = math.floor(1000 * SquadStrength(item.squad) + 0.5)
		if Changed("squad:" .. item.side .. ":" .. item.squad.id, strength) then
			Event("squad_strength", item.side, item.squad.id, strength)
		end
	end
	for index, zone in ipairs(zones) do
		local control = "empty"
		for _, item in ipairs(roster) do
			if not item.actor.IsDead and Dist(item.actor.Location, zone.center) <= zone.radius then
				if control == "empty" then control = item.side
				elseif control ~= item.side then control = "contested"; break end
			end
		end
		if Changed("zone:" .. index, control) then Event("zone_control", zone.side, zone.id, zone.radius, control) end
	end
end

WorldLoaded = function()
	telemetryLoaded()
	for _, unit in ipairs(ATL_TELEMETRY_ROSTER) do
		unit.actor = Map.NamedActor(unit.id)
		roster[#roster + 1] = unit
	end
	local seen = {}
	for _, run in ipairs(Runs) do
		for _, squad in ipairs(run.squads) do
			squads[#squads + 1] = { side = run.side, squad = squad }
			for _, trigger in ipairs(squad.def.triggers or {}) do
				local area = trigger.when.area_taken
				if area ~= nil then
					local key = run.side .. ":" .. area.at .. ":" .. area.radius
					if not seen[key] then
						seen[key] = true
						zones[#zones + 1] = {side = run.side, id = area.at, center = Cell(run, area.at), radius = area.radius}
					end
				end
			end
		end
	end
	Sample()
end

Tick = function()
	telemetryTick()
	Sample()
end
