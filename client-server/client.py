from flask import Flask, jsonify
import asyncio
import websockets
import threading

app = Flask(__name__)

# WebSocket endpoint inside docker network
WS_URL = "ws://websocket:8765"

# ---------- WebSocket Client ----------

async def websocket_connect():

    try:
        print("Connecting to websocket...")

        async with websockets.connect(WS_URL) as ws:

            print("Websocket connected ✅")

            # send mock message (simulate voice session start)
            await ws.send("start_voice_session")

            # receive response if any
            try:
                response = await asyncio.wait_for(ws.recv(), timeout=2)
                print("Received:", response)
            except:
                pass

            # keep connection alive for demo
            await asyncio.sleep(5)

        print("Websocket session finished")

    except Exception as e:
        print("Websocket connection error:", e)


# ---------- Async Runner (Flask-safe) ----------

def start_ws_background():
    asyncio.run(websocket_connect())


# ---------- API Endpoint ----------

@app.route("/connect", methods=["POST"])
def connect():

    # Run websocket in background thread
    threading.Thread(target=start_ws_background).start()

    return jsonify({"status": "connection_started"}), 200


# ---------- Server ----------

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
