#!/usr/bin/env python3
"""Comprehensive test to verify all fixes work correctly."""

import sqlite3
from database import _row_to_message, _row_to_chat, list_chats

def test_comprehensive():
    """Test all the fixes work properly"""
    
    print("Testing sqlite3.Row fixes...")
    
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
            media_type TEXT,
            filename TEXT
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
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, ("msg1", "chat1", "sender1", "Hello World", "2023-01-01T10:00:00", 1, "image", "test.jpg"))
    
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
        print(f"✓ Message conversion successful: {message.id}, {message.content}")
    except Exception as e:
        print(f"✗ Message conversion failed: {e}")
        return False
    
    # Test chat row conversion
    cursor.execute("SELECT * FROM chats LIMIT 1")
    chat_row = cursor.fetchone()
    
    try:
        chat = _row_to_chat(chat_row)
        print(f"✓ Chat conversion successful: {chat.jid}, {chat.name}")
    except Exception as e:
        print(f"✗ Chat conversion failed: {e}")
        return False
    
    # Test list_chats function (this was the original failing function)
    try:
        chats = list_chats()
        print(f"✓ list_chats function works: returned {len(chats)} chats")
    except Exception as e:
        print(f"✗ list_chats function failed: {e}")
        return False
    
    conn.close()
    
    print("\n✓ All comprehensive tests passed!")
    return True

if __name__ == "__main__":
    test_comprehensive()