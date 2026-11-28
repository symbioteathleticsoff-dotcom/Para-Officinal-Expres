CREATE TABLE conversations (
  id TEXT PRIMARY KEY REFERENCES workspaces(token),
  owner TEXT NOT NULL REFERENCES workspaces(token),
  title TEXT NOT NULL,
  archived INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX conversations_owner ON conversations(owner, updated_at);
CREATE TABLE conversation_messages (
  conversation TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
  request TEXT NOT NULL,
  customer TEXT NOT NULL,
  assistant TEXT NOT NULL,
  event TEXT NOT NULL,
  seconds INTEGER,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(conversation, request)
);
