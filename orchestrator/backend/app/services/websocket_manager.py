import asyncio
from typing import Dict, Set, Any
from fastapi import WebSocket
from datetime import datetime
import json
import logging

from app.schemas.websocket import WSMessage, WSMessageType
from app.core.config import settings

logger = logging.getLogger(__name__)


class WebSocketManager:
    def __init__(self):
        # All connected clients
        self._connections: Set[WebSocket] = set()
        # Clients subscribed to specific workflow runs
        self._workflow_subscriptions: Dict[int, Set[WebSocket]] = {}
        # Heartbeat task
        self._heartbeat_task: asyncio.Task = None
        self._running = False

    async def start(self):
        """Start the WebSocket manager."""
        self._running = True
        self._heartbeat_task = asyncio.create_task(self._heartbeat_loop())
        logger.info("WebSocket manager started")

    async def stop(self):
        """Stop the WebSocket manager."""
        self._running = False
        if self._heartbeat_task:
            self._heartbeat_task.cancel()
            try:
                await self._heartbeat_task
            except asyncio.CancelledError:
                pass

        # Close all connections
        for ws in list(self._connections):
            try:
                await ws.close()
            except Exception:
                pass

        self._connections.clear()
        self._workflow_subscriptions.clear()
        logger.info("WebSocket manager stopped")

    async def connect(self, websocket: WebSocket):
        """Accept a new WebSocket connection."""
        await websocket.accept()
        self._connections.add(websocket)
        logger.info(f"WebSocket connected: {len(self._connections)} total connections")

        # Send connected message
        await self._send_to_client(websocket, WSMessage(
            type=WSMessageType.CONNECTED,
            data={"message": "Connected to orchestrator"}
        ))

    def disconnect(self, websocket: WebSocket):
        """Handle WebSocket disconnection."""
        self._connections.discard(websocket)

        # Remove from all subscriptions
        for subscribers in self._workflow_subscriptions.values():
            subscribers.discard(websocket)

        logger.info(f"WebSocket disconnected: {len(self._connections)} total connections")

    def subscribe_to_workflow(self, websocket: WebSocket, workflow_run_id: int):
        """Subscribe a client to workflow run updates."""
        if workflow_run_id not in self._workflow_subscriptions:
            self._workflow_subscriptions[workflow_run_id] = set()
        self._workflow_subscriptions[workflow_run_id].add(websocket)

    def unsubscribe_from_workflow(self, websocket: WebSocket, workflow_run_id: int):
        """Unsubscribe a client from workflow run updates."""
        if workflow_run_id in self._workflow_subscriptions:
            self._workflow_subscriptions[workflow_run_id].discard(websocket)

    async def broadcast(self, message: WSMessage):
        """Broadcast a message to all connected clients."""
        disconnected = []
        for websocket in self._connections:
            try:
                await self._send_to_client(websocket, message)
            except Exception:
                disconnected.append(websocket)

        for ws in disconnected:
            self.disconnect(ws)

    async def broadcast_to_workflow(self, workflow_run_id: int, message: WSMessage):
        """Broadcast a message to clients subscribed to a specific workflow run."""
        message.workflow_run_id = workflow_run_id
        subscribers = self._workflow_subscriptions.get(workflow_run_id, set())

        disconnected = []
        for websocket in subscribers:
            try:
                await self._send_to_client(websocket, message)
            except Exception:
                disconnected.append(websocket)

        for ws in disconnected:
            self.disconnect(ws)

    async def send_task_output(self, workflow_run_id: int, task_run_id: int, stream: str, message: str):
        """Send process output to subscribed clients."""
        await self.broadcast_to_workflow(workflow_run_id, WSMessage(
            type=WSMessageType.PROCESS_OUTPUT,
            task_run_id=task_run_id,
            data={
                "stream": stream,
                "message": message
            }
        ))

    async def send_task_metrics(self, workflow_run_id: int, task_run_id: int, cpu: float, memory: float):
        """Send process metrics to subscribed clients."""
        await self.broadcast_to_workflow(workflow_run_id, WSMessage(
            type=WSMessageType.PROCESS_METRICS,
            task_run_id=task_run_id,
            data={
                "cpu_percent": cpu,
                "memory_mb": memory
            }
        ))

    async def _send_to_client(self, websocket: WebSocket, message: WSMessage):
        """Send a message to a specific client."""
        await websocket.send_json(message.model_dump(mode='json'))

    async def _heartbeat_loop(self):
        """Send periodic heartbeats to keep connections alive."""
        while self._running:
            try:
                await asyncio.sleep(settings.WS_HEARTBEAT_INTERVAL)
                await self.broadcast(WSMessage(
                    type=WSMessageType.HEARTBEAT,
                    data={"timestamp": datetime.utcnow().isoformat()}
                ))
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in heartbeat loop: {e}")

    @property
    def connection_count(self) -> int:
        """Number of connected clients."""
        return len(self._connections)


# Singleton instance
ws_manager = WebSocketManager()
