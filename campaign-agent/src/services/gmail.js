const { google } = require("googleapis");
const config = require("../config");

class GmailService {
  constructor() {
    this.oauth2Client = new google.auth.OAuth2(
      config.gmail.clientId,
      config.gmail.clientSecret,
      config.gmail.redirectUri
    );

    if (config.gmail.refreshToken) {
      this.oauth2Client.setCredentials({
        refresh_token: config.gmail.refreshToken,
        access_token: config.gmail.accessToken || undefined,
      });
    }

    this.gmail = google.gmail({ version: "v1", auth: this.oauth2Client });
  }

  /** Generate an OAuth2 consent URL */
  getAuthUrl() {
    return this.oauth2Client.generateAuthUrl({
      access_type: "offline",
      prompt: "consent",
      scope: ["https://www.googleapis.com/auth/gmail.send"],
    });
  }

  /** Exchange authorization code for tokens */
  async handleCallback(code) {
    const { tokens } = await this.oauth2Client.getToken(code);
    this.oauth2Client.setCredentials(tokens);
    return tokens;
  }

  /**
   * Send a single email via Gmail API.
   * @param {Object} opts
   * @param {string} opts.to       - Recipient email
   * @param {string} opts.subject  - Email subject
   * @param {string} opts.html     - HTML body
   * @param {string} [opts.text]   - Plain-text body
   * @param {Object} [opts.headers] - Extra headers (e.g. tracking)
   * @returns {{ messageId: string }}
   */
  async sendEmail({ to, subject, html, text, headers = {} }) {
    const boundary = "campaign_agent_boundary";
    const senderLine = config.gmail.senderName
      ? `${config.gmail.senderName} <${config.gmail.senderEmail}>`
      : config.gmail.senderEmail;

    const extraHeaders = Object.entries(headers)
      .map(([k, v]) => `${k}: ${v}`)
      .join("\r\n");

    const rawParts = [
      `From: ${senderLine}`,
      `To: ${to}`,
      `Subject: ${subject}`,
      `MIME-Version: 1.0`,
      extraHeaders,
      `Content-Type: multipart/alternative; boundary="${boundary}"`,
      "",
      `--${boundary}`,
      `Content-Type: text/plain; charset="UTF-8"`,
      "",
      text || stripHtml(html),
      "",
      `--${boundary}`,
      `Content-Type: text/html; charset="UTF-8"`,
      "",
      html,
      "",
      `--${boundary}--`,
    ]
      .filter(Boolean)
      .join("\r\n");

    const encodedMessage = Buffer.from(rawParts)
      .toString("base64")
      .replace(/\+/g, "-")
      .replace(/\//g, "_")
      .replace(/=+$/, "");

    const res = await this.gmail.users.messages.send({
      userId: "me",
      requestBody: { raw: encodedMessage },
    });

    return { messageId: res.data.id };
  }

  /** Verify credentials work */
  async verify() {
    const profile = await this.gmail.users.getProfile({ userId: "me" });
    return { email: profile.data.emailAddress, threadsTotal: profile.data.threadsTotal };
  }
}

/** Naive HTML-to-text stripping */
function stripHtml(html) {
  return html
    .replace(/<br\s*\/?>/gi, "\n")
    .replace(/<\/p>/gi, "\n\n")
    .replace(/<[^>]+>/g, "")
    .replace(/&nbsp;/g, " ")
    .replace(/&amp;/g, "&")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .trim();
}

module.exports = new GmailService();
