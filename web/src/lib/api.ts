const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

export interface Supervisor {
  id: string;
  name: string;
  base_instruction: string;
  available_actions: string[];
  terminal_events: string[];
  wake_strategy: Record<string, unknown>;
  model_config: Record<string, unknown>;
  max_age_hours: number;
  created_at: string;
}

export interface Run {
  id: string;
  supervisor_id: string;
  order_id: string;
  order_context: Record<string, unknown>;
  extra_instructions?: string;
  status: string;
  is_interrupted: boolean;
  sleep_until?: string;
  last_agent_run?: string;
  memory_summary: string;
  workflow_id?: string;
  created_at: string;
  completed_at?: string;
  final_summary?: string;
}

export interface RunDetail extends Run {
  events: Event[];
  activities: Activity[];
}

export interface Event {
  id: string;
  run_id: string;
  event_type: string;
  payload: Record<string, unknown>;
  source: string;
  created_at: string;
}

export interface Activity {
  id: string;
  run_id: string;
  activity_type: string;
  content: Record<string, unknown>;
  reasoning?: string;
  created_at: string;
}

// Supervisors API
export async function getSupervisors(): Promise<Supervisor[]> {
  const res = await fetch(`${API_BASE}/api/supervisors`);
  if (!res.ok) throw new Error('Failed to fetch supervisors');
  return res.json();
}

export async function getSupervisor(id: string): Promise<Supervisor> {
  const res = await fetch(`${API_BASE}/api/supervisors/${id}`);
  if (!res.ok) throw new Error('Failed to fetch supervisor');
  return res.json();
}

export async function createSupervisor(data: Partial<Supervisor>): Promise<Supervisor> {
  const res = await fetch(`${API_BASE}/api/supervisors`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  if (!res.ok) throw new Error('Failed to create supervisor');
  return res.json();
}

export async function updateSupervisor(id: string, data: Partial<Supervisor>): Promise<Supervisor> {
  const res = await fetch(`${API_BASE}/api/supervisors/${id}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  if (!res.ok) throw new Error('Failed to update supervisor');
  return res.json();
}

export async function deleteSupervisor(id: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/supervisors/${id}`, { method: 'DELETE' });
  if (!res.ok) throw new Error('Failed to delete supervisor');
}

// Runs API
export async function getRuns(status?: string): Promise<Run[]> {
  const url = status ? `${API_BASE}/api/runs?status=${status}` : `${API_BASE}/api/runs`;
  const res = await fetch(url, { cache: 'no-store' });
  if (!res.ok) throw new Error('Failed to fetch runs');
  return res.json();
}

export async function getRun(id: string): Promise<RunDetail> {
  const res = await fetch(`${API_BASE}/api/runs/${id}`, { cache: 'no-store' });
  if (!res.ok) throw new Error('Failed to fetch run');
  return res.json();
}

export async function createRun(data: { supervisor_id: string; order_id: string; order_context: Record<string, unknown> }): Promise<Run> {
  const res = await fetch(`${API_BASE}/api/runs`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  if (!res.ok) throw new Error('Failed to create run');
  return res.json();
}

export async function injectEvent(runId: string, event: { event_type: string; payload: Record<string, unknown>; source?: string }): Promise<Event> {
  const res = await fetch(`${API_BASE}/api/runs/${runId}/events`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ...event, source: event.source || 'external' }),
  });
  if (!res.ok) throw new Error('Failed to inject event');
  return res.json();
}

export async function addInstructions(runId: string, instructions: string): Promise<void> {
  // The backend expects `instructions` as a query parameter, not a JSON body.
  const url = `${API_BASE}/api/runs/${runId}/instructions?instructions=${encodeURIComponent(instructions)}`;
  const res = await fetch(url, { method: 'POST' });
  if (!res.ok) throw new Error('Failed to add instructions');
}

export async function interruptRun(runId: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/runs/${runId}/interrupt`, { method: 'POST' });
  if (!res.ok) throw new Error('Failed to interrupt run');
}

export async function resumeRun(runId: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/runs/${runId}/resume`, { method: 'POST' });
  if (!res.ok) throw new Error('Failed to resume run');
}

export async function terminateRun(runId: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/runs/${runId}/terminate`, { method: 'POST' });
  if (!res.ok) throw new Error('Failed to terminate run');
}
