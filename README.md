# Order Supervisor POC

A long-running AI supervisor that oversees orders from creation to completion using Temporal workflows.

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        Next.js UI                           │
│  (config, runs, timeline, event injection, instructions)    │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                    FastAPI Backend                           │
│  - CRUD for supervisors, runs                               │
│  - Creates run record BEFORE starting workflow              │
│  - Signals workflows with events                            │
│  - Stores all state in DB for UI queries                    │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                    Temporal Worker                           │
│  - OrderSupervisorWorkflow (one per order)                  │
│  - Signal handlers: lightweight, only update state/queue    │
│  - Main loop: process queue, run agent, execute actions     │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                    PostgreSQL (Docker)                       │
│  - supervisors, runs, events, activities                    │
└─────────────────────────────────────────────────────────────┘
```

## Tech Stack

| Layer | Technology |
|-------|------------|
| Frontend | Next.js 16 (App Router) + Tailwind CSS |
| Backend | Python + FastAPI |
| Orchestration | Temporal Python SDK |
| Persistence | PostgreSQL via Docker |
| LLM Client | LiteLLM (OpenAI-compatible) |

## Quick Start

### Prerequisites

- Docker & Docker Compose
- Python 3.11+
- Node.js 18+

### 1. Start Infrastructure

```bash
docker-compose up -d
```

This starts:
- PostgreSQL on port 5432
- Temporal on port 7233

### 2. Setup Backend

```bash
cd src
python -m venv venv          # Python 3.11 or 3.12 (not 3.14)
source venv/bin/activate      # On Windows: venv\Scripts\activate
pip install -r requirements.txt
alembic upgrade head
```

### 3. Setup Frontend

```bash
cd web
npm install
```

### 4. Configure Environment

Copy `.env` from root and adjust:

```env
DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/order_supervisor
TEMPORAL_HOST=localhost:7233
TEMPORAL_NAMESPACE=default
TEMPORAL_TASK_QUEUE=order-supervisor
LLM_BASE_URL=http://localhost:20128/v1
LLM_API_KEY=your-api-key
LLM_MODEL=gpt-4
```

### 5. Run the Application

**Terminal 1 - Temporal Worker:**
```bash
cd src
source venv/bin/activate
python -m app.worker
```

**Terminal 2 - FastAPI Server:**
```bash
cd src
source venv/bin/activate
uvicorn app.main:app --reload --port 8000
```

**Terminal 3 - Next.js Frontend:**
```bash
cd web
npm run dev
```

Access the application at:
- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- API Docs: http://localhost:8000/docs

## Usage

### 1. Create a Supervisor

Navigate to `/supervisors/new` and create a supervisor template with:
- Name (e.g., "Standard Order Supervisor")
- Base instruction for the AI
- Available actions (message teams, create notes)
- Terminal events that complete the workflow

### 2. Start a Run

Navigate to `/runs/new` and start a new supervision run:
- Select a supervisor
- Enter an order ID
- Provide order context as JSON

### 3. Monitor and Interact

From the run detail page (`/runs/{id}`):
- View events timeline and activities
- Inject events into the workflow
- Add extra instructions
- Interrupt/resume/terminate the run

### Event Types

**External Events:**
- `order_created`
- `payment_confirmed`
- `payment_failed`
- `shipment_created`
- `shipment_delayed`
- `delivered` (terminal)
- `refund_requested`
- `customer_message_received`

**Internal Events:**
- `timer_wake` - Scheduled wake-up
- `instruction_added` - Manual instructions added

## Available Actions

The supervisor can execute these business actions:
- `message_fulfillment_team(message)`
- `message_payments_team(message)`
- `message_logistics_team(message)`
- `message_customer(message)`
- `create_internal_note(note)`

## Project Structure

```
sagepilot-poc/
├── src/                   # Python backend
│   ├── app/
│   │   ├── api/           # FastAPI routes
│   │   ├── activities/    # Temporal activities
│   │   ├── models/        # SQLAlchemy models
│   │   ├── schemas/       # Pydantic schemas
│   │   ├── workflow.py    # Temporal workflow
│   │   ├── worker.py      # Temporal worker
│   │   ├── llm.py         # LLM integration
│   │   └── temporal_client.py
│   ├── alembic/           # Database migrations
│   └── requirements.txt
├── web/                   # Next.js frontend
│   ├── src/
│   │   ├── app/           # Next.js pages
│   │   ├── components/    # React components
│   │   └── lib/           # API client
│   └── package.json
├── docker-compose.yml
└── .env
```

## License

MIT
