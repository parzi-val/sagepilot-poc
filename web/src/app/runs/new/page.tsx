'use client';

import { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { getSupervisors, createRun, type Supervisor } from '@/lib/api';
import { ArrowLeft, Play } from 'lucide-react';

export default function NewRunPage() {
  const router = useRouter();
  const [supervisors, setSupervisors] = useState<Supervisor[]>([]);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [formData, setFormData] = useState({
    supervisor_id: '',
    order_id: '',
    order_context: '{}',
  });

  useEffect(() => {
    const fetchSupervisors = async () => {
      try {
        const data = await getSupervisors();
        setSupervisors(data);
        if (data.length > 0) {
          setFormData(prev => ({ ...prev, supervisor_id: data[0].id }));
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to fetch supervisors');
      } finally {
        setLoading(false);
      }
    };
    fetchSupervisors();
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);

    try {
      const orderContext = JSON.parse(formData.order_context);
      const run = await createRun({
        supervisor_id: formData.supervisor_id,
        order_id: formData.order_id,
        order_context: orderContext,
      });
      router.push(`/runs/${run.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create run');
    } finally {
      setSubmitting(false);
    }
  };

  const selectedSupervisor = supervisors.find(s => s.id === formData.supervisor_id);

  const sampleOrderContext = {
    customer_id: 'cust_123',
    items: [
      { product_id: 'prod_456', name: 'Widget', quantity: 2, price: 29.99 }
    ],
    shipping_address: {
      street: '123 Main St',
      city: 'San Francisco',
      state: 'CA',
      zip: '94102',
      country: 'USA'
    },
    total_amount: 59.98
  };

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

      {/* Form */}
      <div className="mx-auto max-w-3xl px-4 py-8 sm:px-6 lg:px-8">
        <div className="rounded-lg bg-white shadow">
          <div className="border-b px-6 py-4">
            <h1 className="text-xl font-bold text-gray-900">Start New Run</h1>
            <p className="mt-1 text-sm text-gray-600">Create a new order supervision run</p>
          </div>

          {loading ? (
            <div className="px-6 py-12 text-center">
              <p className="text-gray-500">Loading supervisors...</p>
            </div>
          ) : supervisors.length === 0 ? (
            <div className="px-6 py-12 text-center">
              <p className="text-gray-500">No supervisors available. Create one first.</p>
              <Link
                href="/supervisors/new"
                className="mt-4 inline-flex items-center rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
              >
                Create Supervisor
              </Link>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="px-6 py-4 space-y-6">
              {error && (
                <div className="rounded-md bg-red-50 p-4">
                  <p className="text-sm text-red-700">{error}</p>
                </div>
              )}

              <div>
                <label htmlFor="supervisor_id" className="block text-sm font-medium text-gray-700">
                  Supervisor
                </label>
                <select
                  id="supervisor_id"
                  value={formData.supervisor_id}
                  onChange={(e) => setFormData({ ...formData, supervisor_id: e.target.value })}
                  className="mt-1 block w-full rounded-md border border-gray-300 px-3 py-2 text-gray-900 focus:border-blue-500 focus:outline-none focus:ring-blue-500"
                  required
                >
                  {supervisors.map((s) => (
                    <option key={s.id} value={s.id}>{s.name}</option>
                  ))}
                </select>
                {selectedSupervisor && (
                  <p className="mt-1 text-sm text-gray-500">{selectedSupervisor.base_instruction.substring(0, 100)}...</p>
                )}
              </div>

              <div>
                <label htmlFor="order_id" className="block text-sm font-medium text-gray-700">
                  Order ID
                </label>
                <input
                  type="text"
                  id="order_id"
                  value={formData.order_id}
                  onChange={(e) => setFormData({ ...formData, order_id: e.target.value })}
                  className="mt-1 block w-full rounded-md border border-gray-300 px-3 py-2 text-gray-900 focus:border-blue-500 focus:outline-none focus:ring-blue-500"
                  placeholder="e.g., order_123"
                  required
                />
              </div>

              <div>
                <label htmlFor="order_context" className="block text-sm font-medium text-gray-700">
                  Order Context (JSON)
                </label>
                <textarea
                  id="order_context"
                  value={formData.order_context}
                  onChange={(e) => setFormData({ ...formData, order_context: e.target.value })}
                  rows={10}
                  className="mt-1 block w-full rounded-md border border-gray-300 px-3 py-2 font-mono text-sm text-gray-900 focus:border-blue-500 focus:outline-none focus:ring-blue-500"
                  required
                />
                <button
                  type="button"
                  onClick={() => setFormData({ ...formData, order_context: JSON.stringify(sampleOrderContext, null, 2) })}
                  className="mt-1 text-sm text-blue-600 hover:text-blue-500"
                >
                  Use sample data
                </button>
              </div>

              <div className="border-t pt-4">
                <button
                  type="submit"
                  disabled={submitting}
                  className="inline-flex items-center rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
                >
                  <Play className="mr-2 h-4 w-4" />
                  {submitting ? 'Starting...' : 'Start Run'}
                </button>
              </div>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
