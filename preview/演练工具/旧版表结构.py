# 从正式版四个 Python 源文件的 SCHEMA 常量直接提取。
PRIVATE="""
CREATE TABLE IF NOT EXISTS question(id TEXT NOT NULL, version INTEGER NOT NULL, data TEXT NOT NULL, PRIMARY KEY(id,version));
CREATE TABLE IF NOT EXISTS attempt(id TEXT PRIMARY KEY, mode TEXT NOT NULL, course TEXT NOT NULL, started INTEGER NOT NULL, deadline INTEGER, snapshot TEXT NOT NULL, submission TEXT, result TEXT);
CREATE TABLE IF NOT EXISTS batch(id TEXT PRIMARY KEY, digest TEXT NOT NULL, receipt TEXT NOT NULL);

CREATE TABLE IF NOT EXISTS review_card(question_id TEXT NOT NULL, version INTEGER NOT NULL, card_json TEXT NOT NULL, due_at INTEGER NOT NULL, last_rated_at INTEGER NOT NULL, PRIMARY KEY(question_id,version), FOREIGN KEY(question_id,version) REFERENCES question(id,version));
CREATE TABLE IF NOT EXISTS review_event(attempt_id TEXT NOT NULL, question_id TEXT NOT NULL, version INTEGER NOT NULL, rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 4), rated_at INTEGER NOT NULL, due_at INTEGER NOT NULL, log_json TEXT NOT NULL, PRIMARY KEY(attempt_id,question_id,version), FOREIGN KEY(attempt_id) REFERENCES attempt(id), FOREIGN KEY(question_id,version) REFERENCES question(id,version));
CREATE INDEX IF NOT EXISTS review_due_idx ON review_card(due_at);

CREATE TABLE IF NOT EXISTS offline_pack(id TEXT PRIMARY KEY, created INTEGER NOT NULL, course TEXT NOT NULL, chapter TEXT NOT NULL, snapshot TEXT NOT NULL, answer_digest TEXT, receipt TEXT);
"""
MASTER=PRIVATE+"""CREATE TABLE IF NOT EXISTS local_account(singleton INTEGER PRIMARY KEY CHECK(singleton=1),username TEXT NOT NULL,salt BLOB NOT NULL,verifier BLOB NOT NULL,iterations INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS account(id TEXT PRIMARY KEY,username TEXT COLLATE NOCASE UNIQUE NOT NULL,salt BLOB NOT NULL,verifier BLOB NOT NULL,iterations INTEGER NOT NULL,role TEXT NOT NULL CHECK(role IN ('admin','learner')),created INTEGER NOT NULL);
CREATE UNIQUE INDEX IF NOT EXISTS one_admin ON account(role) WHERE role='admin';
CREATE TABLE IF NOT EXISTS invitation(digest BLOB PRIMARY KEY,expires INTEGER NOT NULL,created_by TEXT NOT NULL REFERENCES account(id),used_by TEXT REFERENCES account(id));"""
