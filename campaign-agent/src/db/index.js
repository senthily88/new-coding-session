const initSqlJs = require("sql.js");
const path = require("path");
const fs = require("fs");
const config = require("../config");

const dbPath = path.resolve(config.db.path);
const dbDir = path.dirname(dbPath);
if (!fs.existsSync(dbDir)) fs.mkdirSync(dbDir, { recursive: true });

let _db = null;

/**
 * Wrapper around sql.js that provides a synchronous-looking API
 * compatible with better-sqlite3 patterns used throughout the app.
 */
class Database {
  constructor(sqliteDb) {
    this._db = sqliteDb;
  }

  exec(sql) {
    this._db.run(sql);
    this._save();
  }

  prepare(sql) {
    return new Statement(this._db, sql, this);
  }

  transaction(fn) {
    return (...args) => {
      this._db.run("BEGIN TRANSACTION");
      try {
        fn(...args);
        this._db.run("COMMIT");
        this._save();
      } catch (e) {
        this._db.run("ROLLBACK");
        throw e;
      }
    };
  }

  pragma(p) {
    try {
      this._db.run(`PRAGMA ${p}`);
    } catch (_) {}
  }

  _save() {
    const data = this._db.export();
    fs.writeFileSync(dbPath, Buffer.from(data));
  }
}

class Statement {
  constructor(sqliteDb, sql, wrapper) {
    this._db = sqliteDb;
    this._sql = sql;
    this._wrapper = wrapper;
  }

  run(...params) {
    this._db.run(this._sql, params);
    this._wrapper._save();
    return { changes: this._db.getRowsModified() };
  }

  get(...params) {
    const stmt = this._db.prepare(this._sql);
    stmt.bind(params);
    if (stmt.step()) {
      const row = stmt.getAsObject();
      stmt.free();
      return row;
    }
    stmt.free();
    return undefined;
  }

  all(...params) {
    const results = [];
    const stmt = this._db.prepare(this._sql);
    if (params.length > 0) stmt.bind(params);
    while (stmt.step()) {
      results.push(stmt.getAsObject());
    }
    stmt.free();
    return results;
  }
}

/** Initialize and return the database (call once at startup) */
async function initDb() {
  if (_db) return _db;

  const SQL = await initSqlJs();
  let sqliteDb;

  if (fs.existsSync(dbPath)) {
    const buffer = fs.readFileSync(dbPath);
    sqliteDb = new SQL.Database(buffer);
  } else {
    sqliteDb = new SQL.Database();
  }

  _db = new Database(sqliteDb);
  _db.pragma("journal_mode = WAL");
  _db.pragma("foreign_keys = ON");

  // Schema
  _db.exec(`
    CREATE TABLE IF NOT EXISTS templates (
      id          TEXT PRIMARY KEY,
      name        TEXT NOT NULL,
      subject     TEXT NOT NULL,
      body_html   TEXT NOT NULL,
      body_text   TEXT,
      variables   TEXT DEFAULT '[]',
      created_at  TEXT DEFAULT (datetime('now')),
      updated_at  TEXT DEFAULT (datetime('now'))
    );

    CREATE TABLE IF NOT EXISTS campaigns (
      id              TEXT PRIMARY KEY,
      name            TEXT NOT NULL,
      template_id     TEXT,
      status          TEXT DEFAULT 'draft',
      hubspot_list_id TEXT,
      scheduled_at    TEXT,
      started_at      TEXT,
      completed_at    TEXT,
      total_contacts  INTEGER DEFAULT 0,
      sent_count      INTEGER DEFAULT 0,
      failed_count    INTEGER DEFAULT 0,
      created_at      TEXT DEFAULT (datetime('now')),
      updated_at      TEXT DEFAULT (datetime('now'))
    );

    CREATE TABLE IF NOT EXISTS campaign_emails (
      id            TEXT PRIMARY KEY,
      campaign_id   TEXT,
      contact_email TEXT NOT NULL,
      contact_name  TEXT,
      contact_data  TEXT,
      status        TEXT DEFAULT 'pending',
      gmail_msg_id  TEXT,
      sent_at       TEXT,
      opened_at     TEXT,
      clicked_at    TEXT,
      error         TEXT
    );

    CREATE TABLE IF NOT EXISTS daily_stats (
      date        TEXT PRIMARY KEY,
      sent_count  INTEGER DEFAULT 0
    );
  `);

  // Indexes (CREATE INDEX IF NOT EXISTS is safe to run)
  try {
    _db.exec(`
      CREATE INDEX IF NOT EXISTS idx_campaign_emails_campaign ON campaign_emails(campaign_id);
      CREATE INDEX IF NOT EXISTS idx_campaign_emails_status ON campaign_emails(status);
      CREATE INDEX IF NOT EXISTS idx_campaigns_status ON campaigns(status);
    `);
  } catch (_) {}

  return _db;
}

/** Get the already-initialized database (throws if not yet initialized) */
function getDb() {
  if (!_db) throw new Error("Database not initialized. Call initDb() first.");
  return _db;
}

module.exports = { initDb, getDb };
