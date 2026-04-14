const { Router } = require("express");
const templateService = require("../services/templateEngine");

const router = Router();

/** GET /api/templates — list all templates */
router.get("/", (req, res) => {
  res.json(templateService.list());
});

/** GET /api/templates/:id — get one template */
router.get("/:id", (req, res) => {
  const t = templateService.getById(req.params.id);
  if (!t) return res.status(404).json({ error: "Template not found" });
  res.json(t);
});

/** POST /api/templates — create a template */
router.post("/", (req, res) => {
  const { name, subject, bodyHtml, bodyText } = req.body;
  if (!name || !subject || !bodyHtml) {
    return res.status(400).json({ error: "name, subject, and bodyHtml are required" });
  }
  const t = templateService.create({ name, subject, bodyHtml, bodyText });
  res.status(201).json(t);
});

/** PUT /api/templates/:id — update */
router.put("/:id", (req, res) => {
  const existing = templateService.getById(req.params.id);
  if (!existing) return res.status(404).json({ error: "Template not found" });
  const t = templateService.update(req.params.id, req.body);
  res.json(t);
});

/** DELETE /api/templates/:id */
router.delete("/:id", (req, res) => {
  templateService.delete(req.params.id);
  res.json({ deleted: true });
});

/** POST /api/templates/:id/preview — render with sample data */
router.post("/:id/preview", (req, res) => {
  try {
    const rendered = templateService.render(req.params.id, req.body);
    res.json(rendered);
  } catch (err) {
    res.status(400).json({ error: err.message });
  }
});

module.exports = router;
