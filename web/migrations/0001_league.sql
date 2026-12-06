CREATE TABLE users (
  id TEXT PRIMARY KEY,
  handle TEXT NOT NULL UNIQUE,
  password TEXT NOT NULL,
  role TEXT NOT NULL DEFAULT 'viewer' CHECK (role IN ('viewer', 'admin'))
) STRICT;

CREATE TABLE sessions (
  token_hash TEXT PRIMARY KEY,
  user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  expires_at INTEGER NOT NULL
) STRICT;
CREATE INDEX sessions_expiry ON sessions(expires_at);

CREATE TABLE cards (
  number INTEGER PRIMARY KEY CHECK (number > 0),
  starts_at INTEGER NOT NULL UNIQUE,
  published INTEGER NOT NULL DEFAULT 0 CHECK (published IN (0, 1))
) STRICT;

CREATE TABLE fights (
  id TEXT PRIMARY KEY,
  card INTEGER NOT NULL REFERENCES cards(number),
  slot INTEGER NOT NULL CHECK (slot BETWEEN 0 AND 3),
  title TEXT NOT NULL,
  starts_at INTEGER NOT NULL,
  scenario TEXT NOT NULL CHECK (json_valid(scenario)),
  map_key TEXT,
  axis_model TEXT NOT NULL,
  allies_model TEXT NOT NULL CHECK (allies_model <> axis_model),
  weight_class TEXT NOT NULL CHECK (weight_class IN ('lightweight', 'frontier')),
  approved_at INTEGER,
  approved_by TEXT REFERENCES users(id),
  rescheduled_from TEXT UNIQUE REFERENCES fights(id),
  UNIQUE (card, slot)
) STRICT;
CREATE INDEX fights_schedule ON fights(starts_at);

CREATE TABLE plans (
  fight TEXT PRIMARY KEY REFERENCES fights(id),
  axis TEXT NOT NULL CHECK (json_valid(axis)),
  allies TEXT NOT NULL CHECK (json_valid(allies)),
  published_at INTEGER NOT NULL
) STRICT;

CREATE TABLE staged_results (
  fight TEXT PRIMARY KEY REFERENCES plans(fight),
  winner TEXT NOT NULL CHECK (winner IN ('axis', 'allies', 'draw')),
  axis_remaining REAL NOT NULL CHECK (axis_remaining BETWEEN 0 AND 100),
  allies_remaining REAL NOT NULL CHECK (allies_remaining BETWEEN 0 AND 100),
  duration_s INTEGER NOT NULL CHECK (duration_s > 0),
  replay_key TEXT NOT NULL,
  staged_at INTEGER NOT NULL
) STRICT;

CREATE TABLE bets (
  id TEXT PRIMARY KEY,
  fight TEXT NOT NULL REFERENCES fights(id),
  user_id TEXT NOT NULL REFERENCES users(id),
  side TEXT NOT NULL CHECK (side IN ('axis', 'allies')),
  stake INTEGER NOT NULL CHECK (stake BETWEEN 1 AND 10000),
  placed_at INTEGER NOT NULL,
  UNIQUE (fight, user_id)
) STRICT;

CREATE TABLE settlements (
  fight TEXT PRIMARY KEY REFERENCES fights(id),
  disposition TEXT NOT NULL CHECK (disposition IN ('result', 'postponed')),
  settled_at INTEGER NOT NULL
) STRICT;

CREATE TABLE ledger (
  entry_key TEXT PRIMARY KEY,
  user_id TEXT NOT NULL REFERENCES users(id),
  week INTEGER NOT NULL,
  kind TEXT NOT NULL CHECK (kind IN ('allowance', 'stake', 'payout', 'refund')),
  amount INTEGER NOT NULL,
  bet TEXT REFERENCES bets(id)
) STRICT;
CREATE INDEX ledger_account ON ledger(user_id, week);

CREATE UNIQUE INDEX one_weekly_allowance ON ledger(user_id, week) WHERE kind = 'allowance';

CREATE TABLE allowance_weeks (
  week INTEGER PRIMARY KEY,
  amount INTEGER NOT NULL CHECK (amount > 0)
) STRICT;

CREATE TRIGGER grant_allowances AFTER INSERT ON allowance_weeks BEGIN
  INSERT OR IGNORE INTO ledger (entry_key,user_id,week,kind,amount)
  SELECT 'allowance:' || id || ':' || NEW.week, id, NEW.week, 'allowance', NEW.amount FROM users;
END;

CREATE TABLE jobs (
  fight TEXT NOT NULL REFERENCES fights(id),
  phase TEXT NOT NULL CHECK (phase IN ('plans', 'battle')),
  queued_at INTEGER NOT NULL,
  claimed_at INTEGER,
  finished_at INTEGER,
  failed_at INTEGER,
  error TEXT,
  PRIMARY KEY (fight, phase)
) STRICT;

CREATE TABLE incidents (
  fight TEXT NOT NULL REFERENCES fights(id),
  code TEXT NOT NULL,
  opened_at INTEGER NOT NULL,
  alerted_at INTEGER,
  PRIMARY KEY (fight, code)
) STRICT;

CREATE TRIGGER bet_gate BEFORE INSERT ON bets BEGIN
  SELECT RAISE(ABORT, 'betting_closed')
  WHERE NOT EXISTS (
    SELECT 1 FROM fights f JOIN cards c ON c.number = f.card
    JOIN plans p ON p.fight = f.id
    WHERE f.id = NEW.fight AND c.published = 1 AND f.approved_at IS NOT NULL
      AND p.published_at <= NEW.placed_at AND NEW.placed_at < f.starts_at AND unixepoch() < f.starts_at
      AND NOT EXISTS (SELECT 1 FROM settlements s WHERE s.fight = f.id)
  );
  SELECT RAISE(ABORT, 'insufficient_tokens')
  WHERE NEW.stake > COALESCE((
    SELECT SUM(amount) FROM ledger WHERE user_id = NEW.user_id
      AND week = (NEW.placed_at + 259200) / 604800
  ), 0);
END;

CREATE TRIGGER record_stake AFTER INSERT ON bets BEGIN
  INSERT INTO ledger VALUES (
    'stake:' || NEW.id, NEW.user_id, (NEW.placed_at + 259200) / 604800,
    'stake', -NEW.stake, NEW.id
  );
END;

CREATE TRIGGER settlement_gate BEFORE INSERT ON settlements BEGIN
  SELECT RAISE(ABORT, 'result_unavailable')
  WHERE NEW.disposition = 'result' AND NOT EXISTS (
    SELECT 1 FROM staged_results r JOIN fights f ON f.id = r.fight
    WHERE r.fight = NEW.fight AND NEW.settled_at >= f.starts_at
      AND r.staged_at <= f.starts_at
  );
END;

CREATE TRIGGER distribute_pool AFTER INSERT ON settlements BEGIN
  INSERT INTO ledger (entry_key, user_id, week, kind, amount, bet)
  SELECT 'credit:' || b.id, b.user_id, (NEW.settled_at + 259200) / 604800,
    'refund', b.stake, b.id
  FROM bets b
  WHERE b.fight = NEW.fight AND (
    NEW.disposition = 'postponed' OR NOT EXISTS (
      SELECT 1 FROM staged_results r JOIN bets w ON w.fight = r.fight AND w.side = r.winner
      WHERE r.fight = NEW.fight
    )
  );

  -- Divide using integer arithmetic, then assign remaining tokens to the largest
  -- fractional shares. Break identical remainders by placement time and bet ID.
  INSERT INTO ledger (entry_key, user_id, week, kind, amount, bet)
  SELECT 'credit:' || id, user_id, (NEW.settled_at + 259200) / 604800,
    'payout', share + (remainder_rank <= pot - SUM(share) OVER ()), id
  FROM (
    SELECT id, user_id, pot, stake * pot / winning_pool AS share,
      ROW_NUMBER() OVER (ORDER BY stake * pot % winning_pool DESC, placed_at, id) AS remainder_rank
    FROM (
      SELECT b.*, SUM(b.stake) OVER () AS winning_pool,
        (SELECT SUM(stake) FROM bets WHERE fight = NEW.fight) AS pot
      FROM bets b JOIN staged_results r ON b.fight = r.fight AND b.side = r.winner
      WHERE b.fight = NEW.fight AND NEW.disposition = 'result'
    )
  );
END;

CREATE TABLE auth_attempts (
  client TEXT NOT NULL,
  window INTEGER NOT NULL,
  attempts INTEGER NOT NULL,
  PRIMARY KEY (client, window)
) STRICT;
