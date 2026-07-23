'use client';

import { Run } from '@/lib/api';
import { format } from 'date-fns';
import Link from 'next/link';
import { Clock, CheckCircle, PauseCircle, AlertCircle, Activity } from 'lucide-react';

interface RunCardProps {
  run: Run;
}

export default function RunCard({ run }: RunCardProps) {
  const getStatusIcon = () => {
    switch (run.status) {
      case 'active':
        return <Activity className="h-5 w-5 text-green-600" />;
      case 'completed':
        return <CheckCircle className="h-5 w-5 text-blue-600" />;
      case 'pending':
        return <Clock className="h-5 w-5 text-yellow-600" />;
      case 'interrupted':
        return <PauseCircle className="h-5 w-5 text-orange-600" />;
      default:
        return <AlertCircle className="h-5 w-5 text-gray-600" />;
    }
  };

  const getStatusColor = () => {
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

  const formattedDate = format(new Date(run.created_at), 'MMM d, yyyy HH:mm');

  return (
    <Link
      href={`/runs/${run.id}`}
      className="block px-6 py-4 hover:bg-gray-50 transition-colors"
    >
      <div className="flex items-center justify-between">
        <div className="flex items-center space-x-4">
          {getStatusIcon()}
          <div>
            <div className="flex items-center space-x-2">
              <h3 className="text-sm font-medium text-gray-900">{run.order_id}</h3>
              <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ${getStatusColor()}`}>
                {run.status}
              </span>
              {run.is_interrupted && (
                <span className="inline-flex items-center rounded-full bg-red-100 px-2 py-0.5 text-xs font-medium text-red-800">
                  interrupted
                </span>
              )}
            </div>
            <p className="text-sm text-gray-500">
              Started {formattedDate}
              {run.sleep_until && (
                <span className="ml-3">
                  • Sleeps until {format(new Date(run.sleep_until), 'MMM d, HH:mm')}
                </span>
              )}
            </p>
            <div className="mt-1 flex items-center space-x-4 text-xs text-gray-500">
              <span className="inline-flex items-center">
                <Clock className="mr-1 h-3 w-3" />
                {run.last_agent_run
                  ? `Last run: ${format(new Date(run.last_agent_run), 'MMM d, HH:mm')}`
                  : 'Not run yet'}
              </span>
              {run.memory_summary && run.memory_summary.length > 0 && (
                <span className="truncate max-w-xs">Memory: {run.memory_summary.substring(0, 60)}...</span>
              )}
            </div>
          </div>
        </div>
        <div className="text-sm text-gray-500">
          <div className="text-right">
            <span>View details →</span>
          </div>
        </div>
      </div>
    </Link>
  );
}
