package main

import (
	"context"
	"database/sql"
	"fmt"
	"os"
	"os/signal"
	"syscall"
	"time"

	_ "github.com/mattn/go-sqlite3"
	"github.com/mdp/qrterminal"

	"go.mau.fi/whatsmeow"
	"go.mau.fi/whatsmeow/store/sqlstore"
	"go.mau.fi/whatsmeow/types/events"
	waLog "go.mau.fi/whatsmeow/util/log"
)

func main() {
	// Load configuration
	cfg, err := LoadConfig()
	if err != nil {
		fmt.Fprintf(os.Stderr, "Failed to load configuration: %v\n", err)
		os.Exit(1)
	}

	// Set up logger for our application
	appLogger := NewLogger("Client", cfg.LogLevel, cfg.LogQuiet)
	appLogger.Infof("Starting WhatsApp client...")

	// Create database connection for storing session data
	dbLog := waLog.Stdout("Database", cfg.LogLevel, cfg.LogQuiet)

	// Initialize container for WhatsApp session data
	container, err := sqlstore.New(context.Background(), "sqlite3", cfg.WhatsappDB, dbLog)
	if err != nil {
		appLogger.Errorf("Failed to connect to database: %v", err)
		os.Exit(1)
	}

	// Get device store - This contains session information
	deviceStore, err := container.GetFirstDevice(context.Background())
	if err != nil {
		if err == sql.ErrNoRows {
			// No device exists, create one
			deviceStore = container.NewDevice()
			appLogger.Infof("Created new device")
		} else {
			appLogger.Errorf("Failed to get device: %v", err)
			os.Exit(1)
		}
	}

	// Create client instance with whatsmeow logger
	waLogger := waLog.Stdout("Client", cfg.LogLevel, cfg.LogQuiet)
	client := whatsmeow.NewClient(deviceStore, waLogger)
	if client == nil {
		appLogger.Errorf("Failed to create WhatsApp client")
		os.Exit(1)
	}

	// Initialize message store
	messageStore, err := NewMessageStore(cfg.MessagesDB)
	if err != nil {
		appLogger.Errorf("Failed to initialize message store: %v", err)
		os.Exit(1)
	}
	defer messageStore.Close()

	// Setup event handling for messages and history sync
	client.AddEventHandler(func(evt interface{}) {
		switch v := evt.(type) {
		case *events.Message:
			// Process regular messages
			handleMessage(client, messageStore, v, waLogger)

		case *events.HistorySync:
			// Process history sync events
			handleHistorySync(client, messageStore, v, waLogger)

		case *events.Connected:
			appLogger.Infof("Connected to WhatsApp")

		case *events.LoggedOut:
			appLogger.Warnf("Device logged out, please scan QR code to log in again")
		}
	})

	// Create channel to track connection success
	connected := make(chan bool, 1)

	// Connect to WhatsApp
	if client.Store.ID == nil {
		// No ID stored, this is a new client, need to pair with phone
		qrChan, _ := client.GetQRChannel(context.Background())
		err = client.Connect()
		if err != nil {
			appLogger.Errorf("Failed to connect: %v", err)
			os.Exit(1)
		}

		// Print QR code for pairing with phone
		for evt := range qrChan {
			if evt.Event == "code" {
				fmt.Println("\nScan this QR code with your WhatsApp app:")
				qrterminal.GenerateHalfBlock(evt.Code, qrterminal.L, os.Stdout)
			} else if evt.Event == "success" {
				connected <- true
				break
			}
		}

		// Wait for connection
		select {
		case <-connected:
			fmt.Println("\nSuccessfully connected and authenticated!")
		case <-time.After(time.Duration(cfg.QRTimeoutSeconds) * time.Second):
			appLogger.Errorf("Timeout waiting for QR code scan")
			os.Exit(1)
		}
	} else {
		// Already logged in, just connect
		err = client.Connect()
		if err != nil {
			appLogger.Errorf("Failed to connect: %v", err)
			os.Exit(1)
		}
		connected <- true
	}

	// Wait a moment for connection to stabilize
	time.Sleep(2 * time.Second)

	if !client.IsConnected() {
		appLogger.Errorf("Failed to establish stable connection")
		os.Exit(1)
	}

	fmt.Println("\n✓ Connected to WhatsApp!")

	// Start REST API server
	startRESTServer(client, messageStore, cfg)

	// Create a channel to keep the main goroutine alive
	exitChan := make(chan os.Signal, 1)
	signal.Notify(exitChan, syscall.SIGINT, syscall.SIGTERM)

	fmt.Printf("REST server is running on %s. Press Ctrl+C to disconnect and exit.\n", cfg.GetServerAddr())

	// Wait for termination signal
	<-exitChan

	fmt.Println("Disconnecting...")
	// Disconnect client
	client.Disconnect()
}