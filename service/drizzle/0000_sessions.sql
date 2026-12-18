CREATE TABLE login_windows (
  bucket TEXT PRIMARY KEY,
  attempts INTEGER NOT NULL,
  expires INTEGER NOT NULL
);
--> statement-breakpoint
CREATE TABLE file_sessions (
  owner TEXT PRIMARY KEY,
  expires INTEGER NOT NULL
);
--> statement-breakpoint
CREATE TABLE file_turns (
  id TEXT PRIMARY KEY,
  owner TEXT NOT NULL,
  stage INTEGER NOT NULL,
  proof TEXT,
  lease INTEGER NOT NULL,
  expires INTEGER NOT NULL
);
--> statement-breakpoint
CREATE INDEX file_turn_owner ON file_turns(owner, lease);
--> statement-breakpoint
CREATE INDEX file_turn_expiry ON file_turns(expires);
