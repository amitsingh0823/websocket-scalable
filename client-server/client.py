from flask import Flask, send_from_directory, request, jsonify
import os
import asyncio
import websockets
import threading
import json

app = Flask(__name__, static_folder=None)

# Path to frontend directory
# In Docker, frontend is copied to ./frontend relative to /app
# For local development, it's ../frontend relative to this file
if os.path.exists('frontend'):
    FRONTEND_DIR = 'frontend'
else:
    FRONTEND_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'frontend')

# ---------- Frontend Routes ----------

@app.route("/")
def index():
    """Serve the main frontend page"""
    return send_from_directory(os.path.abspath(FRONTEND_DIR), 'index.html')

@app.route("/static/<path:filename>")
def static_files(filename):
    """Serve static files (CSS, JS) from frontend directory"""
    return send_from_directory(os.path.abspath(FRONTEND_DIR), filename)

# ---------- WebSocket Gateway Connection ----------

# WebSocket gateway URL (Docker network)
GATEWAY_URL = "ws://websocket-gateway:8765"

async def connect_to_gateway(room_name, request_data=None):
    """Connect to WebSocket gateway and handle the session"""
    try:
        print(f"Connecting to gateway for room: {room_name}")
        
        async with websockets.connect(GATEWAY_URL) as ws:
            print(f"Connected to gateway for room: {room_name}")
            
            # Send join message with room name
            join_message = {
                "room": room_name,
                "message": f"Session started for request",
                "type": "join"
            }
            if request_data:
                join_message["data"] = request_data
            
            await ws.send(json.dumps(join_message))
            print(f"Sent join message for room: {room_name}")
            
            # Wait for connection confirmation
            try:
                response = await asyncio.wait_for(ws.recv(), timeout=5.0)
                response_data = json.loads(response)
                print(f"Gateway response: {response_data}")
                
                if response_data.get("type") == "connected":
                    print(f"Successfully connected to room: {room_name}, instance: {response_data.get('instance')}")
                elif response_data.get("error"):
                    print(f"Gateway error: {response_data.get('error')}")
                    return
            except asyncio.TimeoutError:
                print("Timeout waiting for gateway confirmation")
            
            # Keep connection alive and handle messages
            try:
                async for message in ws:
                    try:
                        data = json.loads(message)
                        print(f"Received from gateway: {data}")
                        
                        # Handle different message types
                        if data.get("type") == "history":
                            print(f"Received conversation history: {len(data.get('messages', []))} messages")
                        elif data.get("message"):
                            print(f"Message from instance: {data.get('message')}")
                    except json.JSONDecodeError:
                        print(f"Received non-JSON message: {message}")
            except websockets.exceptions.ConnectionClosed:
                print(f"Gateway connection closed for room: {room_name}")
            
    except Exception as e:
        print(f"Error connecting to gateway for room {room_name}: {e}")

def start_gateway_connection(room_name, request_data=None):
    """Start gateway connection in background thread"""
    asyncio.run(connect_to_gateway(room_name, request_data))

# ---------- API Endpoints ----------

@app.route("/connect", methods=["POST"])
def connect():
    """Connect to WebSocket gateway when triggered by dispatcher"""
    try:
        # Get request data from dispatcher
        data = request.get_json() if request.is_json else {}
        
        # Extract room name from request
        # Use room if provided, otherwise use request_id, or generate from message body
        room_name = data.get("room")
        if not room_name:
            room_name = data.get("request_id")
        if not room_name:
            # Fallback: use message body from queue if available
            room_name = data.get("message", "default_room")
        
        # Get additional request data
        request_data = data.get("data") or data.get("message")
        
        print(f"Received connect request for room: {room_name}")
        
        # Start WebSocket connection to gateway in background thread
        threading.Thread(
            target=start_gateway_connection,
            args=(room_name, request_data),
            daemon=True
        ).start()
        
        return jsonify({
            "status": "connection_started",
            "room": room_name
        }), 200
        
    except Exception as e:
        print(f"Error in /connect endpoint: {e}")
        return jsonify({"error": str(e)}), 500

# ---------- Server ----------

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
