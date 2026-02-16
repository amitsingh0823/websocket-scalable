import asyncio
import websockets
import redis
import os
import json
import random
from datetime import datetime

REDIS = redis.Redis(host=os.getenv("REDIS_HOST"), port=6379)
# Get container name - read from /etc/hostname (set by Docker)
# Format: websocket-scalable-websocket-{n}
try:
    with open('/etc/hostname', 'r') as f:
        HOSTNAME = f.read().strip()
except:
    # Fallback to environment variable or socket hostname
    import socket
    HOSTNAME = os.getenv("HOSTNAME") or socket.gethostname()
INSTANCE_ID = HOSTNAME
print(f"WebSocket instance starting with ID: {INSTANCE_ID}")

async def handler(websocket):
    print("CONNECTED:", INSTANCE_ID)
    REDIS.hset("websocket:active", INSTANCE_ID, "active")
    try:
        # Test: Disconnect after 5 seconds
        async def message_handler():
            async for message in websocket:
                timestamp = datetime.now().isoformat()
                
                # Try to parse as JSON
                try:
                    data = json.loads(message)
                    room = data.get("room", "default")
                    msg_content = data.get("message", message)
                    msg_type = data.get("type", "chat")
                    
                    # Create structured response
                    response = {
                        "room": room,
                        "message": f"Echo From Instance {INSTANCE_ID} : {msg_content}",
                        "timestamp": timestamp,
                        "instance": INSTANCE_ID,
                        "type": msg_type
                    }
                    response_json = json.dumps(response)
                    await websocket.send(response_json)
                    print(f"ECHOED (JSON): Room={room}, Message={msg_content}, Instance={INSTANCE_ID}")
                    
                except json.JSONDecodeError:
                    # Fallback for plain text messages (backward compatibility)
                    echo_message = f"Instance: {INSTANCE_ID}, Time: {timestamp}, Message: {message}"
                    await websocket.send(echo_message)
                    print(f"ECHOED (TEXT): {echo_message}")
        
        # Run message handler with random timeout between 1-30 seconds (for testing)
        timeout_seconds = random.uniform(1.0, 30.0)
        print(f"Connection will timeout after {timeout_seconds:.2f} seconds: {INSTANCE_ID}")
        try:
            await asyncio.wait_for(message_handler(), timeout=timeout_seconds)
        except asyncio.TimeoutError:
            print(f"Connection timeout after {timeout_seconds:.2f} seconds, closing: {INSTANCE_ID}")
            await websocket.close()
                
    except websockets.exceptions.ConnectionClosed:
        pass
    finally:
        REDIS.hdel("websocket:active", INSTANCE_ID)
        REDIS.sadd("websocket:free", INSTANCE_ID)
        print("RELEASED:", INSTANCE_ID)

async def main():
    REDIS.sadd("websocket:free", INSTANCE_ID)
    async with websockets.serve(handler, "0.0.0.0", 8765):
        await asyncio.Future()

asyncio.run(main())
