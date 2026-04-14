/**
 * Interactive script to obtain Gmail OAuth2 refresh token.
 * Run with:  npm run auth
 *
 * It starts a temporary server, opens the consent screen in your browser,
 * and prints the tokens to paste into your .env file.
 */
const http = require("http");
const { URL } = require("url");
require("dotenv").config();

const { google } = require("googleapis");

const CLIENT_ID = process.env.GMAIL_CLIENT_ID;
const CLIENT_SECRET = process.env.GMAIL_CLIENT_SECRET;
const REDIRECT_URI = process.env.GMAIL_REDIRECT_URI || "http://localhost:3000/auth/google/callback";

if (!CLIENT_ID || !CLIENT_SECRET) {
  console.error("❌  Set GMAIL_CLIENT_ID and GMAIL_CLIENT_SECRET in .env first.");
  process.exit(1);
}

const oauth2Client = new google.auth.OAuth2(CLIENT_ID, CLIENT_SECRET, REDIRECT_URI);

const authUrl = oauth2Client.generateAuthUrl({
  access_type: "offline",
  prompt: "consent",
  scope: ["https://www.googleapis.com/auth/gmail.send"],
});

// Parse port from redirect URI
const redirectPort = new URL(REDIRECT_URI).port || 3000;

const server = http.createServer(async (req, res) => {
  const url = new URL(req.url, `http://localhost:${redirectPort}`);
  if (!url.pathname.startsWith("/auth/google/callback")) return;

  const code = url.searchParams.get("code");
  if (!code) {
    res.writeHead(400);
    res.end("Missing code parameter.");
    return;
  }

  try {
    const { tokens } = await oauth2Client.getToken(code);
    res.writeHead(200, { "Content-Type": "text/html" });
    res.end(`
      <h2>✅ Authentication successful!</h2>
      <p>Copy these values into your <code>.env</code> file:</p>
      <pre>
GMAIL_REFRESH_TOKEN=${tokens.refresh_token || "(not returned — reuse existing)"}
GMAIL_ACCESS_TOKEN=${tokens.access_token}
      </pre>
      <p>You can close this tab now.</p>
    `);

    console.log("\n✅  Tokens received!\n");
    console.log(`GMAIL_REFRESH_TOKEN=${tokens.refresh_token || ""}`);
    console.log(`GMAIL_ACCESS_TOKEN=${tokens.access_token}\n`);
    console.log("Paste these into your .env file, then start the server with: npm start\n");

    setTimeout(() => process.exit(0), 1000);
  } catch (err) {
    res.writeHead(500);
    res.end("Token exchange failed: " + err.message);
    console.error(err);
  }
});

server.listen(redirectPort, () => {
  console.log(`\n🔑  Gmail OAuth2 Setup\n`);
  console.log(`Open this URL in your browser:\n\n  ${authUrl}\n`);
  console.log(`Waiting for callback on port ${redirectPort}...\n`);

  // Try to auto-open
  import("open").then((m) => m.default(authUrl)).catch(() => {});
});
