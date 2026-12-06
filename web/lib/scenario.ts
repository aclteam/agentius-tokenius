type Unit = { unit_id: string; count: number; start_zone: string };
type Army = { faction_id: string; units: Unit[] };
export type Scenario = {
  version: 1;
  id: string;
  map_id: string;
  time_limit_s: number;
  historical_context: string;
  armies: { axis: Army; allies: Army };
};

function object(value: unknown, keys: string[]) {
  if (!value || typeof value !== "object" || Array.isArray(value)) throw new Error("Expected a JSON object");
  const record = value as Record<string, unknown>;
  if (Object.keys(record).length !== keys.length || keys.some(key => !Object.hasOwn(record, key))) {
    throw new Error(`Expected fields ${keys.join(", ")}`);
  }
  return record;
}

function text(value: unknown) {
  if (typeof value !== "string" || !value.trim()) throw new Error("Scenario text is required");
  return value;
}

function count(value: unknown) {
  if (typeof value !== "number" || !Number.isSafeInteger(value) || value < 1) {
    throw new Error("Scenario counts must be positive integers");
  }
  return value;
}

function army(value: unknown): Army {
  const input = object(value, ["faction_id", "units"]);
  if (!Array.isArray(input.units) || !input.units.length) throw new Error("Each army needs units");
  return {
    faction_id: text(input.faction_id),
    units: input.units.map(value => {
      const group = object(value, ["unit_id", "count", "start_zone"]);
      return { unit_id: text(group.unit_id), count: count(group.count), start_zone: text(group.start_zone) };
    }),
  };
}

export function parseScenario(value: unknown): Scenario {
  const input = object(value, ["version", "id", "map_id", "time_limit_s", "historical_context", "armies"]);
  if (input.version !== 1) throw new Error("Expected scenario version 1");
  const armies = object(input.armies, ["axis", "allies"]);
  return {
    version: 1, id: text(input.id), map_id: text(input.map_id),
    time_limit_s: count(input.time_limit_s), historical_context: text(input.historical_context),
    armies: { axis: army(armies.axis), allies: army(armies.allies) },
  };
}
