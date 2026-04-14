const { Router } = require("express");
const gmail = require("../services/gmail");

const router = Router();

/**
 * GET /auth/google
 * Redirects the user to Google consent screen.
 */
router.get("/google", (req, res) => {
  res.redirect(gmail.getAuthUrl());
});

/**
 * GET /auth/google/callback
 * Handles OAuth2 callback, stores tokens.
 */
router.get("/google/callback", async (req, res) => {
  const { code } = req.query;
  if (!code) return res.status(400).json({ error: "Missing authorization code" });

  try {
    const tokens = await gmail.handleCallback(code);
    res.json({
      message: "Authentication successful! Add these to your .env file:",
      GMAIL_REFRESH_TOKEN: tokens.refresh_token || "(reuse existing)",
      GMAIL_ACCESS_TOKEN: tokens.access_token,
    });
  } catch (err) {
    res.status(500).json({ error: "Token exchange failed", detail: err.message });
  }
});

module.exports = router;
