package main

import (
	"fmt"
	"log"

	"github.com/streadway/amqp"
)

func main() {
	conn, _ := amqp.Dial("amqp://guest:guest@localhost:5672/")
	ch, _ := conn.Channel()

	q, _ := ch.QueueDeclare("voice_requests", true, false, false, false, nil)

	for i := 0; i < 1000; i++ {
		body := fmt.Sprintf("request-%d", i)
		ch.Publish("", q.Name, false, false, amqp.Publishing{
			ContentType: "text/plain",
			Body:        []byte(body),
		})
		log.Println("Sent:", body)
	}
}
