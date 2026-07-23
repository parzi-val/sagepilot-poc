import Link from 'next/link';
import { getRuns } from '@/lib/api';
import RunCard from '@/components/RunCard';
import { Clock, PlusCircle, Activity } from 'lucide-react';

// Make this page dynamic - fetch at runtime, not build time
export const dynamic = 'force-dynamic';

export default async function Home() {
  const runs = await getRuns();

  const activeRuns = runs.filter(r => r.status === 'active');
  const completedRuns = runs.filter(r => r.status === 'completed');

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Navigation */}
      <nav className="border-b bg-white">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="flex h-16 items-center justify-between">
            <div className="flex items-center">
              <Activity className="h-8 w-8 text-blue-600" />
              <div className="ml-3">
                <h1 className="text-xl font-bold text-gray-900">Order Supervisor</h1>
                <p className="text-sm text-gray-500">Long-running AI order supervision</p>
              </div>
            </div>
            <div className="flex items-center space-x-4">
              <Link
                href="/walkthrough"
                className="rounded-md px-3 py-2 text-sm font-medium text-gray-700 hover:bg-gray-100"
              >
                Walkthrough
              </Link>
              <Link
                href="/supervisors"
                className="rounded-md px-3 py-2 text-sm font-medium text-gray-700 hover:bg-gray-100"
              >
                Supervisors
              </Link>
              <Link
                href="/runs/new"
                className="inline-flex items-center rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
              >
                <PlusCircle className="mr-2 h-4 w-4" />
                New Run
              </Link>
            </div>
          </div>
        </div>
      </nav>

      {/* Stats */}
      <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
        <div className="grid grid-cols-1 gap-6 sm:grid-cols-3">
          <div className="rounded-lg bg-white p-6 shadow">
            <div className="flex items-center">
              <Activity className="h-8 w-8 text-blue-600" />
              <div className="ml-4">
                <p className="text-sm font-medium text-gray-600">Active Runs</p>
                <p className="text-3xl font-bold text-gray-900">{activeRuns.length}</p>
              </div>
            </div>
          </div>
          <div className="rounded-lg bg-white p-6 shadow">
            <div className="flex items-center">
              <Clock className="h-8 w-8 text-green-600" />
              <div className="ml-4">
                <p className="text-sm font-medium text-gray-600">Completed</p>
                <p className="text-3xl font-bold text-gray-900">{completedRuns.length}</p>
              </div>
            </div>
          </div>
          <div className="rounded-lg bg-white p-6 shadow">
            <div className="flex items-center">
              <div className="h-8 w-8 rounded-full bg-gray-200 flex items-center justify-center">
                <span className="text-sm font-bold text-gray-700">T</span>
              </div>
              <div className="ml-4">
                <p className="text-sm font-medium text-gray-600">Total Runs</p>
                <p className="text-3xl font-bold text-gray-900">{runs.length}</p>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Runs List */}
      <div className="mx-auto max-w-7xl px-4 pb-12 sm:px-6 lg:px-8">
        <div className="rounded-lg bg-white shadow">
          <div className="border-b px-6 py-4">
            <h2 className="text-lg font-medium text-gray-900">Recent Runs</h2>
            <p className="mt-1 text-sm text-gray-600">All order supervision runs</p>
          </div>
          <div className="divide-y">
            {runs.length === 0 ? (
              <div className="px-6 py-12 text-center">
                <Activity className="mx-auto h-12 w-12 text-gray-400" />
                <h3 className="mt-4 text-sm font-medium text-gray-900">No runs</h3>
                <p className="mt-1 text-sm text-gray-500">Get started by creating a new run.</p>
                <div className="mt-6">
                  <Link
                    href="/runs/new"
                    className="inline-flex items-center rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
                  >
                    <PlusCircle className="mr-2 h-4 w-4" />
                    New Run
                  </Link>
                </div>
              </div>
            ) : (
              runs.slice(0, 10).map((run) => <RunCard key={run.id} run={run} />)
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
