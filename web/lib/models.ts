export type ModelIdentity = { id: string; slug: string; name: string };
export type Matchup = {
  axis_model: string;
  axis_slug: string;
  axis_name: string;
  allies_model: string;
  allies_slug: string;
  allies_name: string;
};

// These projections share the fight alias used by the public and admin queries.
export const fightModelColumns = "axis.slug AS axis_slug, axis.name AS axis_name, allies.slug AS allies_slug, allies.name AS allies_name";
export const fightModelJoins = "JOIN models axis ON axis.id = f.axis_model JOIN models allies ON allies.id = f.allies_model";

export function matchupModels(fight: Matchup) {
  return {
    axis: { id: fight.axis_model, slug: fight.axis_slug, name: fight.axis_name },
    allies: { id: fight.allies_model, slug: fight.allies_slug, name: fight.allies_name },
  };
}

export function modelHref(model: Pick<ModelIdentity, "slug">) {
  return `/models/${encodeURIComponent(model.slug)}`;
}
