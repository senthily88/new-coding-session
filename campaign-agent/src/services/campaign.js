const { getDb } = require("../db");
const { v4: uuid } = require("uuid");
const config = require("../config");
const gmail = require("./gmail");
const hubspot = require("./hubspot");
const templateEngine = require("./templateEngine");

class CampaignService {
  // ── CRUD ────────────────────────────────────────────────────────

  create({ name, templateId, hubspotListId, scheduledAt }) {
    const id = uuid();
    getDb().prepare(
      `INSERT INTO campaigns (id, name, template_id, hubspot_list_id, scheduled_at)
       VALUES (?, ?, ?, ?, ?)`
    ).run(id, name, templateId, hubspotListId || null, scheduledAt || null);
    return this.getById(id);
  }

  getById(id) {
    return getDb().prepare("SELECT * FROM campaigns WHERE id = ?").get(id);
  }

  list(status) {
    if (status) {
      return getDb().prepare("SELECT * FROM campaigns WHERE status = ? ORDER BY created_at DESC").all(status);
    }
    return getDb().prepare("SELECT * FROM campaigns ORDER BY created_at DESC").all();
  }

  update(id, fields) {
    const allowed = ["name", "template_id", "hubspot_list_id", "scheduled_at", "status"];
    const sets = [];
    const params = [];
    for (const [k, v] of Object.entries(fields)) {
      const col = k.replace(/([A-Z])/g, "_$1").toLowerCase(); // camelCase -> snake_case
      if (allowed.includes(col)) {
        sets.push(`${col} = ?`);
        params.push(v);
      }
    }
    if (sets.length === 0) return this.getById(id);
    sets.push("updated_at = datetime('now')");
    params.push(id);
    getDb().prepare(`UPDATE campaigns SET ${sets.join(", ")} WHERE id = ?`).run(...params);
    return this.getById(id);
  }

  delete(id) {
    return getDb().prepare("DELETE FROM campaigns WHERE id = ?").run(id);
  }

  // ── Send logic ──────────────────────────────────────────────────

  /**
   * Load contacts from HubSpot into campaign_emails table.
   */
  async loadContacts(campaignId) {
    const campaign = this.getById(campaignId);
    if (!campaign) throw new Error("Campaign not found");

    let contacts;
    if (campaign.hubspot_list_id) {
      contacts = await hubspot.getContactsByList(campaign.hubspot_list_id);
    } else {
      contacts = await hubspot.getContacts();
    }

    // Filter out contacts without email
    contacts = contacts.filter((c) => c.email);

    const insert = getDb().prepare(
      `INSERT OR IGNORE INTO campaign_emails (id, campaign_id, contact_email, contact_name, contact_data)
       VALUES (?, ?, ?, ?, ?)`
    );

    const tx = getDb().transaction((rows) => {
      for (const c of rows) {
        insert.run(
          uuid(),
          campaignId,
          c.email,
          `${c.firstName} ${c.lastName}`.trim(),
          JSON.stringify(c)
        );
      }
    });
    tx(contacts);

    getDb().prepare(
      "UPDATE campaigns SET total_contacts = ?, status = 'ready', updated_at = datetime('now') WHERE id = ?"
    ).run(contacts.length, campaignId);

    return { loaded: contacts.length };
  }

  /**
   * Execute the campaign — send all pending emails.
   */
  async execute(campaignId) {
    const campaign = this.getById(campaignId);
    if (!campaign) throw new Error("Campaign not found");
    if (!campaign.template_id) throw new Error("Campaign has no template");

    // Check daily limit
    const today = new Date().toISOString().slice(0, 10);
    const dailyRow = getDb().prepare("SELECT sent_count FROM daily_stats WHERE date = ?").get(today);
    let dailySent = dailyRow ? dailyRow.sent_count : 0;

    // Mark as sending
    getDb().prepare(
      "UPDATE campaigns SET status = 'sending', started_at = datetime('now'), updated_at = datetime('now') WHERE id = ?"
    ).run(campaignId);

    const pending = getDb()
      .prepare(
        "SELECT * FROM campaign_emails WHERE campaign_id = ? AND status = 'pending' LIMIT ?"
      )
      .all(campaignId, config.campaign.batchSize);

    let sentCount = 0;
    let failedCount = 0;

    for (const email of pending) {
      // Daily limit check
      if (dailySent >= config.campaign.dailySendLimit) {
        getDb().prepare(
          "UPDATE campaigns SET status = 'paused', updated_at = datetime('now') WHERE id = ?"
        ).run(campaignId);
        break;
      }

      try {
        const contactData = JSON.parse(email.contact_data || "{}");
        const rendered = templateEngine.render(campaign.template_id, {
          ...contactData,
          email: email.contact_email,
          name: email.contact_name,
          trackingPixel: `${config.tracking.baseUrl}/track/open/${email.id}`,
        });

        // Wrap HTML with tracking pixel
        const htmlWithTracking =
          rendered.html +
          `<img src="${config.tracking.baseUrl}/track/open/${email.id}" width="1" height="1" style="display:none" />`;

        const result = await gmail.sendEmail({
          to: email.contact_email,
          subject: rendered.subject,
          html: htmlWithTracking,
          text: rendered.text,
          headers: { "X-Campaign-Id": campaignId, "X-Email-Id": email.id },
        });

        getDb().prepare(
          "UPDATE campaign_emails SET status = 'sent', gmail_msg_id = ?, sent_at = datetime('now') WHERE id = ?"
        ).run(result.messageId, email.id);

        sentCount++;
        dailySent++;
      } catch (err) {
        getDb().prepare(
          "UPDATE campaign_emails SET status = 'failed', error = ? WHERE id = ?"
        ).run(err.message, email.id);
        failedCount++;
      }

      // Throttle
      if (config.campaign.sendDelayMs > 0) {
        await sleep(config.campaign.sendDelayMs);
      }
    }

    // Update daily stats
    getDb().prepare(
      `INSERT INTO daily_stats (date, sent_count) VALUES (?, ?)
       ON CONFLICT(date) DO UPDATE SET sent_count = ?`
    ).run(today, dailySent, dailySent);

    // Update campaign counts
    const totals = getDb()
      .prepare(
        `SELECT
           SUM(CASE WHEN status = 'sent' THEN 1 ELSE 0 END) as sent,
           SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) as failed,
           SUM(CASE WHEN status = 'pending' THEN 1 ELSE 0 END) as pending
         FROM campaign_emails WHERE campaign_id = ?`
      )
      .get(campaignId);

    const newStatus = totals.pending === 0 ? "completed" : "paused";
    getDb().prepare(
      `UPDATE campaigns SET
         sent_count = ?, failed_count = ?, status = ?,
         completed_at = CASE WHEN ? = 'completed' THEN datetime('now') ELSE completed_at END,
         updated_at = datetime('now')
       WHERE id = ?`
    ).run(totals.sent, totals.failed, newStatus, newStatus, campaignId);

    return { sent: sentCount, failed: failedCount, remaining: totals.pending };
  }

  // ── Analytics ──────────────────────────────────────────────────

  getStats(campaignId) {
    const campaign = this.getById(campaignId);
    if (!campaign) return null;

    const stats = getDb()
      .prepare(
        `SELECT
           COUNT(*) as total,
           SUM(CASE WHEN status = 'sent' THEN 1 ELSE 0 END) as sent,
           SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) as failed,
           SUM(CASE WHEN status = 'pending' THEN 1 ELSE 0 END) as pending,
           SUM(CASE WHEN opened_at IS NOT NULL THEN 1 ELSE 0 END) as opened,
           SUM(CASE WHEN clicked_at IS NOT NULL THEN 1 ELSE 0 END) as clicked
         FROM campaign_emails WHERE campaign_id = ?`
      )
      .get(campaignId);

    return {
      campaign,
      stats: {
        ...stats,
        openRate: stats.sent > 0 ? ((stats.opened / stats.sent) * 100).toFixed(1) + "%" : "0%",
        clickRate: stats.sent > 0 ? ((stats.clicked / stats.sent) * 100).toFixed(1) + "%" : "0%",
      },
    };
  }

  /** Get per-email delivery details */
  getEmails(campaignId, status) {
    if (status) {
      return getDb()
        .prepare("SELECT * FROM campaign_emails WHERE campaign_id = ? AND status = ?")
        .all(campaignId, status);
    }
    return getDb()
      .prepare("SELECT * FROM campaign_emails WHERE campaign_id = ?")
      .all(campaignId);
  }

  /** Record an open event */
  recordOpen(emailId) {
    getDb().prepare(
      "UPDATE campaign_emails SET opened_at = COALESCE(opened_at, datetime('now')) WHERE id = ?"
    ).run(emailId);
  }

  /** Record a click event */
  recordClick(emailId) {
    getDb().prepare(
      "UPDATE campaign_emails SET clicked_at = COALESCE(clicked_at, datetime('now')) WHERE id = ?"
    ).run(emailId);
  }
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

module.exports = new CampaignService();
