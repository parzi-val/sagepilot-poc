'use client';

import { use, useState, useEffect } from 'react';
import Link from 'next/link';
import { format } from 'date-fns';
import ReactMarkdown, { type Components } from 'react-markdown';
import { getRun, injectEvent, addInstructions, interruptRun, resumeRun, terminateRun, type RunDetail } from '@/lib/api';
import { ArrowLeft, Clock, CheckCircle, PauseCircle, AlertCircle, Activity, Send, FileText, StopCircle, Play } from 'lucide-react';

// Tailwind-styled renderers so markdown (e.g. the final summary) reads nicely
// without pulling in the typography plugin.
const markdownComponents: Components = {
  h1: ({ children }) => <h1 className="mt-4 mb-2 text-base font-bold text-gray-900 first:mt-0">{children}</h1>,
  h2: ({ children }) => <h2 className="mt-4 mb-1.5 text-sm font-semibold text-gray-900 first:mt-0">{children}</h2>,
  h3: ({ children }) => <h3 className="mt-3 mb-1 text-sm font-semibold text-gray-700 first:mt-0">{children}</h3>,
  p: ({ children }) => <p className="mb-2 text-sm text-gray-700 leading-relaxed">{children}</p>,
  ul: ({ children }) => <ul className="mb-2 ml-4 list-disc space-y-1 text-sm text-gray-700">{children}</ul>,
  ol: ({ children }) => <ol className="mb-2 ml-4 list-decimal space-y-1 text-sm text-gray-700">{children}</ol>,
  li: ({ children }) => <li className="leading-relaxed">{children}</li>,
  strong: ({ children }) => <strong className="font-semibold text-gray-900">{children}</strong>,
  em: ({ children }) => <em className="italic">{children}</em>,
  code: ({ children }) => <code className="rounded bg-gray-100 px-1 py-0.5 font-mono text-xs text-gray-800">{children}</code>,
  a: ({ children, href }) => <a href={href} className="text-blue-600 hover:underline">{children}</a>,
};

// Turn a snake_case action/event name into a readable label.
function humanize(name: string): string {
  return name.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase());
}

// Render an event payload as readable key/value rows instead of raw JSON.
function PayloadView({ data }: { data: Record<string, unknown> }) {
  const entries = Object.entries(data);
  if (entries.length === 0) return null;
  return (
    <dl className="mt-1 space-y-0.5">
      {entries.map(([key, value]) => (
        <div key={key} className="flex gap-2 text-xs">
          <dt className="shrink-0 font-medium text-gray-500">{humanize(key)}:</dt>
          <dd className="text-gray-700 break-words">
            {typeof value === 'object' && value !== null ? JSON.stringify(value) : String(value)}
          </dd>
        </div>
      ))}
    </dl>
  );
}

const EVENT_TYPES = [
  'order_created',
  'payment_confirmed',
  'payment_failed',
  'shipment_created',
  'shipment_delayed',
  'delivered',
  'refund_requested',
  'customer_message_received',
  'no_update_for_n_hours',
];

export default function RunDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [run, setRun] = useState<RunDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [eventForm, setEventForm] = useState({ event_type: '', payload: '{}' });
  const [instructionsText, setInstructionsText] = useState('');
  const [actionLoading, setActionLoading] = useState<string | null>(null);

  const fetchRun = async () => {
    try {
      const data = await getRun(id);
      setRun(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch run');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchRun();
    const interval = setInterval(fetchRun, 5000); // Refresh every 5 seconds
    return () => clearInterval(interval);
  }, [id]);

  const handleInjectEvent = async (e: React.FormEvent) => {
    e.preventDefault();
    setActionLoading('event');
    try {
      await injectEvent(id, {
        event_type: eventForm.event_type,
        payload: JSON.parse(eventForm.payload),
      });
      setEventForm({ event_type: '', payload: '{}' });
      await fetchRun();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to inject event');
    } finally {
      setActionLoading(null);
    }
  };

  const handleAddInstructions = async (e: React.FormEvent) => {
    e.preventDefault();
    setActionLoading('instructions');
    try {
      await addInstructions(id, instructionsText);
      setInstructionsText('');
      await fetchRun();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to add instructions');
    } finally {
      setActionLoading(null);
    }
  };

  const handleInterrupt = async () => {
    setActionLoading('interrupt');
    try {
      await interruptRun(id);
      await fetchRun();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to interrupt');
    } finally {
      setActionLoading(null);
    }
  };

  const handleResume = async () => {
    setActionLoading('resume');
    try {
      await resumeRun(id);
      await fetchRun();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to resume');
    } finally {
      setActionLoading(null);
    }
  };

  const handleTerminate = async () => {
    if (!confirm('Are you sure you want to terminate this run?')) return;
    setActionLoading('terminate');
    try {
      await terminateRun(id);
      await fetchRun();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to terminate');
    } finally {
      setActionLoading(null);
    }
  };

  const getStatusIcon = () => {
    if (!run) return null;
    switch (run.status) {
      case 'active':
        return <Activity className="h-6 w-6 text-green-600" />;
      case 'completed':
        return <CheckCircle className="h-6 w-6 text-blue-600" />;
      case 'pending':
        return <Clock className="h-6 w-6 text-yellow-600" />;
      default:
        return <AlertCircle className="h-6 w-6 text-gray-600" />;
    }
  };

  const getStatusColor = () => {
    if (!run) return 'bg-gray-100 text-gray-800';
    switch (run.status) {
      case 'active':
        return 'bg-green-100 text-green-800';
      case 'completed':
        return 'bg-blue-100 text-blue-800';
      case 'pending':
        return 'bg-yellow-100 text-yellow-800';
      case 'interrupted':
        return 'bg-orange-100 text-orange-800';
      default:
        return 'bg-gray-100 text-gray-800';
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center">
        <div className="text-center">
          <Activity className="h-8 w-8 text-blue-600 animate-spin mx-auto" />
          <p className="mt-2 text-gray-600">Loading...</p>
        </div>
      </div>
    );
  }

  if (!run) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center">
        <div className="text-center">
          <AlertCircle className="h-12 w-12 text-red-600 mx-auto" />
          <p className="mt-2 text-gray-600">Run not found</p>
          <Link href="/" className="mt-4 text-blue-600 hover:underline">Back to Dashboard</Link>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Navigation */}
      <nav className="border-b bg-white">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="flex h-16 items-center">
            <Link href="/" className="flex items-center text-gray-600 hover:text-gray-900">
              <ArrowLeft className="h-5 w-5 mr-2" />
              Back to Dashboard
            </Link>
          </div>
        </div>
      </nav>

      <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
        {error && (
          <div className="mb-4 rounded-md bg-red-50 p-4">
            <p className="text-sm text-red-700">{error}</p>
          </div>
        )}

        {/* Header */}
        <div className="rounded-lg bg-white shadow mb-6">
          <div className="px-6 py-4 border-b">
            <div className="flex items-center justify-between">
              <div className="flex items-center space-x-4">
                {getStatusIcon()}
                <div>
                  <h1 className="text-xl font-bold text-gray-900">{run.order_id}</h1>
                  <p className="text-sm text-gray-500">Order ID</p>
                </div>
              </div>
              <div className="flex items-center space-x-2">
                <span className={`inline-flex items-center rounded-full px-3 py-1 text-sm font-medium ${getStatusColor()}`}>
                  {run.status}
                </span>
                {run.is_interrupted && (
                  <span className="inline-flex items-center rounded-full bg-red-100 px-3 py-1 text-sm font-medium text-red-800">
                    interrupted
                  </span>
                )}
              </div>
            </div>
          </div>

          {/* Actions */}
          {run.status === 'active' && (
            <div className="px-6 py-3 bg-gray-50 flex items-center space-x-2">
              {run.is_interrupted ? (
                <button
                  onClick={handleResume}
                  disabled={actionLoading !== null}
                  className="inline-flex items-center rounded-md bg-green-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-green-700 disabled:opacity-50"
                >
                  <Play className="mr-1 h-4 w-4" />
                  Resume
                </button>
              ) : (
                <button
                  onClick={handleInterrupt}
                  disabled={actionLoading !== null}
                  className="inline-flex items-center rounded-md bg-orange-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-orange-700 disabled:opacity-50"
                >
                  <PauseCircle className="mr-1 h-4 w-4" />
                  Interrupt
                </button>
              )}
              <button
                onClick={handleTerminate}
                disabled={actionLoading !== null}
                className="inline-flex items-center rounded-md bg-red-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-red-700 disabled:opacity-50"
              >
                <StopCircle className="mr-1 h-4 w-4" />
                Terminate
              </button>
            </div>
          )}
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Left Column - Timeline */}
          <div className="lg:col-span-2 space-y-6">
            {/* Events Timeline */}
            <div className="rounded-lg bg-white shadow">
              <div className="px-6 py-4 border-b">
                <h2 className="text-lg font-medium text-gray-900">Events Timeline</h2>
              </div>
              <div className="divide-y max-h-96 overflow-y-auto">
                {run.events.length === 0 ? (
                  <div className="px-6 py-8 text-center text-gray-500">No events yet</div>
                ) : (
                  run.events.map((event) => (
                    <div key={event.id} className="px-6 py-3">
                      <div className="flex items-center justify-between">
                        <div className="flex items-center space-x-2">
                          <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ${
                            event.source === 'external' ? 'bg-blue-100 text-blue-800' :
                            event.source === 'timer' ? 'bg-purple-100 text-purple-800' :
                            event.source === 'instruction' ? 'bg-green-100 text-green-800' :
                            'bg-gray-100 text-gray-800'
                          }`}>
                            {event.source}
                          </span>
                          <span className="text-sm font-medium text-gray-900">{event.event_type}</span>
                        </div>
                        <span className="text-xs text-gray-500">
                          {format(new Date(event.created_at), 'MMM d, HH:mm:ss')}
                        </span>
                      </div>
                      {Object.keys(event.payload).length > 0 && (
                        <div className="mt-1 rounded bg-gray-50 px-2 py-1.5">
                          <PayloadView data={event.payload} />
                        </div>
                      )}
                    </div>
                  ))
                )}
              </div>
            </div>

            {/* Activities */}
            <div className="rounded-lg bg-white shadow">
              <div className="px-6 py-4 border-b">
                <h2 className="text-lg font-medium text-gray-900">Activities</h2>
              </div>
              <div className="divide-y max-h-96 overflow-y-auto">
                {run.activities.length === 0 ? (
                  <div className="px-6 py-8 text-center text-gray-500">No activities yet</div>
                ) : (
                  run.activities.map((activity) => (
                    <div key={activity.id} className="px-6 py-3">
                      <div className="flex items-center justify-between">
                        <span className="inline-flex items-center rounded bg-indigo-50 px-2 py-0.5 text-xs font-semibold text-indigo-700">
                          {humanize(activity.activity_type)}
                        </span>
                        <span className="text-xs text-gray-500">
                          {format(new Date(activity.created_at), 'MMM d, HH:mm:ss')}
                        </span>
                      </div>
                      {activity.content && Object.keys(activity.content).length > 0 && (
                        typeof activity.content.message === 'string' ? (
                          <p className="mt-1.5 text-sm text-gray-700 leading-relaxed">{activity.content.message}</p>
                        ) : (
                          <div className="mt-1 rounded bg-gray-50 px-2 py-1.5">
                            <PayloadView data={activity.content} />
                          </div>
                        )
                      )}
                      {activity.reasoning && (
                        <p className="mt-1 text-xs text-gray-500 italic">{activity.reasoning}</p>
                      )}
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>

          {/* Right Column - Controls & Info */}
          <div className="space-y-6">
            {/* Order Context */}
            <div className="rounded-lg bg-white shadow">
              <div className="px-6 py-4 border-b">
                <h2 className="text-lg font-medium text-gray-900">Order Context</h2>
              </div>
              <div className="px-6 py-4">
                <pre className="text-xs text-gray-600 bg-gray-50 rounded p-3 overflow-x-auto">
                  {JSON.stringify(run.order_context, null, 2)}
                </pre>
              </div>
            </div>

            {/* Memory Summary */}
            <div className="rounded-lg bg-white shadow">
              <div className="px-6 py-4 border-b">
                <h2 className="text-lg font-medium text-gray-900">Memory Summary</h2>
              </div>
              <div className="px-6 py-4">
                {run.memory_summary ? (
                  <p className="text-sm text-gray-600 whitespace-pre-wrap">{run.memory_summary}</p>
                ) : (
                  <p className="text-sm text-gray-500 italic">No memory yet</p>
                )}
              </div>
            </div>

            {/* Inject Event */}
            {run.status === 'active' && !run.is_interrupted && (
              <div className="rounded-lg bg-white shadow">
                <div className="px-6 py-4 border-b">
                  <h2 className="text-lg font-medium text-gray-900">Inject Event</h2>
                </div>
                <form onSubmit={handleInjectEvent} className="px-6 py-4 space-y-3">
                  <div>
                    <label className="block text-sm font-medium text-gray-700">Event Type</label>
                    <select
                      value={eventForm.event_type}
                      onChange={(e) => setEventForm({ ...eventForm, event_type: e.target.value })}
                      className="mt-1 block w-full rounded-md border border-gray-300 px-3 py-2 text-sm text-gray-900 focus:border-blue-500 focus:outline-none focus:ring-blue-500"
                      required
                    >
                      <option value="">Select event type</option>
                      {EVENT_TYPES.map((type) => (
                        <option key={type} value={type}>{type}</option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700">Payload (JSON)</label>
                    <textarea
                      value={eventForm.payload}
                      onChange={(e) => setEventForm({ ...eventForm, payload: e.target.value })}
                      rows={3}
                      className="mt-1 block w-full rounded-md border border-gray-300 px-3 py-2 text-sm font-mono text-gray-900 focus:border-blue-500 focus:outline-none focus:ring-blue-500"
                    />
                  </div>
                  <button
                    type="submit"
                    disabled={actionLoading !== null}
                    className="w-full inline-flex items-center justify-center rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
                  >
                    <Send className="mr-2 h-4 w-4" />
                    Send Event
                  </button>
                </form>
              </div>
            )}

            {/* Add Instructions */}
            {run.status === 'active' && (
              <div className="rounded-lg bg-white shadow">
                <div className="px-6 py-4 border-b">
                  <h2 className="text-lg font-medium text-gray-900">Add Instructions</h2>
                </div>
                <form onSubmit={handleAddInstructions} className="px-6 py-4 space-y-3">
                  <div>
                    <label className="block text-sm font-medium text-gray-700">Extra Instructions</label>
                    <textarea
                      value={instructionsText}
                      onChange={(e) => setInstructionsText(e.target.value)}
                      rows={3}
                      className="mt-1 block w-full rounded-md border border-gray-300 px-3 py-2 text-sm text-gray-900 focus:border-blue-500 focus:outline-none focus:ring-blue-500"
                      placeholder="Add additional instructions for the supervisor..."
                    />
                  </div>
                  <button
                    type="submit"
                    disabled={actionLoading !== null || !instructionsText.trim()}
                    className="w-full inline-flex items-center justify-center rounded-md bg-green-600 px-4 py-2 text-sm font-medium text-white hover:bg-green-700 disabled:opacity-50"
                  >
                    <FileText className="mr-2 h-4 w-4" />
                    Add Instructions
                  </button>
                </form>
              </div>
            )}

            {/* Final Summary */}
            {run.status === 'completed' && run.final_summary && (
              <div className="rounded-lg bg-white shadow">
                <div className="px-6 py-4 border-b bg-blue-50">
                  <h2 className="text-lg font-medium text-blue-900">Final Summary</h2>
                </div>
                <div className="px-6 py-4">
                  <ReactMarkdown components={markdownComponents}>{run.final_summary}</ReactMarkdown>
                </div>
              </div>
            )}

            {/* Metadata */}
            <div className="rounded-lg bg-white shadow">
              <div className="px-6 py-4 border-b">
                <h2 className="text-lg font-medium text-gray-900">Metadata</h2>
              </div>
              <div className="px-6 py-4 space-y-2 text-sm">
                <div className="flex justify-between">
                  <span className="text-gray-500">Created</span>
                  <span className="text-gray-900">{format(new Date(run.created_at), 'MMM d, yyyy HH:mm')}</span>
                </div>
                {run.last_agent_run && (
                  <div className="flex justify-between">
                    <span className="text-gray-500">Last Agent Run</span>
                    <span className="text-gray-900">{format(new Date(run.last_agent_run), 'MMM d, HH:mm')}</span>
                  </div>
                )}
                {run.sleep_until && (
                  <div className="flex justify-between">
                    <span className="text-gray-500">Sleep Until</span>
                    <span className="text-gray-900">{format(new Date(run.sleep_until), 'MMM d, HH:mm')}</span>
                  </div>
                )}
                {run.workflow_id && (
                  <div className="flex justify-between">
                    <span className="text-gray-500">Workflow ID</span>
                    <span className="text-gray-900 font-mono text-xs">{run.workflow_id}</span>
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
