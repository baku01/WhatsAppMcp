package main

import (
	"database/sql"
	"time"

	_ "github.com/mattn/go-sqlite3"
)

// Database handler for storing message history
type MessageStore struct {
	db *sql.DB
}

// NewMessageStore creates a new message store with the given database path
func NewMessageStore(dbPath string) (*MessageStore, error) {
	// Open SQLite database for messages with connection pooling settings
	db, err := sql.Open("sqlite3", dbPath)
	if err != nil {
		return nil, NewDatabaseError("failed to open message database", err)
	}

	// Set connection pool settings for SQLite
	// SQLite doesn't support multiple writers, so we limit to 1 connection
	db.SetMaxOpenConns(1)
	db.SetMaxIdleConns(1)
	db.SetConnMaxLifetime(5 * time.Minute)
	db.SetConnMaxIdleTime(1 * time.Minute)

	// Create tables if they don't exist
	if err := createTables(db); err != nil {
		db.Close()
		return nil, err
	}

	// Verify connection works
	if err := db.Ping(); err != nil {
		db.Close()
		return nil, NewDatabaseError("failed to ping database", err)
	}

	return &MessageStore{db: db}, nil
}

// createTables creates the database schema if it doesn't exist
func createTables(db *sql.DB) error {
	schema := `
		CREATE TABLE IF NOT EXISTS chats (
			jid TEXT PRIMARY KEY,
			name TEXT,
			last_message_time TIMESTAMP
		);

		CREATE TABLE IF NOT EXISTS messages (
			id TEXT,
			chat_jid TEXT,
			sender TEXT,
			content TEXT,
			timestamp TIMESTAMP,
			is_from_me BOOLEAN,
			media_type TEXT,
			filename TEXT,
			url TEXT,
			media_key BLOB,
			file_sha256 BLOB,
			file_enc_sha256 BLOB,
			file_length INTEGER,
			PRIMARY KEY (id, chat_jid),
			FOREIGN KEY (chat_jid) REFERENCES chats(jid)
		);

		-- Create indexes for better query performance
		CREATE INDEX IF NOT EXISTS idx_messages_timestamp ON messages(timestamp DESC);
		CREATE INDEX IF NOT EXISTS idx_messages_sender ON messages(sender);
		CREATE INDEX IF NOT EXISTS idx_chats_last_message_time ON chats(last_message_time DESC);
	`

	_, err := db.Exec(schema)
	if err != nil {
		return NewDatabaseError("failed to create tables", err)
	}

	return nil
}

// Close the database connection
func (store *MessageStore) Close() error {
	if store == nil || store.db == nil {
		return nil
	}
	return store.db.Close()
}

// Store a chat in the database
func (store *MessageStore) StoreChat(jid, name string, lastMessageTime time.Time) error {
	if jid == "" {
		return NewValidationError("chat JID cannot be empty")
	}

	_, err := store.db.Exec(
		"INSERT OR REPLACE INTO chats (jid, name, last_message_time) VALUES (?, ?, ?)",
		jid, name, lastMessageTime,
	)
	if err != nil {
		return NewDatabaseError("failed to store chat", err)
	}

	return nil
}

// StoreMessage stores a message in the database
func (store *MessageStore) StoreMessage(id, chatJID, sender, content string, timestamp time.Time, isFromMe bool,
	mediaType, filename, url string, mediaKey, fileSHA256, fileEncSHA256 []byte, fileLength uint64) error {
	// Validate required fields
	if id == "" {
		return NewValidationError("message ID cannot be empty")
	}
	if chatJID == "" {
		return NewValidationError("chat JID cannot be empty")
	}

	// Only store if there's actual content or media
	if content == "" && mediaType == "" {
		return nil
	}

	_, err := store.db.Exec(
		`INSERT OR REPLACE INTO messages
		(id, chat_jid, sender, content, timestamp, is_from_me, media_type, filename, url, media_key, file_sha256, file_enc_sha256, file_length)
		VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
		id, chatJID, sender, content, timestamp, isFromMe, mediaType, filename, url, mediaKey, fileSHA256, fileEncSHA256, fileLength,
	)
	if err != nil {
		return NewDatabaseError("failed to store message", err)
	}

	return nil
}

// GetMessages retrieves messages from a chat
func (store *MessageStore) GetMessages(chatJID string, limit int) ([]Message, error) {
	if chatJID == "" {
		return nil, NewValidationError("chat JID cannot be empty")
	}
	if limit <= 0 {
		limit = 50 // Default limit
	}

	rows, err := store.db.Query(
		"SELECT sender, content, timestamp, is_from_me, media_type, filename FROM messages WHERE chat_jid = ? ORDER BY timestamp DESC LIMIT ?",
		chatJID, limit,
	)
	if err != nil {
		return nil, NewDatabaseError("failed to query messages", err)
	}
	defer rows.Close()

	var messages []Message
	for rows.Next() {
		var msg Message
		var timestamp time.Time
		err := rows.Scan(&msg.Sender, &msg.Content, &timestamp, &msg.IsFromMe, &msg.MediaType, &msg.Filename)
		if err != nil {
			return nil, NewDatabaseError("failed to scan message row", err)
		}
		msg.Time = timestamp
		messages = append(messages, msg)
	}

	return messages, nil
}

// GetChats retrieves all chats ordered by last message time
func (store *MessageStore) GetChats() (map[string]time.Time, error) {
	rows, err := store.db.Query("SELECT jid, last_message_time FROM chats ORDER BY last_message_time DESC")
	if err != nil {
		return nil, NewDatabaseError("failed to query chats", err)
	}
	defer rows.Close()

	chats := make(map[string]time.Time)
	for rows.Next() {
		var jid string
		var lastMessageTime time.Time
		err := rows.Scan(&jid, &lastMessageTime)
		if err != nil {
			return nil, NewDatabaseError("failed to scan chat row", err)
		}
		chats[jid] = lastMessageTime
	}

	return chats, nil
}

// StoreMediaInfo stores additional media info in the database
func (store *MessageStore) StoreMediaInfo(id, chatJID, url string, mediaKey, fileSHA256, fileEncSHA256 []byte, fileLength uint64) error {
	if id == "" || chatJID == "" {
		return NewValidationError("message ID and chat JID cannot be empty")
	}

	_, err := store.db.Exec(
		"UPDATE messages SET url = ?, media_key = ?, file_sha256 = ?, file_enc_sha256 = ?, file_length = ? WHERE id = ? AND chat_jid = ?",
		url, mediaKey, fileSHA256, fileEncSHA256, fileLength, id, chatJID,
	)
	if err != nil {
		return NewDatabaseError("failed to store media info", err)
	}

	return nil
}

// GetMediaInfo retrieves media info from the database
func (store *MessageStore) GetMediaInfo(id, chatJID string) (string, string, string, []byte, []byte, []byte, uint64, error) {
	if id == "" || chatJID == "" {
		return "", "", "", nil, nil, nil, 0, NewValidationError("message ID and chat JID cannot be empty")
	}

	var mediaType, filename, url string
	var mediaKey, fileSHA256, fileEncSHA256 []byte
	var fileLength uint64

	err := store.db.QueryRow(
		"SELECT media_type, filename, url, media_key, file_sha256, file_enc_sha256, file_length FROM messages WHERE id = ? AND chat_jid = ?",
		id, chatJID,
	).Scan(&mediaType, &filename, &url, &mediaKey, &fileSHA256, &fileEncSHA256, &fileLength)

	if err == sql.ErrNoRows {
		return "", "", "", nil, nil, nil, 0, NewNotFoundError("media not found")
	}
	if err != nil {
		return "", "", "", nil, nil, nil, 0, NewDatabaseError("failed to query media info", err)
	}

	return mediaType, filename, url, mediaKey, fileSHA256, fileEncSHA256, fileLength, nil
}
