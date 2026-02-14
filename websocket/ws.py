import asyncio
import websockets
import redis
import os

REDIS = redis.Redis(host=os.getenv("REDIS_HOST"), port=6379)
INSTANCE_ID = os.getenv("HOSTNAME")

async def handler(websocket):
    print("CONNECTED:", INSTANCE_ID)
    REDIS.hset("websocket:active", INSTANCE_ID, "active")
    await asyncio.sleep(10)
    REDIS.hdel("websocket:active", INSTANCE_ID)
    REDIS.sadd("websocket:free", INSTANCE_ID)
    print("RELEASED:", INSTANCE_ID)

async def main():
    REDIS.sadd("websocket:free", INSTANCE_ID)
    async with websockets.serve(handler, "0.0.0.0", 8765):
        await asyncio.Future()

asyncio.run(main())
