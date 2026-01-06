#!/usr/bin/env python3
"""Test script to verify the sqlite3.Row fix works correctly."""

import sqlite3
from database import _row_to_message, _row_to_chat

def test_row_access():
    """Test that the row access methods work correctly without .get()"""
    
    # Create a mock sqlite3.Row object
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    
    # Create test tables
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE messages (
            id TEXT,
            chat_jid TEXT,
            sender TEXT,
            content TEXT,
            timestamp TIMESTAMP,
            is_from_me BOOLEAN,
            media_type TEXT
        )
    """)
    
    cursor.execute("""
        CREATE TABLE chats (
            jid TEXT PRIMARY KEY,
            name TEXT,
            last_message_time TIMESTAMP,
            last_message TEXT,
            last_sender TEXT,
            last_is_from_me BOOLEAN
        )
    """)
    
    # Insert test data
    cursor.execute("""
        INSERT INTO messages 
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, ("msg1", "chat1", "sender1", "Hello World", "2023-01-01T10:00:00", 1, "image"))
    
    cursor.execute("""
        INSERT INTO chats 
        VALUES (?, ?, ?, ?, ?, ?)
    """, ("chat1", "Test Chat", "2023-01-01T10:00:00", "Hello World", "sender1", 1))
    
    conn.commit()
    
    # Test message row conversion
    cursor.execute("SELECT * FROM messages LIMIT 1")
    message_row = cursor.fetchone()
    
    try:
        message = _row_to_message(message_row)
        print(f"✓ Message conversion successful: {message}")
        print(f"  - ID: {message.id}")
        print(f"  - Content: {message.content}")
        print(f"  - Sender: {message.sender}")
        print(f"  - Media Type: {message.media_type}")
    except Exception as e:
        print(f"✗ Message conversion failed: {e}")
        return False
    
    # Test chat row conversion
    cursor.execute("SELECT * FROM chats LIMIT 1")
    chat_row = cursor.fetchone()
    
    try:
        chat = _row_to_chat(chat_row)
        print(f"✓ Chat conversion successful: {chat}")
        print(f"  - JID: {chat.jid}")
        print(f"  - Name: {chat.name}")
        print(f"  - Last Message: {chat.last_message}")
        print(f"  - Last Sender: {chat.last_sender}")
    except Exception as e:
        print(f"✗ Chat conversion failed: {e}")
        return False
    
    conn.close()
    print("\n✓ All tests passed! The sqlite3.Row fix is working correctly.")
    return True

if __name__ == "__main__":
    test_row_access()