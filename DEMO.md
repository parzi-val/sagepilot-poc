# Order Supervisor — End-to-End Walkthrough

A copy-paste demo you can run entirely from the web UI. It exercises every
acceptance criterion: workflow start, event signals, tool calls, rolling
memory, sleep/wake, mid-run instructions, interrupt/resume, and terminal-event
completion with a final summary.

**Scenario:** Order `ORD-STANDDESK-7` — a standing desk for customer *Jordan*.
Payment stumbles then clears, the shipment is created and then delayed, the
customer complains, you add a mid-run policy, pause/resume, and the order is
finally delivered.

---

## 0. Prerequisites

You need four things running: Postgres + Temporal (Docker), the Temporal worker,
the FastAPI backend, and the Next.js frontend.

| Service | URL | Started by |
|---|---|---|
| Postgres + Temporal | ports 5432 / 7233 | `docker-compose up -d` |
| Temporal worker | — | `python -m app.worker` |
| Backend API | http://localhost:8000 | `uvicorn app.main:app --port 8000` |
| Frontend | http://localhost:3000 | `npm run dev` |

### Configure the LLM (bring your own)

The agent needs an OpenAI-compatible chat endpoint. **Copy `.env.example` to
`.env` (in `src/`) and fill in your own values** — any OpenAI-compatible API
works (OpenAI, Groq, a local gateway, etc.):

```bash
LLM_BASE_URL=https://api.your-provider.com/v1
LLM_API_KEY=your-api-key-here
LLM_MODEL=your-model-name
```

You can also set an optional fallback provider (`FALLBACK_LLM_*`) that is used
automatically if the primary call fails or times out.

### Start everything

```bash
# 1. Infra (Postgres + Temporal)
docker-compose up -d

# 2. Backend — from src/, in its own terminal
cd src
python -m venv venv && source venv/Scripts/activate   # first time only (Python 3.11/3.12)
pip install -r requirements.txt                        # first time only
alembic upgrade head                                   # first time only (DB schema)
python -m app.worker                                   # Temporal worker

# 3. API — from src/, in another terminal (activate venv first)
uvicorn app.main:app --port 8000

# 4. Frontend — from web/, in another terminal
cd web
npm install        # first time only
npm run dev
```

Then open **http://localhost:3000** (this walkthrough is also linked as
**Walkthrough** in the top nav).

> The run-detail page **auto-refreshes every 5 seconds**. Each agent step calls
> the LLM, so after injecting an event give it **~10 seconds**, then watch the
> **Activities**, **Memory Summary**, and **Metadata** panels update.

---

## 1. Create a supervisor

Go to **http://localhost:3000/supervisors/new** and fill in:

- **Name:** `Standard Order Supervisor`
- **Base Instruction:**

```
You are an order supervisor overseeing a single order from creation to delivery.
Watch the order lifecycle and intervene when it matters. On payment problems,
message the payments team and keep the customer informed. On shipment delays,
message the logistics team and proactively update the customer. Respond to
customer messages with empathy. Use internal notes to record important state.
After each event, update your rolling memory with a concise, current picture of
the order. Only act when action adds value; otherwise sleep until the next event.
```

- **Available Actions:** leave all five checked
  (`message_fulfillment_team`, `message_payments_team`, `message_logistics_team`,
  `message_customer`, `create_internal_note`)
- **Terminal Events:** leave defaults selected (`delivered`, `cancelled`, `refunded`)
- **Wake Strategy (optional):** a lightweight policy decides which events wake the
  agent. To show it off, set:
  - **Always wake on:** `payment_failed, delivered`
  - **Never wake on:** `no_update_for_n_hours`

  Events in "never wake" are recorded to the timeline but don't wake the agent —
  the run stays asleep until its next scheduled wake-up.
- **Max Age (hours):** `72` (a run also auto-completes if it exceeds this age)

Click **Create Supervisor**.

---

## 2. Start a run

Go to **http://localhost:3000/runs/new**:

- **Supervisor:** `Standard Order Supervisor`
- **Order ID:** `ORD-STANDDESK-7`
- **Order Context (JSON):**

```json
{
  "customer": { "id": "cust_5541", "name": "Jordan" },
  "items": [
    { "product_id": "desk_pro_v2", "name": "Standing Desk Pro", "quantity": 1, "price": 429.00 }
  ],
  "shipping_address": {
    "street": "88 Cedar Ave",
    "city": "Portland",
    "state": "OR",
    "zip": "97201",
    "country": "USA"
  },
  "total_amount": 429.00,
  "priority": "standard"
}
```

Click **Start Run**. You'll land on the run detail page.

**What to expect:** the workflow starts and the agent runs once on the
`workflow_started` event. Within ~10s you should see the first entry appear in
**Activities** (usually a `create_internal_note` acknowledging the new order)
and the **Memory Summary** populate.

---

## 3. Inject events (in order)

For each step below: pick the **Event Type** from the dropdown, paste the
**Payload** JSON, click **Send Event**, then wait ~10s and watch the panels.

### 3a. `order_created`
```json
{ "item": "Standing Desk Pro", "quantity": 1, "amount": 429.00 }
```
*Expect:* agent confirms the order, likely a `message_customer` acknowledgement.

### 3b. `payment_failed`
```json
{ "reason": "insufficient_funds", "amount": 429.00, "attempt": 1 }
```
*Expect:* agent messages the **payments team** and notifies the **customer**;
memory records the failed payment.

### 3c. `payment_confirmed`
```json
{ "amount": 429.00, "method": "visa_credit", "attempt": 2 }
```
*Expect:* agent notes the recovery and reassures the customer; memory updates
to "payment confirmed".

### 3d. `shipment_created`
```json
{ "carrier": "FedEx", "tracking": "FX-4471-9920", "eta_days": 4 }
```
*Expect:* agent shares tracking with the customer; may schedule a follow-up
(watch **Sleep Until** in Metadata).

### 3e. `shipment_delayed`
```json
{ "reason": "weather_delay", "new_eta_days": 7, "tracking": "FX-4471-9920" }
```
*Expect:* agent messages the **logistics team** and proactively updates the
customer about the delay.

### 3f. `customer_message_received`
```json
{ "message": "My desk is late — what's going on? I need it for a new home office setup." }
```
*Expect:* an empathetic `message_customer` response referencing the delay.

### 3g. `no_update_for_n_hours` — wake policy demo (optional)
```json
{ "hours": 6 }
```
*Expect:* if you set this in the supervisor's **Never wake on** list, the event
is recorded to the timeline with an internal note ("classified as low-priority
by the wake policy") and the agent is **not** woken — no customer/team message.

---

## 4. Add mid-run instructions

In the **Add Instructions** panel, paste:

```
For this order, prioritize speed over cost. If the shipment is delayed again,
escalate to logistics immediately and offer the customer a 10% discount.
```

Click **Add Instructions**. This is delivered to the live workflow as a signal
and becomes part of the run context — it will influence later decisions and the
final summary.

*Optional — see the new policy kick in.* Inject another delay:

**Event Type:** `shipment_delayed`
```json
{ "reason": "carrier_backlog", "new_eta_days": 9, "tracking": "FX-4471-9920" }
```
*Expect:* the agent now escalates and offers the 10% discount, per your instruction.

---

## 5. Interrupt and resume

- Click **Interrupt** (top of the page). Status shows an **interrupted** badge;
  the Inject Event panel hides while paused.
- Click **Resume**. The workflow continues processing where it left off.

This demonstrates workflow-owned pause/resume via signals.

---

## 6. Complete the run (terminal event)

Inject the terminal event:

**Event Type:** `delivered`
```json
{ "delivered_at": "2026-07-30", "signed_by": "Jordan" }
```

*Expect:* `delivered` is a **terminal event**, so the workflow completes itself
(completion is workflow-owned, not agent-decided). Within ~15s:

- **Status** flips to **completed**
- A **Final Summary** panel appears with **key actions**, **learnings**, and
  **recommendations** — and it should reflect your mid-run discount/escalation policy.

---

## What this proves (acceptance criteria)

- ✅ One Temporal workflow per order, kept alive until a terminal state
- ✅ Events delivered into the workflow as signals
- ✅ Agent runs on **start**, **incoming signal**, and **scheduled wake** (Sleep Until)
- ✅ Agent sleeps when idle and wakes later
- ✅ Agent calls tools → recorded as **Activities**
- ✅ Run maintains a **timeline** (Events) and a **compact rolling memory**
- ✅ Extra instructions can be added to a live run
- ✅ Interrupt / resume / terminate
- ✅ Terminal event completes the run and produces a **final summary with learnings**

---

## Troubleshooting

- **Nothing happens after injecting an event:** give it ~10s (each step is an LLM
  call), then let the 5s auto-refresh catch up. Confirm the worker is running and
  the LLM gateway at `localhost:20128` is up.
- **Run created but no activities ever appear:** check the worker terminal for
  errors; make sure `src/.env` has a valid `LLM_MODEL` (e.g. `anymodel`).
- **`Failed to start workflow` on run creation:** the Temporal worker or server
  isn't running.
