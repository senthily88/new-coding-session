const Handlebars = require("handlebars");
const { getDb } = require("../db");
const { v4: uuid } = require("uuid");

// ── Handlebars helpers ──────────────────────────────────────────
Handlebars.registerHelper("uppercase", (s) => (s || "").toUpperCase());
Handlebars.registerHelper("lowercase", (s) => (s || "").toLowerCase());
Handlebars.registerHelper("fallback", (val, fb) => val || fb);

class TemplateService {
  /** Create a new template */
  create({ name, subject, bodyHtml, bodyText }) {
    const id = uuid();
    const variables = extractVariables(bodyHtml + " " + subject);
    getDb().prepare(
      `INSERT INTO templates (id, name, subject, body_html, body_text, variables)
       VALUES (?, ?, ?, ?, ?, ?)`
    ).run(id, name, subject, bodyHtml, bodyText || "", JSON.stringify(variables));
    return this.getById(id);
  }

  /** Get template by ID */
  getById(id) {
    const row = getDb().prepare("SELECT * FROM templates WHERE id = ?").get(id);
    if (!row) return null;
    return { ...row, variables: JSON.parse(row.variables || "[]") };
  }

  /** List all templates */
  list() {
    return db
      .prepare("SELECT * FROM templates ORDER BY updated_at DESC")
      .all()
      .map((r) => ({ ...r, variables: JSON.parse(r.variables || "[]") }));
  }

  /** Update a template */
  update(id, { name, subject, bodyHtml, bodyText }) {
    const sets = [];
    const params = [];

    if (name !== undefined) { sets.push("name = ?"); params.push(name); }
    if (subject !== undefined) { sets.push("subject = ?"); params.push(subject); }
    if (bodyHtml !== undefined) {
      sets.push("body_html = ?");
      params.push(bodyHtml);
      const vars = extractVariables(bodyHtml + " " + (subject || ""));
      sets.push("variables = ?");
      params.push(JSON.stringify(vars));
    }
    if (bodyText !== undefined) { sets.push("body_text = ?"); params.push(bodyText); }

    sets.push("updated_at = datetime('now')");
    params.push(id);

    getDb().prepare(`UPDATE templates SET ${sets.join(", ")} WHERE id = ?`).run(...params);
    return this.getById(id);
  }

  /** Delete a template */
  delete(id) {
    return getDb().prepare("DELETE FROM templates WHERE id = ?").run(id);
  }

  /**
   * Render a template with data.
   * @param {string} templateId
   * @param {Object} data - e.g. { firstName, lastName, company, email, ... }
   * @returns {{ subject: string, html: string, text: string }}
   */
  render(templateId, data) {
    const tmpl = this.getById(templateId);
    if (!tmpl) throw new Error(`Template not found: ${templateId}`);

    const subjectFn = Handlebars.compile(tmpl.subject);
    const htmlFn = Handlebars.compile(tmpl.body_html);

    return {
      subject: subjectFn(data),
      html: htmlFn(data),
      text: tmpl.body_text ? Handlebars.compile(tmpl.body_text)(data) : "",
    };
  }
}

/** Extract {{variable}} names from template string */
function extractVariables(str) {
  const matches = str.match(/\{\{([^}]+)\}\}/g) || [];
  const vars = new Set();
  for (const m of matches) {
    const name = m.replace(/\{\{|\}\}/g, "").trim().split(" ")[0];
    if (!name.startsWith("#") && !name.startsWith("/") && !name.startsWith("!")) {
      vars.add(name);
    }
  }
  return [...vars];
}

module.exports = new TemplateService();
