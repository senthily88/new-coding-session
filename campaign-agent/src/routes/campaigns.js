const { Router } = require("express");
const campaignService = require("../services/campaign");

const router = Router();

/** GET /api/campaigns — list all campaigns */
router.get("/", (req, res) => {
  const campaigns = campaignService.list(req.query.status);
  res.json(campaigns);
});

/** GET /api/campaigns/:id — get one campaign */
router.get("/:id", (req, res) => {
  const c = campaignService.getById(req.params.id);
  if (!c) return res.status(404).json({ error: "Campaign not found" });
  res.json(c);
});

/** POST /api/campaigns — create a campaign */
router.post("/", (req, res) => {
  const { name, templateId, hubspotListId, scheduledAt } = req.body;
  if (!name || !templateId) {
    return res.status(400).json({ error: "name and templateId are required" });
  }
  const c = campaignService.create({ name, templateId, hubspotListId, scheduledAt });
  res.status(201).json(c);
});

/** PUT /api/campaigns/:id — update */
router.put("/:id", (req, res) => {
  const c = campaignService.update(req.params.id, req.body);
  if (!c) return res.status(404).json({ error: "Campaign not found" });
  res.json(c);
});

/** DELETE /api/campaigns/:id */
router.delete("/:id", (req, res) => {
  campaignService.delete(req.params.id);
  res.json({ deleted: true });
});

/** POST /api/campaigns/:id/load-contacts — pull contacts from HubSpot */
router.post("/:id/load-contacts", async (req, res) => {
  try {
    const result = await campaignService.loadContacts(req.params.id);
    res.json(result);
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

/** POST /api/campaigns/:id/send — execute the campaign (send emails) */
router.post("/:id/send", async (req, res) => {
  try {
    const result = await campaignService.execute(req.params.id);
    res.json(result);
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

/** POST /api/campaigns/:id/schedule — schedule for later */
router.post("/:id/schedule", (req, res) => {
  const { scheduledAt } = req.body;
  if (!scheduledAt) return res.status(400).json({ error: "scheduledAt is required (ISO 8601)" });
  const c = campaignService.update(req.params.id, { scheduledAt, status: "scheduled" });
  res.json({ message: "Campaign scheduled", campaign: c });
});

/** GET /api/campaigns/:id/stats — campaign analytics */
router.get("/:id/stats", (req, res) => {
  const stats = campaignService.getStats(req.params.id);
  if (!stats) return res.status(404).json({ error: "Campaign not found" });
  res.json(stats);
});

/** GET /api/campaigns/:id/emails — list all recipient emails */
router.get("/:id/emails", (req, res) => {
  const emails = campaignService.getEmails(req.params.id, req.query.status);
  res.json({ count: emails.length, emails });
});

module.exports = router;
