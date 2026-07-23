import Link from 'next/link';
import { getSupervisors } from '@/lib/api';
import { Settings, PlusCircle } from 'lucide-react';
import { format } from 'date-fns';

// Make this page dynamic - fetch at runtime, not build time
export const dynamic = 'force-dynamic';

export default async function SupervisorsPage() {
  const supervisors = await getSupervisors();

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Navigation */}
      <nav className="border-b bg-white">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="flex h-16 items-center justify-between">
            <Link href="/" className="flex items-center">
              <Settings className="h-8 w-8 text-blue-600" />
              <div className="ml-3">
                <h1 className="text-xl font-bold text-gray-900">Supervisors</h1>
                <p className="text-sm text-gray-500">Order supervision templates</p>
              </div>
            </Link>
            <div className="flex items-center space-x-4">
              <Link
                href="/"
                className="rounded-md px-3 py-2 text-sm font-medium text-gray-700 hover:bg-gray-100"
              >
                Dashboard
              </Link>
              <Link
                href="/supervisors/new"
                className="inline-flex items-center rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
              >
                <PlusCircle className="mr-2 h-4 w-4" />
                New Supervisor
              </Link>
            </div>
          </div>
        </div>
      </nav>

      {/* Content */}
      <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
        {supervisors.length === 0 ? (
          <div className="rounded-lg bg-white p-12 text-center shadow">
            <Settings className="mx-auto h-12 w-12 text-gray-400" />
            <h3 className="mt-4 text-lg font-medium text-gray-900">No supervisors</h3>
            <p className="mt-1 text-sm text-gray-500">Get started by creating a new supervisor template.</p>
            <div className="mt-6">
              <Link
                href="/supervisors/new"
                className="inline-flex items-center rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
              >
                <PlusCircle className="mr-2 h-4 w-4" />
                New Supervisor
              </Link>
            </div>
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            {supervisors.map((supervisor) => (
              <div key={supervisor.id} className="rounded-lg bg-white shadow">
                <div className="border-b px-6 py-4">
                  <div className="flex items-center justify-between">
                    <h3 className="text-lg font-medium text-gray-900">{supervisor.name}</h3>
                    <span className="text-sm text-gray-500">
                      Created {format(new Date(supervisor.created_at), 'MMM d, yyyy')}
                    </span>
                  </div>
                </div>
                <div className="px-6 py-4">
                  <p className="text-sm text-gray-600 line-clamp-2">{supervisor.base_instruction}</p>
                  <div className="mt-4 space-y-2">
                    <div>
                      <p className="text-xs font-medium text-gray-500">AVAILABLE ACTIONS</p>
                      <div className="mt-1 flex flex-wrap gap-1">
                        {supervisor.available_actions.map((action) => (
                          <span
                            key={action}
                            className="inline-flex items-center rounded-md bg-blue-50 px-2 py-1 text-xs font-medium text-blue-700"
                          >
                            {action}
                          </span>
                        ))}
                      </div>
                    </div>
                    <div>
                      <p className="text-xs font-medium text-gray-500">TERMINAL EVENTS</p>
                      <div className="mt-1 flex flex-wrap gap-1">
                        {supervisor.terminal_events.map((event) => (
                          <span
                            key={event}
                            className="inline-flex items-center rounded-md bg-red-50 px-2 py-1 text-xs font-medium text-red-700"
                          >
                            {event}
                          </span>
                        ))}
                      </div>
                    </div>
                  </div>
                </div>
                <div className="border-t bg-gray-50 px-6 py-3">
                  <div className="flex justify-between text-sm">
                    <span className="text-gray-500">Max age: {supervisor.max_age_hours}h</span>
                    <Link
                      href={`/supervisors/${supervisor.id}`}
                      className="font-medium text-blue-600 hover:text-blue-500"
                    >
                      View details →
                    </Link>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
