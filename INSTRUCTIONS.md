# Instructions

## 1. Start Services
docker-compose up --build

## 2. Install Go dependencies
go mod init localtest
go get github.com/streadway/amqp
go get github.com/go-redis/redis/v8
go get golang.org/x/net/context

## 3. Run Lambda trigger
go run lambda/trigger.go

## 4. Run dispatcher
go run dispatcher/dispatcher.go

## Expected
- Requests are queued
- Dispatcher allocates websocket capacity
- Redis manages connection pool
