const cron = require("node-cron");
const { getDb } = require("../db");
const campaignService = require("./campaign");

class Scheduler {
  constructor() {
    this.task = null;
  }

  /**
   * Start the scheduler — checks every minute for campaigns
   * whose scheduled_at has passed and whose status is 'scheduled'.
   */
  start() {
    console.log("⏰  Campaign scheduler started (checks every minute)");

    this.task = cron.schedule("* * * * *", async () => {
      try {
        const now = new Date().toISOString();
        const due = getDb()
          .prepare(
            "SELECT id FROM campaigns WHERE status = 'scheduled' AND scheduled_at <= ?"
          )
          .all(now);

        for (const { id } of due) {
          console.log(`🚀  Scheduler triggering campaign ${id}`);
          try {
            // Load contacts if not already loaded
            const emails = getDb()
              .prepare("SELECT COUNT(*) as count FROM campaign_emails WHERE campaign_id = ?")
              .get(id);
            if (emails.count === 0) {
              await campaignService.loadContacts(id);
            }
            const result = await campaignService.execute(id);
            console.log(`✅  Campaign ${id} batch done:`, result);
          } catch (err) {
            console.error(`❌  Campaign ${id} failed:`, err.message);
            getDb().prepare(
              "UPDATE campaigns SET status = 'failed', updated_at = datetime('now') WHERE id = ?"
            ).run(id);
          }
        }

        // Also resume paused campaigns (hit daily limit earlier)
        const paused = getDb()
          .prepare("SELECT id FROM campaigns WHERE status = 'paused'")
          .all();
        for (const { id } of paused) {
          try {
            const result = await campaignService.execute(id);
            console.log(`🔄  Resumed campaign ${id}:`, result);
          } catch (err) {
            console.error(`❌  Resume ${id} failed:`, err.message);
          }
        }
      } catch (err) {
        console.error("Scheduler error:", err);
      }
    });
  }

  stop() {
    if (this.task) this.task.stop();
  }
}

module.exports = new Scheduler();
