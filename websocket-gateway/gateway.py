import asyncio
import websockets
import redis
import os
import json
from datetime import datetime

REDIS = redis.Redis(host=os.getenv("REDIS_HOST"), port=6379, decode_responses=True)
MAX_HISTORY_SIZE = 100

def get_instance_url(instance_id):
    """Construct WebSocket URL for a Docker instance"""
    # instance_id is the HOSTNAME (container name) from Docker Compose
    # Format: websocket-scalable-websocket-{n}
    # Use it directly as Docker Compose resolves container names
    return f"ws://{instance_id}:8765"

async def proxy_messages(frontend_ws, instance_ws, room_name):
    """Proxy messages bidirectionally between frontend and instance"""
    async def frontend_to_instance():
        try:
            async for message in frontend_ws:
                # Store message in Redis history
                try:
                    data = json.loads(message)
                    if data.get("type") != "join":  # Don't store join messages
                        history_entry = json.dumps({
                            "message": data.get("message", ""),
                            "sender": data.get("sender", "You"),
                            "timestamp": datetime.now().isoformat(),
                            "type": data.get("type", "chat")
                        })
                        REDIS.lpush(f"room:history:{room_name}", history_entry)
                        REDIS.ltrim(f"room:history:{room_name}", 0, MAX_HISTORY_SIZE - 1)
                except:
                    pass
                
                # Forward to instance
                await instance_ws.send(message)
        except websockets.exceptions.ConnectionClosed:
            pass
    
    async def instance_to_frontend():
        try:
            async for message in instance_ws:
                # Store message in Redis history
                try:
                    data = json.loads(message)
                    if isinstance(data, dict) and data.get("message"):
                        history_entry = json.dumps({
                            "message": data.get("message", ""),
                            "sender": data.get("instance", "System"),
                            "timestamp": data.get("timestamp", datetime.now().isoformat()),
                            "type": data.get("type", "chat")
                        })
                        REDIS.lpush(f"room:history:{room_name}", history_entry)
                        REDIS.ltrim(f"room:history:{room_name}", 0, MAX_HISTORY_SIZE - 1)
                except:
                    pass
                
                # Forward to frontend
                await frontend_ws.send(message)
        except websockets.exceptions.ConnectionClosed:
            pass
    
    # Run both directions concurrently
    await asyncio.gather(
        frontend_to_instance(),
        instance_to_frontend(),
        return_exceptions=True
    )

async def get_conversation_history(room_name):
    """Retrieve conversation history for a room"""
    try:
        history = REDIS.lrange(f"room:history:{room_name}", 0, MAX_HISTORY_SIZE - 1)
        # Reverse to get chronological order (oldest first)
        return [json.loads(msg) for msg in reversed(history)]
    except Exception as e:
        print(f"Error retrieving history for {room_name}: {e}")
        return []

async def handler(frontend_ws, path=None):
    """Handle frontend WebSocket connection"""
    room_name = None
    instance_id = None
    instance_ws = None
    
    try:
        # Wait for initial join message with room name
        initial_message = await asyncio.wait_for(frontend_ws.recv(), timeout=10.0)
        
        try:
            data = json.loads(initial_message)
            room_name = data.get("room")
            if not room_name:
                await frontend_ws.send(json.dumps({"error": "Room name is required"}))
                return
        except json.JSONDecodeError:
            await frontend_ws.send(json.dumps({"error": "Invalid JSON format"}))
            return
        
        print(f"Frontend connected for room: {room_name}")
        
        # Check if room is already active
        existing_instance = REDIS.hget("room:instances", room_name)
        
        if existing_instance:
            # Room is active - retrieve history and connect to existing instance
            print(f"Room {room_name} is active, using instance {existing_instance}")
            
            # Get conversation history
            history = await get_conversation_history(room_name)
            if history:
                history_message = json.dumps({
                    "type": "history",
                    "messages": history
                })
                await frontend_ws.send(history_message)
            
            # Connect to existing instance
            instance_url = get_instance_url(existing_instance)
            try:
                instance_ws = await websockets.connect(instance_url)
                print(f"Connected to existing instance {existing_instance} for room {room_name}")
            except Exception as e:
                print(f"Failed to connect to existing instance {existing_instance}: {e}")
                # Fall through to get new instance
                existing_instance = None
        
        if not existing_instance:
            # Room is new - get available instance
            instance_id = REDIS.spop("websocket:free")
            
            if not instance_id:
                await frontend_ws.send(json.dumps({
                    "error": "No available websocket instances. Maximum capacity reached."
                }))
                return
            
            print(f"Assigned new instance {instance_id} to room {room_name}")
            
            # Assign room to instance
            REDIS.hset("room:instances", room_name, instance_id)
            REDIS.hset("websocket:reserved", instance_id, room_name)
            REDIS.hset("websocket:active", instance_id, "active")
            
            # Connect to instance
            instance_url = get_instance_url(instance_id)
            try:
                instance_ws = await websockets.connect(instance_url, ping_interval=None)
                print(f"Connected to instance {instance_id} for room {room_name}")
            except Exception as e:
                print(f"Failed to connect to instance {instance_id} at {instance_url}: {e}")
                # Release instance back to pool and try next one
                REDIS.hdel("room:instances", room_name)
                REDIS.hdel("websocket:reserved", instance_id)
                REDIS.hdel("websocket:active", instance_id)
                REDIS.sadd("websocket:free", instance_id)
                # Try to get another instance (up to 3 retries)
                for retry in range(3):
                    instance_id = REDIS.spop("websocket:free")
                    if not instance_id:
                        await frontend_ws.send(json.dumps({"error": "No available websocket instances"}))
                        return
                    instance_url = get_instance_url(instance_id)
                    try:
                        instance_ws = await websockets.connect(instance_url, ping_interval=None)
                        print(f"Connected to instance {instance_id} for room {room_name} on retry {retry+1}")
                        # Re-assign with new instance
                        REDIS.hset("room:instances", room_name, instance_id)
                        REDIS.hset("websocket:reserved", instance_id, room_name)
                        REDIS.hset("websocket:active", instance_id, "active")
                        break
                    except Exception as retry_e:
                        print(f"Retry {retry+1} failed for {instance_id}: {retry_e}")
                        REDIS.sadd("websocket:free", instance_id)
                        if retry == 2:
                            await frontend_ws.send(json.dumps({"error": "Failed to connect to any websocket instance"}))
                            return
        else:
            # Set instance_id for cleanup
            instance_id = existing_instance
        
        # Add user to active users set (for tracking)
        user_id = f"user_{datetime.now().timestamp()}"
        REDIS.sadd(f"room:active_users:{room_name}", user_id)
        
        # Send confirmation
        final_instance_id = existing_instance if existing_instance else instance_id
        await frontend_ws.send(json.dumps({
            "type": "connected",
            "room": room_name,
            "instance": final_instance_id
        }))
        
        # Forward the join message to instance
        await instance_ws.send(initial_message)
        
        # Proxy messages bidirectionally
        await proxy_messages(frontend_ws, instance_ws, room_name)
        
    except asyncio.TimeoutError:
        await frontend_ws.send(json.dumps({"error": "Connection timeout"}))
    except websockets.exceptions.ConnectionClosed:
        pass
    except Exception as e:
        print(f"Error in handler: {e}")
        await frontend_ws.send(json.dumps({"error": str(e)}))
    finally:
        # Cleanup
        if instance_ws:
            await instance_ws.close()
        
        if room_name:
            # Remove user from active users
            REDIS.srem(f"room:active_users:{room_name}", user_id if 'user_id' in locals() else "")
            
            # Check if room has no more active users
            active_count = REDIS.scard(f"room:active_users:{room_name}")
            if active_count == 0 and 'instance_id' in locals():
                # Release instance if no users left
                instance_to_release = instance_id
                if instance_to_release:
                    print(f"Releasing instance {instance_to_release} for room {room_name}")
                    REDIS.hdel("room:instances", room_name)
                    REDIS.hdel("websocket:reserved", instance_to_release)
                    REDIS.hdel("websocket:active", instance_to_release)
                    REDIS.sadd("websocket:free", instance_to_release)
        
        print(f"Connection closed for room: {room_name}")

async def main():
    print("WebSocket Gateway starting on port 8765...")
    async with websockets.serve(handler, "0.0.0.0", 8765):
        await asyncio.Future()

if __name__ == "__main__":
    asyncio.run(main())
