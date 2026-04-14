const hubspot = require("@hubspot/api-client");
const config = require("../config");

class HubSpotService {
  constructor() {
    this.client = new hubspot.Client({
      accessToken: config.hubspot.accessToken,
    });
  }

  /**
   * Fetch all contacts, with pagination.
   * @param {Object} [opts]
   * @param {number} [opts.limit] - Max contacts to return (default: all)
   * @param {string[]} [opts.properties] - Contact properties to fetch
   * @returns {Array<{ id, email, firstName, lastName, company, properties }>}
   */
  async getContacts({ limit, properties } = {}) {
    const props = properties || [
      "email",
      "firstname",
      "lastname",
      "company",
      "jobtitle",
      "phone",
    ];
    const contacts = [];
    let after;

    do {
      const page = await this.client.crm.contacts.basicApi.getPage(
        Math.min(limit ? limit - contacts.length : 100, 100),
        after,
        props
      );

      for (const c of page.results) {
        contacts.push({
          id: c.id,
          email: c.properties.email,
          firstName: c.properties.firstname || "",
          lastName: c.properties.lastname || "",
          company: c.properties.company || "",
          jobTitle: c.properties.jobtitle || "",
          phone: c.properties.phone || "",
          properties: c.properties,
        });
      }

      after = page.paging?.next?.after;
    } while (after && (!limit || contacts.length < limit));

    return contacts;
  }

  /**
   * Fetch contacts from a specific HubSpot list (static or dynamic).
   * Uses the Lists v3 API.
   * @param {string} listId
   * @returns {Array<{ id, email, firstName, lastName, company, properties }>}
   */
  async getContactsByList(listId) {
    // Get contact IDs from list membership
    const membershipsResponse =
      await this.client.crm.lists.membershipsApi.getPage(listId, undefined, undefined, 100);

    const contactIds = membershipsResponse.results || [];
    if (contactIds.length === 0) return [];

    // Batch read those contacts
    const batchResponse = await this.client.crm.contacts.batchApi.read({
      inputs: contactIds.map((id) => ({ id: String(id) })),
      properties: ["email", "firstname", "lastname", "company", "jobtitle", "phone"],
    });

    return batchResponse.results.map((c) => ({
      id: c.id,
      email: c.properties.email,
      firstName: c.properties.firstname || "",
      lastName: c.properties.lastname || "",
      company: c.properties.company || "",
      jobTitle: c.properties.jobtitle || "",
      phone: c.properties.phone || "",
      properties: c.properties,
    }));
  }

  /**
   * Search contacts by query string.
   */
  async searchContacts(query, limit = 50) {
    const res = await this.client.crm.contacts.searchApi.doSearch({
      query,
      limit,
      properties: ["email", "firstname", "lastname", "company"],
    });

    return res.results.map((c) => ({
      id: c.id,
      email: c.properties.email,
      firstName: c.properties.firstname || "",
      lastName: c.properties.lastname || "",
      company: c.properties.company || "",
      properties: c.properties,
    }));
  }

  /** List all contact lists */
  async getLists() {
    const res = await this.client.crm.lists.listsApi.doSearch();
    return (res.lists || []).map((l) => ({
      id: l.listId,
      name: l.name,
      size: l.size,
      type: l.processingType,
    }));
  }

  /** Verify credentials */
  async verify() {
    const res = await this.client.crm.contacts.basicApi.getPage(1);
    return { contactCount: res.total || res.results.length };
  }
}

module.exports = new HubSpotService();
