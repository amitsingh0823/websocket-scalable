# Voice WebSocket Concurrency System (Local Simulation)

## Overview
This project simulates a scalable real-time voice websocket architecture locally using:

- Go (Lambda Trigger + Capacity Dispatcher)
- Python (WebSocket server + Client server)
- Redis (connection pool manager)
- RabbitMQ (queue similar to AWS SQS)
- Docker Compose

## Architecture
Lambda Trigger -> RabbitMQ Queue -> Capacity Dispatcher -> Client Server -> WebSocket Server
