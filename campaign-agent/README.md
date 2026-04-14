# Campaign Agent — Gmail + HubSpot

A local campaign agent that connects **Gmail** (for sending) and **HubSpot** (for contacts/CRM), with template management, campaign scheduling, and analytics tracking.

## Features

- **Bulk email campaigns** — pull contacts from HubSpot, send personalized emails via Gmail
- **Template management** — create reusable HTML templates with Handlebars variables (`{{firstName}}`, `{{company}}`, etc.)
- **Campaign scheduling** — schedule campaigns for future delivery; a built-in cron checks every minute
- **Analytics tracking** — open tracking via pixel, click tracking via redirect, per-campaign stats
- **Rate limiting** — configurable batch size, send delay, and daily limit to stay within Gmail quotas

## Quick Start

```bash
# 1. Install dependencies
npm install

# 2. Copy and configure environment
cp .env.example .env
# Fill in your Gmail OAuth2 and HubSpot credentials (see below)

# 3. Authenticate with Gmail (opens browser)
npm run auth

# 4. Start the server
npm start
# or with auto-reload:
npm run dev
```

## Setup Guide

### Gmail OAuth2

1. Go to [Google Cloud Console → Credentials](https://console.cloud.google.com/apis/credentials)
2. Create a project (or use an existing one)
3. Enable the **Gmail API**
4. Create an **OAuth 2.0 Client ID** (Desktop or Web application)
5. Set the redirect URI to `http://localhost:3000/auth/google/callback`
6. Copy `Client ID` and `Client Secret` into `.env`
7. Run `npm run auth` — it will open a browser for consent and print the tokens

### HubSpot

1. Go to [HubSpot → Settings → Integrations → Private Apps](https://app.hubspot.com/private-apps/)
2. Create a Private App with scopes:
   - `crm.objects.contacts.read`
   - `crm.lists.read`
3. Copy the access token into `.env` as `HUBSPOT_ACCESS_TOKEN`

## API Reference

### Templates

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/templates` | List all templates |
| POST | `/api/templates` | Create a template |
| GET | `/api/templates/:id` | Get a template |
| PUT | `/api/templates/:id` | Update a template |
| DELETE | `/api/templates/:id` | Delete a template |
| POST | `/api/templates/:id/preview` | Preview with sample data |

**Create template example:**
```bash
curl -X POST http://localhost:3000/api/templates \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Welcome Email",
    "subject": "Welcome {{firstName}}!",
    "bodyHtml": "<h1>Hello {{firstName}} {{lastName}}</h1><p>Welcome to {{company}}!</p>"
  }'
```

### Contacts (from HubSpot)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/contacts` | List all contacts |
| GET | `/api/contacts/search?q=...` | Search contacts |
| GET | `/api/contacts/lists` | List HubSpot lists |
| GET | `/api/contacts/lists/:id` | Get list members |

### Campaigns

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/campaigns` | List all campaigns |
| POST | `/api/campaigns` | Create a campaign |
| GET | `/api/campaigns/:id` | Get campaign details |
| PUT | `/api/campaigns/:id` | Update a campaign |
| DELETE | `/api/campaigns/:id` | Delete a campaign |
| POST | `/api/campaigns/:id/load-contacts` | Pull contacts from HubSpot |
| POST | `/api/campaigns/:id/send` | Send the campaign now |
| POST | `/api/campaigns/:id/schedule` | Schedule for later |
| GET | `/api/campaigns/:id/stats` | Get campaign analytics |
| GET | `/api/campaigns/:id/emails` | List all recipient emails |

### Workflow Example

```bash
# 1. Create a template
TEMPLATE_ID=$(curl -s -X POST http://localhost:3000/api/templates \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Product Launch",
    "subject": "{{firstName}}, check out our new product!",
    "bodyHtml": "<h1>Hi {{firstName}},</h1><p>We just launched something amazing at {{company}}.</p><p><a href=\"https://example.com\">Check it out →</a></p>"
  }' | jq -r '.id')

# 2. Create a campaign linked to the template
CAMPAIGN_ID=$(curl -s -X POST http://localhost:3000/api/campaigns \
  -H "Content-Type: application/json" \
  -d "{
    \"name\": \"Product Launch Jan 2025\",
    \"templateId\": \"$TEMPLATE_ID\"
  }" | jq -r '.id')

# 3. Load contacts from HubSpot
curl -X POST http://localhost:3000/api/campaigns/$CAMPAIGN_ID/load-contacts

# 4a. Send immediately
curl -X POST http://localhost:3000/api/campaigns/$CAMPAIGN_ID/send

# 4b. Or schedule for later
curl -X POST http://localhost:3000/api/campaigns/$CAMPAIGN_ID/schedule \
  -H "Content-Type: application/json" \
  -d '{"scheduledAt": "2025-01-20T09:00:00Z"}'

# 5. Check stats
curl http://localhost:3000/api/campaigns/$CAMPAIGN_ID/stats
```

### Health Check

```bash
curl http://localhost:3000/api/health
# Returns Gmail and HubSpot connection status
```

## Architecture

```
campaign-agent/
├── .env.example          # Environment template
├── package.json
├── src/
│   ├── index.js          # Express server + startup
│   ├── config.js         # Env config loader
│   ├── db/
│   │   └── index.js      # SQLite schema + connection
│   ├── services/
│   │   ├── gmail.js      # Gmail OAuth2 + send
│   │   ├── hubspot.js    # HubSpot CRM client
│   │   ├── campaign.js   # Campaign orchestration
│   │   ├── templateEngine.js  # Handlebars templates
│   │   └── scheduler.js  # Cron-based scheduling
│   ├── routes/
│   │   ├── auth.js       # OAuth2 flow
│   │   ├── campaigns.js  # Campaign CRUD + send
│   │   ├── contacts.js   # HubSpot contacts
│   │   ├── templates.js  # Template CRUD
│   │   ├── tracking.js   # Open/click tracking
│   │   └── health.js     # Service health check
│   └── scripts/
│       └── gmail-auth.js # Interactive OAuth2 setup
└── data/
    └── campaign.db       # SQLite database (auto-created)
```

## Rate Limits

- **Gmail free account**: 500 emails/day
- **Google Workspace**: 2,000 emails/day
- Configure `BATCH_SIZE`, `SEND_DELAY_MS`, and `DAILY_SEND_LIMIT` in `.env`
- The scheduler auto-resumes paused campaigns the next day
