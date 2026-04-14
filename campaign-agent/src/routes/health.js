const { Router } = require("express");
const gmail = require("../services/gmail");
const hubspot = require("../services/hubspot");

const router = Router();

/** GET /api/health — check service connectivity */
router.get("/", async (req, res) => {
  const status = { gmail: "unchecked", hubspot: "unchecked" };

  try {
    const g = await gmail.verify();
    status.gmail = { ok: true, email: g.email };
  } catch (err) {
    status.gmail = { ok: false, error: err.message };
  }

  try {
    const h = await hubspot.verify();
    status.hubspot = { ok: true, ...h };
  } catch (err) {
    status.hubspot = { ok: false, error: err.message };
  }

  const allOk = status.gmail.ok && status.hubspot.ok;
  res.status(allOk ? 200 : 503).json(status);
});

module.exports = router;
