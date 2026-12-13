CREATE TABLE models (
  id TEXT PRIMARY KEY,
  slug TEXT NOT NULL UNIQUE DEFAULT (lower(hex(randomblob(12)))),
  name TEXT NOT NULL,
  description TEXT
) STRICT;

INSERT INTO models (id, name)
SELECT axis_model, axis_model FROM fights
UNION
SELECT allies_model, allies_model FROM fights;

CREATE INDEX fights_axis_model ON fights(axis_model);

CREATE INDEX fights_allies_model ON fights(allies_model);

CREATE TRIGGER register_fight_models AFTER INSERT ON fights BEGIN
  INSERT INTO models (id, name) VALUES (NEW.axis_model, NEW.axis_model), (NEW.allies_model, NEW.allies_model)
  ON CONFLICT(id) DO NOTHING;
END;

CREATE TRIGGER register_updated_fight_models AFTER UPDATE OF axis_model, allies_model ON fights BEGIN
  INSERT INTO models (id, name) VALUES (NEW.axis_model, NEW.axis_model), (NEW.allies_model, NEW.allies_model)
  ON CONFLICT(id) DO NOTHING;
END;
