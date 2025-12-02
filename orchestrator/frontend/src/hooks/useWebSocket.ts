import { useEffect, useCallback } from 'react';
import { wsService } from '../services/websocket';
import type { WSMessage } from '../types';

export function useWebSocket(handler?: (message: WSMessage) => void) {
  useEffect(() => {
    wsService.connect();

    return () => {
      // Don't disconnect on unmount, keep connection alive
    };
  }, []);

  useEffect(() => {
    if (handler) {
      return wsService.addHandler(handler);
    }
  }, [handler]);

  const subscribe = useCallback((workflowRunId: number) => {
    wsService.subscribe(workflowRunId);
  }, []);

  const unsubscribe = useCallback((workflowRunId: number) => {
    wsService.unsubscribe(workflowRunId);
  }, []);

  return { subscribe, unsubscribe };
}

export default useWebSocket;
