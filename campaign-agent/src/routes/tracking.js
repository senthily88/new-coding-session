const { Router } = require("express");
const campaignService = require("../services/campaign");

const router = Router();

// 1x1 transparent GIF pixel
const PIXEL = Buffer.from(
  "R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7",
  "base64"
);

/**
 * GET /track/open/:emailId
 * Records an email open event via tracking pixel.
 */
router.get("/open/:emailId", (req, res) => {
  try {
    campaignService.recordOpen(req.params.emailId);
  } catch (_) {
    // Silently ignore — tracking should never break the user experience
  }
  res.set({
    "Content-Type": "image/gif",
    "Cache-Control": "no-store, no-cache, must-revalidate, proxy-revalidate",
    Pragma: "no-cache",
    Expires: "0",
  });
  res.end(PIXEL);
});

/**
 * GET /track/click/:emailId?url=...
 * Records a click event, then redirects to the actual URL.
 */
router.get("/click/:emailId", (req, res) => {
  const { url } = req.query;
  if (!url) return res.status(400).send("Missing url parameter");

  try {
    campaignService.recordClick(req.params.emailId);
  } catch (_) {
    // Silent
  }
  res.redirect(302, url);
});

module.exports = router;
