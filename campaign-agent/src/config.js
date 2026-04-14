require("dotenv").config();

module.exports = {
  port: parseInt(process.env.PORT, 10) || 3000,
  env: process.env.NODE_ENV || "development",

  gmail: {
    clientId: process.env.GMAIL_CLIENT_ID,
    clientSecret: process.env.GMAIL_CLIENT_SECRET,
    redirectUri: process.env.GMAIL_REDIRECT_URI || "http://localhost:3000/auth/google/callback",
    refreshToken: process.env.GMAIL_REFRESH_TOKEN,
    accessToken: process.env.GMAIL_ACCESS_TOKEN,
    senderEmail: process.env.GMAIL_SENDER_EMAIL,
    senderName: process.env.GMAIL_SENDER_NAME || "Campaign Agent",
  },

  hubspot: {
    accessToken: process.env.HUBSPOT_ACCESS_TOKEN,
  },

  campaign: {
    batchSize: parseInt(process.env.BATCH_SIZE, 10) || 50,
    sendDelayMs: parseInt(process.env.SEND_DELAY_MS, 10) || 1000,
    dailySendLimit: parseInt(process.env.DAILY_SEND_LIMIT, 10) || 400,
  },

  tracking: {
    baseUrl: process.env.TRACKING_BASE_URL || "http://localhost:3000",
  },

  db: {
    path: process.env.DB_PATH || "./data/campaign.db",
  },
};
