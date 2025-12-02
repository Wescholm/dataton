import { useEffect, useRef, useState } from 'react';
import type { ProcessLog } from '../types';
import { formatDate } from '../utils/formatters';

interface LogViewerProps {
  logs: ProcessLog[];
  loading?: boolean;
  autoScroll?: boolean;
  maxHeight?: string;
}

export default function LogViewer({
  logs,
  loading = false,
  autoScroll = true,
  maxHeight = '400px'
}: LogViewerProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [userScrolled, setUserScrolled] = useState(false);

  useEffect(() => {
    if (autoScroll && !userScrolled && containerRef.current) {
      containerRef.current.scrollTop = containerRef.current.scrollHeight;
    }
  }, [logs, autoScroll, userScrolled]);

  const handleScroll = () => {
    if (!containerRef.current) return;
    const { scrollTop, scrollHeight, clientHeight } = containerRef.current;
    const isAtBottom = scrollHeight - scrollTop - clientHeight < 50;
    setUserScrolled(!isAtBottom);
  };

  return (
    <div
      ref={containerRef}
      onScroll={handleScroll}
      className="bg-gray-900 rounded-lg overflow-auto font-mono text-sm"
      style={{ maxHeight }}
    >
      {logs.length === 0 && !loading ? (
        <div className="p-4 text-gray-500 text-center">No logs available</div>
      ) : (
        <div className="p-2">
          {logs.map((log, index) => (
            <div
              key={log.id || index}
              className={`py-0.5 px-2 hover:bg-gray-800 rounded ${
                log.stream === 'stderr' ? 'text-red-400' : 'text-gray-300'
              }`}
            >
              <span className="text-gray-500 mr-2 text-xs">
                {formatDate(log.timestamp).split(' ')[1]}
              </span>
              <span className={`mr-2 text-xs font-medium ${
                log.level === 'ERROR' ? 'text-red-500' :
                log.level === 'WARNING' ? 'text-yellow-500' :
                'text-blue-500'
              }`}>
                [{log.stream}]
              </span>
              <span className="whitespace-pre-wrap break-all">{log.message}</span>
            </div>
          ))}
          {loading && (
            <div className="py-0.5 px-2 text-gray-500 animate-pulse">
              Loading...
            </div>
          )}
        </div>
      )}
    </div>
  );
}
