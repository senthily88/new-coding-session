const { Router } = require("express");
const hubspot = require("../services/hubspot");

const router = Router();

/** GET /api/contacts — list contacts from HubSpot */
router.get("/", async (req, res) => {
  try {
    const limit = req.query.limit ? parseInt(req.query.limit, 10) : undefined;
    const contacts = await hubspot.getContacts({ limit });
    res.json({ count: contacts.length, contacts });
  } catch (err) {
    res.status(500).json({ error: "Failed to fetch contacts", detail: err.message });
  }
});

/** GET /api/contacts/search?q=... — search contacts */
router.get("/search", async (req, res) => {
  try {
    const contacts = await hubspot.searchContacts(req.query.q || "", req.query.limit || 50);
    res.json({ count: contacts.length, contacts });
  } catch (err) {
    res.status(500).json({ error: "Search failed", detail: err.message });
  }
});

/** GET /api/contacts/lists — list HubSpot lists */
router.get("/lists", async (req, res) => {
  try {
    const lists = await hubspot.getLists();
    res.json(lists);
  } catch (err) {
    res.status(500).json({ error: "Failed to fetch lists", detail: err.message });
  }
});

/** GET /api/contacts/lists/:id — get contacts from a specific list */
router.get("/lists/:id", async (req, res) => {
  try {
    const contacts = await hubspot.getContactsByList(req.params.id);
    res.json({ count: contacts.length, contacts });
  } catch (err) {
    res.status(500).json({ error: "Failed to fetch list contacts", detail: err.message });
  }
});

module.exports = router;
