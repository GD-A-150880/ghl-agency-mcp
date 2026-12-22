# Retell AI Integration for monday.com

A free monday.com Marketplace app that connects **Retell AI voice agents** to monday.com boards, built by Codex Solutions International as a development vendor for Retell AI. When something changes on a board, an AI agent calls the person on that item, and the call results are sent back to monday.com automatically.

[Project page](https://codexsolutionsint.com/retell-ai-integration) · [Demo video](https://www.youtube.com/watch?v=9P1XlRABj88)

## What it does

- **Outbound AI calls from monday.com:** a board automation (for example, "when status changes to *Call now*") starts a call from a Retell AI agent to the phone number on that item.
- **Pick the agent and number in monday.com:** the automation recipe shows dropdowns with the user's own Retell agents and phone numbers.
- **Call results back on the board:** when the call ends, the call details (transcript, status, duration, direction, disconnection reason) are sent back to monday.com to trigger the next step or update the item.
- **Inbound and outbound events:** Retell webhooks for call events are handled and forwarded to the right monday.com integration.

## How it works

```
monday.com board automation
        │  (status change)
        ▼
Express API on monday code ──► Retell AI API ──► AI voice call
        ▲                                          │
        │        call_ended webhook                │
        └──────────────────────────────────────────┘
        ▼
monday.com: transcript and call details back on the item
```

1. The user connects their Retell account. Their **Retell API key is encrypted (AES-256-GCM)** and stored securely.
2. monday.com calls the app's endpoints to load agents and phone numbers, and to run the "make a call" action.
3. The app creates the phone call through the Retell API.
4. When Retell sends the `call_ended` webhook, the app matches it to the right integration and forwards the call data to monday.com.
5. Background work runs through monday code's **queue**, so board automations stay fast and reliable.

## Tech stack

| Area | Tools |
|---|---|
| Runtime | Node.js, Express |
| monday.com | monday Apps SDK, monday code (hosting, secrets, queue), OAuth, integration recipes |
| Voice AI | Retell AI SDK and webhooks |
| Database | MongoDB (Mongoose) for integrations, credentials and webhook logs |
| Security | AES-256-GCM encryption for API keys, request authorisation with the app's signing secret, input sanitisation |

## Project structure

```
src/
├── routes/          API endpoints (monday.com actions, Retell webhooks, OAuth, credentials)
├── controllers/     Request handling for each route
├── retell-service.js        Retell API calls (create calls, list agents and numbers)
├── monday-api-service.js    monday.com GraphQL API calls
├── queue-service.js         Background jobs on monday code
├── secureStorage/   Store, read and delete encrypted Retell keys
├── models/          MongoDB models
└── utils/           Encryption, sanitising, webhook forwarding, item updates
```

## Running it

The app is deployed on **monday code**. Secrets (`MONGO_URI`, `MONDAY_SIGNING_SECRET`, `ENCRYPTION_SECRET`) are stored in monday code's secrets manager, never in the code.

```bash
npm install
npm run dev      # local server with a tunnel for testing
npm run deploy   # deploy to monday code
```

## Author

Developed by **Muhammad Hisham Akram** and the Codex Solutions International team, for Retell AI.
[LinkedIn](https://www.linkedin.com/in/muhammad-hisham-akram-a33071188/) · [YouTube](https://www.youtube.com/@MuhammadHishamAkram)
