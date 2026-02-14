package main

import (
	"log"
	"net/http"

	"github.com/go-redis/redis/v8"
	"github.com/streadway/amqp"
	"golang.org/x/net/context"
)

var ctx = context.Background()

func main() {
	rdb := redis.NewClient(&redis.Options{
		Addr: "localhost:6379",
	})

	conn, _ := amqp.Dial("amqp://guest:guest@localhost:5672/")
	ch, _ := conn.Channel()
	ch.Qos(
		100, // Prefetch count (max unacked messages)
		0,
		false,
	)

	msgs, _ := ch.Consume("voice_requests", "", false, false, false, false, nil)

	for msg := range msgs {

		instance, err := rdb.SPop(ctx, "websocket:free").Result()

		if err != nil {

			// log.Println("No capacity, requeue:", string(msg.Body))

			// reject + requeue
			msg.Nack(false, true)

			continue
		}

		rdb.HSet(ctx, "websocket:reserved", instance, string(msg.Body))

		http.Post("http://localhost:8080/connect", "application/json", nil)

		log.Println("Dispatched:", instance, " messageBody: ", string(msg.Body))

		// ACK only after success
		msg.Ack(false)
	}
}
