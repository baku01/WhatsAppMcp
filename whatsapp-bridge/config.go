package main

import (
	"fmt"
	"os"
	"strconv"
)

// Config holds all configuration for the WhatsApp bridge
type Config struct {
	// Server configuration
	ServerPort int
	ServerHost string

	// Database configuration
	StoreDir      string
	MessagesDB    string
	WhatsappDB    string

	// Logging configuration
	LogLevel string
	LogQuiet bool

	// WhatsApp configuration
	QRTimeoutSeconds int
}

// LoadConfig loads configuration from environment variables with sensible defaults
func LoadConfig() (*Config, error) {
	cfg := &Config{
		ServerPort:        getEnvInt("SERVER_PORT", 8080),
		ServerHost:        getEnv("SERVER_HOST", "0.0.0.0"),
		StoreDir:          getEnv("STORE_DIR", "store"),
		MessagesDB:        getEnv("MESSAGES_DB", "file:store/messages.db?_foreign_keys=on"),
		WhatsappDB:        getEnv("WHATSAPP_DB", "file:store/whatsapp.db?_foreign_keys=on"),
		LogLevel:          getEnv("LOG_LEVEL", "INFO"),
		LogQuiet:          getEnvBool("LOG_QUIET", false),
		QRTimeoutSeconds:  getEnvInt("QR_TIMEOUT_SECONDS", 180),
	}

	// Validate configuration
	if cfg.ServerPort < 1 || cfg.ServerPort > 65535 {
		return nil, fmt.Errorf("invalid SERVER_PORT: %d (must be 1-65535)", cfg.ServerPort)
	}

	if cfg.QRTimeoutSeconds < 10 || cfg.QRTimeoutSeconds > 600 {
		return nil, fmt.Errorf("invalid QR_TIMEOUT_SECONDS: %d (must be 10-600)", cfg.QRTimeoutSeconds)
	}

	// Create store directory if it doesn't exist
	if err := os.MkdirAll(cfg.StoreDir, 0755); err != nil {
		return nil, fmt.Errorf("failed to create store directory: %w", err)
	}

	return cfg, nil
}

// getEnv retrieves an environment variable or returns a default value
func getEnv(key, defaultValue string) string {
	if value := os.Getenv(key); value != "" {
		return value
	}
	return defaultValue
}

// getEnvInt retrieves an environment variable as an integer or returns a default value
func getEnvInt(key string, defaultValue int) int {
	if value := os.Getenv(key); value != "" {
		if intVal, err := strconv.Atoi(value); err == nil {
			return intVal
		}
	}
	return defaultValue
}

// getEnvBool retrieves an environment variable as a boolean or returns a default value
func getEnvBool(key string, defaultValue bool) bool {
	if value := os.Getenv(key); value != "" {
		if boolVal, err := strconv.ParseBool(value); err == nil {
			return boolVal
		}
	}
	return defaultValue
}

// GetServerAddr returns the server address string
func (c *Config) GetServerAddr() string {
	return fmt.Sprintf("%s:%d", c.ServerHost, c.ServerPort)
}
