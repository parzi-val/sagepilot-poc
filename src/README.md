# Order Supervisor Backend

Long-running AI supervisor that oversees orders from creation to completion using Temporal workflows.

## Setup

### Prerequisites

- Python 3.11+
- Docker & Docker Compose

### Installation

1. Create a virtual environment and install dependencies:

```bash
cd backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

2. Start infrastructure services:

```bash
docker-compose up -d
```

This starts:
- PostgreSQL on port 5432
- Temporal on port 7233

3. Run database migrations:

```bash
alembic upgrade head
```

4. Copy `.env` from root and adjust if needed:

```env
DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/order_supervisor
TEMPORAL_HOST=localhost:7233
TEMPORAL_NAMESPACE=default
TEMPORAL_TASK_QUEUE=order-supervisor
LLM_BASE_URL=http://localhost:20128/v1
LLM_API_KEY=your-api-key
LLM_MODEL=gpt-4
APP_ENV=development
```

### Running

1. Start the Temporal worker (in one terminal):

```bash
cd backend
python -m app.worker
```

2. Start the FastAPI server (in another terminal):

```bash
cd backend
uvicorn app.main:app --reload --port 8000
```

### API Endpoints

#### Supervisors

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/supervisors` | Create supervisor config |
| GET | `/api/supervisors` | List all supervisors |
| GET | `/api/supervisors/{id}` | Get supervisor details |
| PUT | `/api/supervisors/{id}` | Update supervisor |
| DELETE | `/api/supervisors/{id}` | Delete supervisor |

#### Runs

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/runs` | Create run + start workflow |
| GET | `/api/runs` | List all runs |
| GET | `/api/runs/{id}` | Get run details with timeline |
| POST | `/api/runs/{id}/events` | Inject event into workflow |
| POST | `/api/runs/{id}/instructions` | Add extra instructions |
| POST | `/api/runs/{id}/interrupt` | Pause workflow |
| POST | `/api/runs/{id}/resume` | Resume workflow |
| POST | `/api/runs/{id}/terminate` | Terminate workflow |

### Architecture

```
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
│  - Agent activity: returns decision, no side effects        │
│  - Action activities: execute business actions              │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                    PostgreSQL (Docker)                       │
│  - supervisors, runs, events, activities                    │
│  - Workflow metadata persisted for UI                       │
└─────────────────────────────────────────────────────────────┘
```

### Available Actions

The supervisor can execute these business actions:
- `message_fulfillment_team(message)`
- `message_payments_team(message)`
- `message_logistics_team(message)`
- `message_customer(message)`
- `create_internal_note(note)`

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
- `timer_wake` (source: TIMER)
- `instruction_added` (source: INSTRUCTION)
