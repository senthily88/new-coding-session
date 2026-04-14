const express = require("express");
const cors = require("cors");
const morgan = require("morgan");
const config = require("./config");

const { initDb } = require("./db");

const app = express();

// ── Middleware ────────────────────────────────────────────────────
app.use(cors());
app.use(morgan("dev"));
app.use(express.json({ limit: "5mb" }));
app.use(express.urlencoded({ extended: true }));

// ── Routes ───────────────────────────────────────────────────────
app.use("/auth", require("./routes/auth"));
app.use("/track", require("./routes/tracking"));
app.use("/api/health", require("./routes/health"));
app.use("/api/templates", require("./routes/templates"));
app.use("/api/contacts", require("./routes/contacts"));
app.use("/api/campaigns", require("./routes/campaigns"));

// ── Root ─────────────────────────────────────────────────────────
app.get("/", (req, res) => {
  res.json({
    name: "Campaign Agent",
    version: "1.0.0",
    endpoints: {
      health: "GET  /api/health",
      auth: "GET  /auth/google",
      templates: {
        list: "GET    /api/templates",
        create: "POST   /api/templates",
        get: "GET    /api/templates/:id",
        update: "PUT    /api/templates/:id",
        delete: "DELETE /api/templates/:id",
        preview: "POST   /api/templates/:id/preview",
      },
      contacts: {
        list: "GET  /api/contacts",
        search: "GET  /api/contacts/search?q=...",
        lists: "GET  /api/contacts/lists",
        listContacts: "GET  /api/contacts/lists/:id",
      },
      campaigns: {
        list: "GET    /api/campaigns",
        create: "POST   /api/campaigns",
        get: "GET    /api/campaigns/:id",
        update: "PUT    /api/campaigns/:id",
        delete: "DELETE /api/campaigns/:id",
        loadContacts: "POST   /api/campaigns/:id/load-contacts",
        send: "POST   /api/campaigns/:id/send",
        schedule: "POST   /api/campaigns/:id/schedule",
        stats: "GET    /api/campaigns/:id/stats",
        emails: "GET    /api/campaigns/:id/emails",
      },
      tracking: {
        open: "GET  /track/open/:emailId",
        click: "GET  /track/click/:emailId?url=...",
      },
    },
  });
});

// ── Error handler ────────────────────────────────────────────────
app.use((err, req, res, _next) => {
  console.error("Unhandled error:", err);
  res.status(500).json({ error: "Internal server error", detail: err.message });
});

// ── Start server ─────────────────────────────────────────────────
(async () => {
  await initDb();

  app.listen(config.port, () => {
    console.log(`
╔═══════════════════════════════════════════════════╗
║           🚀  Campaign Agent Running              ║
║                                                   ║
║  Local:    http://localhost:${config.port}               ║
║  Env:      ${config.env.padEnd(37)}║
║                                                   ║
║  Endpoints:                                       ║
║    GET  /               API index                 ║
║    GET  /api/health     Service health check      ║
║    GET  /auth/google    Gmail OAuth2 flow          ║
║    *    /api/templates  Template CRUD              ║
║    *    /api/contacts   HubSpot contacts           ║
║    *    /api/campaigns  Campaign management         ║
║                                                   ║
╚═══════════════════════════════════════════════════╝
    `);

    // Start campaign scheduler
    const scheduler = require("./services/scheduler");
    scheduler.start();
  });
})();
