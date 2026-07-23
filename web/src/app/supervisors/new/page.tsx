'use client';

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { createSupervisor } from '@/lib/api';
import { ArrowLeft, Save } from 'lucide-react';

const DEFAULT_ACTIONS = [
  'message_fulfillment_team',
  'message_payments_team',
  'message_logistics_team',
  'message_customer',
  'create_internal_note',
];

const DEFAULT_TERMINAL_EVENTS = ['delivered', 'cancelled', 'refunded'];

export default function NewSupervisorPage() {
  const router = useRouter();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [formData, setFormData] = useState({
    name: '',
    base_instruction: '',
    available_actions: DEFAULT_ACTIONS,
    terminal_events: DEFAULT_TERMINAL_EVENTS,
    max_age_hours: 72,
    always_wake: '',
    never_wake: '',
  });

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);

    const parseList = (s: string) =>
      s.split(',').map((x) => x.trim()).filter(Boolean);

    try {
      const { always_wake, never_wake, ...rest } = formData;
      await createSupervisor({
        ...rest,
        wake_strategy: {
          type: 'rule_based',
          always_wake: parseList(always_wake),
          never_wake: parseList(never_wake),
        },
      });
      router.push('/supervisors');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create supervisor');
    } finally {
      setLoading(false);
    }
  };

  const toggleAction = (action: string) => {
    setFormData((prev) => ({
      ...prev,
      available_actions: prev.available_actions.includes(action)
        ? prev.available_actions.filter((a) => a !== action)
        : [...prev.available_actions, action],
    }));
  };

  const toggleTerminalEvent = (event: string) => {
    setFormData((prev) => ({
      ...prev,
      terminal_events: prev.terminal_events.includes(event)
        ? prev.terminal_events.filter((e) => e !== event)
        : [...prev.terminal_events, event],
    }));
  };

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Navigation */}
      <nav className="border-b bg-white">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="flex h-16 items-center">
            <Link href="/supervisors" className="flex items-center text-gray-600 hover:text-gray-900">
              <ArrowLeft className="h-5 w-5 mr-2" />
              Back to Supervisors
            </Link>
          </div>
        </div>
      </nav>

      {/* Form */}
      <div className="mx-auto max-w-3xl px-4 py-8 sm:px-6 lg:px-8">
        <div className="rounded-lg bg-white shadow">
          <div className="border-b px-6 py-4">
            <h1 className="text-xl font-bold text-gray-900">Create Supervisor</h1>
            <p className="mt-1 text-sm text-gray-600">Configure a new order supervisor template</p>
          </div>

          <form onSubmit={handleSubmit} className="px-6 py-4 space-y-6">
            {error && (
              <div className="rounded-md bg-red-50 p-4">
                <p className="text-sm text-red-700">{error}</p>
              </div>
            )}

            <div>
              <label htmlFor="name" className="block text-sm font-medium text-gray-700">
                Name
              </label>
              <input
                type="text"
                id="name"
                value={formData.name}
                onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                className="mt-1 block w-full rounded-md border border-gray-300 px-3 py-2 text-gray-900 focus:border-blue-500 focus:outline-none focus:ring-blue-500"
                placeholder="e.g., Standard Order Supervisor"
                required
              />
            </div>

            <div>
              <label htmlFor="base_instruction" className="block text-sm font-medium text-gray-700">
                Base Instruction
              </label>
              <textarea
                id="base_instruction"
                value={formData.base_instruction}
                onChange={(e) => setFormData({ ...formData, base_instruction: e.target.value })}
                rows={4}
                className="mt-1 block w-full rounded-md border border-gray-300 px-3 py-2 text-gray-900 focus:border-blue-500 focus:outline-none focus:ring-blue-500"
                placeholder="You are an order supervisor AI. Monitor the order lifecycle and take appropriate actions..."
                required
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700">Available Actions</label>
              <p className="text-sm text-gray-500">Actions the supervisor can take</p>
              <div className="mt-2 space-y-2">
                {DEFAULT_ACTIONS.map((action) => (
                  <label key={action} className="flex items-center">
                    <input
                      type="checkbox"
                      checked={formData.available_actions.includes(action)}
                      onChange={() => toggleAction(action)}
                      className="h-4 w-4 rounded border-gray-300 text-blue-600 focus:ring-blue-500"
                    />
                    <span className="ml-2 text-sm text-gray-700">{action}</span>
                  </label>
                ))}
              </div>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700">Terminal Events</label>
              <p className="text-sm text-gray-500">Events that will complete the workflow</p>
              <div className="mt-2 flex flex-wrap gap-2">
                {DEFAULT_TERMINAL_EVENTS.map((event) => (
                  <button
                    key={event}
                    type="button"
                    onClick={() => toggleTerminalEvent(event)}
                    className={`rounded-full px-3 py-1 text-sm font-medium ${
                      formData.terminal_events.includes(event)
                        ? 'bg-red-100 text-red-800'
                        : 'bg-gray-100 text-gray-600'
                    }`}
                  >
                    {event}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700">Wake Strategy (optional)</label>
              <p className="text-sm text-gray-500">
                A lightweight policy decides which events wake the agent. Comma-separated event types.
                Anything not listed wakes the agent by default.
              </p>
              <div className="mt-2 grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label htmlFor="always_wake" className="block text-xs font-medium text-gray-600">
                    Always wake on
                  </label>
                  <input
                    type="text"
                    id="always_wake"
                    value={formData.always_wake}
                    onChange={(e) => setFormData({ ...formData, always_wake: e.target.value })}
                    className="mt-1 block w-full rounded-md border border-gray-300 px-3 py-2 text-sm text-gray-900 focus:border-blue-500 focus:outline-none focus:ring-blue-500"
                    placeholder="payment_failed, delivered"
                  />
                </div>
                <div>
                  <label htmlFor="never_wake" className="block text-xs font-medium text-gray-600">
                    Never wake on (stay asleep)
                  </label>
                  <input
                    type="text"
                    id="never_wake"
                    value={formData.never_wake}
                    onChange={(e) => setFormData({ ...formData, never_wake: e.target.value })}
                    className="mt-1 block w-full rounded-md border border-gray-300 px-3 py-2 text-sm text-gray-900 focus:border-blue-500 focus:outline-none focus:ring-blue-500"
                    placeholder="no_update_for_n_hours"
                  />
                </div>
              </div>
            </div>

            <div>
              <label htmlFor="max_age_hours" className="block text-sm font-medium text-gray-700">
                Max Age (hours)
              </label>
              <input
                type="number"
                id="max_age_hours"
                value={formData.max_age_hours}
                onChange={(e) => setFormData({ ...formData, max_age_hours: parseInt(e.target.value) })}
                className="mt-1 block w-full rounded-md border border-gray-300 px-3 py-2 text-gray-900 focus:border-blue-500 focus:outline-none focus:ring-blue-500"
                min={1}
              />
            </div>

            <div className="border-t pt-4">
              <button
                type="submit"
                disabled={loading}
                className="inline-flex items-center rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
              >
                <Save className="mr-2 h-4 w-4" />
                {loading ? 'Creating...' : 'Create Supervisor'}
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}
