package main

import (
	"bytes"
	"encoding/json"
	"log"
	"net/http"

	"github.com/go-redis/redis/v8"
	"github.com/streadway/amqp"
	"golang.org/x/net/context"
)

var ctx = context.Background()

func main() {
	rdb := redis.NewClient(&redis.Options{
		Addr: "localhost:6380",
	})

	conn, _ := amqp.Dial("amqp://guest:guest@localhost:5673/")
	ch, _ := conn.Channel()
	ch.Qos(
		100, // Prefetch count (max unacked messages)
		0,
		false,
	)

	ch.QueueDeclare("voice_requests", true, false, false, false, nil)

	msgs, _ := ch.Consume("voice_requests", "", false, false, false, false, nil)
	ErrorCount := 0
	for msg := range msgs {

		// Check if there are free instances available before calling client-server
		// This prevents unnecessary calls when capacity is full
		freeCount, err := rdb.SCard(ctx, "websocket:free").Result()
		if err != nil {
			ErrorCount++
		}
		if err != nil || freeCount == 0 {
			// log.Printf("Error checking free instances: %v, requeue: %s, freeCount: %d", err, string(msg.Body), freeCount)
			msg.Nack(false, true)
			continue
		}

		log.Printf("Free instances available: %d, proceeding with dispatch", freeCount)

		// Prepare JSON payload for client-server
		requestData := map[string]interface{}{
			"room":       string(msg.Body), // Use message body as room name
			"request_id": string(msg.Body),
			"message":    string(msg.Body),
		}

		jsonData, err := json.Marshal(requestData)
		if err != nil {
			log.Println("Error marshaling JSON:", err)
			msg.Nack(false, true)
			continue
		}

		// Send POST request to client-server with JSON payload
		resp, err := http.Post("http://localhost:8080/connect", "application/json", bytes.NewBuffer(jsonData))
		if err != nil {
			log.Println("Error calling client-server:", err)
			msg.Nack(false, true)
			continue
		}
		defer resp.Body.Close()

		if resp.StatusCode != http.StatusOK {
			log.Printf("Client-server returned status %d", resp.StatusCode)
			msg.Nack(false, true)
			continue
		}

		log.Println("Dispatched request to client-server, messageBody: ", string(msg.Body))

		// ACK only after success
		msg.Ack(false)
		log.Printf("ErrorCount: %d", ErrorCount)
	}

}
