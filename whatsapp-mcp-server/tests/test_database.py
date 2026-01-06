import sqlite3
import database

def test_list_chats_empty():
    chats = database.list_chats()
    assert chats == []

def test_list_chats_with_data(setup_db):
    conn = sqlite3.connect(setup_db)
    cursor = conn.cursor()
    cursor.execute("INSERT INTO chats (jid, name, last_message_time) VALUES (?, ?, ?)", 
                   ("123@s.whatsapp.net", "Test User", "2023-01-01 10:00:00"))
    conn.commit()
    conn.close()
    
    chats = database.list_chats()
    assert len(chats) == 1
    assert chats[0].jid == "123@s.whatsapp.net"
    assert chats[0].name == "Test User"

def test_list_messages(setup_db):
    conn = sqlite3.connect(setup_db)
    cursor = conn.cursor()
    cursor.execute("INSERT INTO chats (jid, name, last_message_time) VALUES (?, ?, ?)", 
                   ("123@s.whatsapp.net", "Test User", "2023-01-01 10:00:00"))
    cursor.execute("""
        INSERT INTO messages (id, chat_jid, sender, content, timestamp, is_from_me) 
        VALUES (?, ?, ?, ?, ?, ?)
    """, ("msg1", "123@s.whatsapp.net", "123@s.whatsapp.net", "Hello", "2023-01-01 10:00:00", False))
    conn.commit()
    conn.close()
    
    messages = database.list_messages()
    assert len(messages) == 1
    assert messages[0].content == "Hello"
    assert messages[0].sender == "123@s.whatsapp.net"
    assert messages[0].chat_name == "Test User"
