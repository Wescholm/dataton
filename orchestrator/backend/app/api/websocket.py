from fastapi import APIRouter, WebSocket, WebSocketDisconnect
import json

from app.services.websocket_manager import ws_manager

router = APIRouter()


@router.websocket("")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint for real-time updates."""
    await ws_manager.connect(websocket)

    try:
        while True:
            data = await websocket.receive_text()
            try:
                message = json.loads(data)
                action = message.get("action")

                if action == "subscribe":
                    workflow_run_id = message.get("workflow_run_id")
                    if workflow_run_id:
                        ws_manager.subscribe_to_workflow(websocket, workflow_run_id)
                        await websocket.send_json({
                            "type": "subscribed",
                            "workflow_run_id": workflow_run_id
                        })

                elif action == "unsubscribe":
                    workflow_run_id = message.get("workflow_run_id")
                    if workflow_run_id:
                        ws_manager.unsubscribe_from_workflow(websocket, workflow_run_id)
                        await websocket.send_json({
                            "type": "unsubscribed",
                            "workflow_run_id": workflow_run_id
                        })

                elif action == "ping":
                    await websocket.send_json({"type": "pong"})

            except json.JSONDecodeError:
                await websocket.send_json({
                    "type": "error",
                    "message": "Invalid JSON"
                })

    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
