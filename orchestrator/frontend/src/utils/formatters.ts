import { format, formatDistanceToNow, parseISO } from 'date-fns';
import type { RunStatus } from '../types';

export function formatDate(dateString: string): string {
  return format(parseISO(dateString), 'MMM d, yyyy HH:mm:ss');
}

export function formatRelativeTime(dateString: string): string {
  return formatDistanceToNow(parseISO(dateString), { addSuffix: true });
}

export function formatDuration(seconds: number): string {
  if (seconds < 60) {
    return `${seconds.toFixed(1)}s`;
  }
  if (seconds < 3600) {
    const mins = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    return `${mins}m ${secs}s`;
  }
  const hours = Math.floor(seconds / 3600);
  const mins = Math.floor((seconds % 3600) / 60);
  return `${hours}h ${mins}m`;
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  if (bytes < 1024 * 1024 * 1024) return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
  return `${(bytes / 1024 / 1024 / 1024).toFixed(1)} GB`;
}

export const statusColors: Record<RunStatus, string> = {
  pending: 'bg-gray-100 text-gray-800',
  running: 'bg-blue-100 text-blue-800',
  success: 'bg-green-100 text-green-800',
  failed: 'bg-red-100 text-red-800',
  cancelled: 'bg-yellow-100 text-yellow-800',
  skipped: 'bg-gray-100 text-gray-600',
  retrying: 'bg-orange-100 text-orange-800',
};

export const statusIcons: Record<RunStatus, string> = {
  pending: '○',
  running: '◐',
  success: '●',
  failed: '✕',
  cancelled: '◌',
  skipped: '—',
  retrying: '↻',
};
