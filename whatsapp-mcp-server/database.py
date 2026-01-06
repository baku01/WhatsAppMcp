"""Database operations for WhatsApp MCP server.

This module provides functions for querying and manipulating the WhatsApp message database.
"""

import sqlite3
from contextlib import contextmanager
from datetime import datetime
from typing import List, Optional, Tuple

from config import get_messages_db_path
from exceptions import DatabaseError
from models import Chat, Contact, Message, MessageContext


@contextmanager
def get_db_connection(db_path: Optional[str] = None):
    """Context manager for database connections.

    Args:
        db_path: Optional path to the database file. Uses default if not provided.

    Yields:
        A sqlite3 connection with proper cleanup.
    """
    if db_path is None:
        db_path = get_messages_db_path()

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def _row_to_message(row: sqlite3.Row) -> Message:
    """Convert a database row to a Message object.

    Args:
        row: Database row containing message data.

    Returns:
        Message object.
    """
    return Message(
        timestamp=datetime.fromisoformat(row["timestamp"])
        if row["timestamp"]
        else None,
        sender=row["sender"],
        chat_name=row["name"] if "name" in row.keys() else None,
        content=row["content"],
        is_from_me=bool(row["is_from_me"]),
        chat_jid=row["chat_jid"]
        if "chat_jid" in row.keys()
        else (row["jid"] if "jid" in row.keys() else None),
        id=row["id"],
        media_type=row["media_type"] if "media_type" in row.keys() else None,
    )


def _row_to_chat(row: sqlite3.Row) -> Chat:
    """Convert a database row to a Chat object.

    Args:
        row: Database row containing chat data.

    Returns:
        Chat object.
    """
    return Chat(
        jid=row["jid"],
        name=row["name"],
        last_message_time=datetime.fromisoformat(row["last_message_time"])
        if row["last_message_time"]
        else None,
        last_message=row["last_message"] if "last_message" in row.keys() else None,
        last_sender=row["last_sender"] if "last_sender" in row.keys() else None,
        last_is_from_me=bool(row["last_is_from_me"])
        if "last_is_from_me" in row.keys() and row["last_is_from_me"] is not None
        else None,
    )


def _execute_query(
    query: str, params: Tuple = (), db_path: Optional[str] = None
) -> List[sqlite3.Row]:
    """Execute a SELECT query and return all rows.

    Args:
        query: SQL query to execute.
        params: Query parameters.
        db_path: Optional path to the database file.

    Returns:
        List of database rows.

    Raises:
        DatabaseError: If the query fails.
    """
    try:
        with get_db_connection(db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            return cursor.fetchall()
    except sqlite3.Error as e:
        raise DatabaseError(f"Query execution failed: {str(e)}") from e


def get_sender_name(sender_jid: str, db_path: Optional[str] = None) -> str:
    """Get the display name for a sender JID.

    Args:
        sender_jid: JID of the sender.
        db_path: Optional path to the database file.

    Returns:
        Display name or original JID if not found.
    """
    try:
        # First try matching by exact JID
        rows = _execute_query(
            "SELECT name FROM chats WHERE jid = ? LIMIT 1", (sender_jid,), db_path
        )

        if rows and rows[0]["name"]:
            return rows[0]["name"]

        # Extract phone number part for fallback search
        if "@" in sender_jid:
            phone_part = sender_jid.split("@")[0]
        else:
            phone_part = sender_jid

        rows = _execute_query(
            "SELECT name FROM chats WHERE jid LIKE ? LIMIT 1",
            (f"%{phone_part}%",),
            db_path,
        )

        if rows and rows[0]["name"]:
            return rows[0]["name"]

        return sender_jid

    except DatabaseError:
        return sender_jid


def list_messages(
    after: Optional[datetime] = None,
    before: Optional[datetime] = None,
    sender_phone_number: Optional[str] = None,
    chat_jid: Optional[str] = None,
    query: Optional[str] = None,
    limit: int = 20,
    offset: int = 0,
    db_path: Optional[str] = None,
) -> List[Message]:
    """Get messages matching the specified criteria.

    Args:
        after: Optional start date filter.
        before: Optional end date filter.
        sender_phone_number: Optional sender phone number filter.
        chat_jid: Optional chat JID filter.
        query: Optional text search filter.
        limit: Maximum number of results.
        offset: Number of results to skip.
        db_path: Optional path to the database file.

    Returns:
        List of matching messages.
    """
    # Build base query
    query_parts = [
        "SELECT messages.timestamp, messages.sender, chats.name, messages.content,",
        "messages.is_from_me, messages.chat_jid, messages.id, messages.media_type",
        "FROM messages",
        "JOIN chats ON messages.chat_jid = chats.jid",
    ]

    where_clauses = []
    params = []

    # Add filters
    if after:
        where_clauses.append("messages.timestamp > ?")
        params.append(after.isoformat())

    if before:
        where_clauses.append("messages.timestamp < ?")
        params.append(before.isoformat())

    if sender_phone_number:
        where_clauses.append("messages.sender = ?")
        params.append(sender_phone_number)

    if chat_jid:
        where_clauses.append("messages.chat_jid = ?")
        params.append(chat_jid)

    if query:
        where_clauses.append("LOWER(messages.content) LIKE LOWER(?)")
        params.append(f"%{query}%")

    if where_clauses:
        query_parts.append("WHERE " + " AND ".join(where_clauses))

    # Add pagination
    query_parts.append("ORDER BY messages.timestamp DESC")
    query_parts.append("LIMIT ? OFFSET ?")
    params.extend([limit, offset])

    try:
        rows = _execute_query(" ".join(query_parts), tuple(params), db_path)
        return [_row_to_message(row) for row in rows]
    except DatabaseError:
        return []


def get_message_context(
    message_id: str,
    before_count: int = 5,
    after_count: int = 5,
    db_path: Optional[str] = None,
) -> Optional[MessageContext]:
    """Get context around a specific message.

    Args:
        message_id: ID of the target message.
        before_count: Number of messages to retrieve before.
        after_count: Number of messages to retrieve after.
        db_path: Optional path to the database file.

    Returns:
        MessageContext object or None if message not found.
    """
    try:
        # Get the target message
        rows = _execute_query(
            """SELECT messages.timestamp, messages.sender, chats.name, messages.content,
               messages.is_from_me, messages.chat_jid, messages.id, messages.media_type
               FROM messages
               JOIN chats ON messages.chat_jid = chats.jid
               WHERE messages.id = ?""",
            (message_id,),
            db_path,
        )

        if not rows:
            return None

        target_message = _row_to_message(rows[0])
        chat_jid = target_message.chat_jid
        if not target_message.timestamp:
            return None
        timestamp = target_message.timestamp.isoformat()

        # Get messages before
        before_rows = _execute_query(
            """SELECT messages.timestamp, messages.sender, chats.name, messages.content,
               messages.is_from_me, messages.chat_jid, messages.id, messages.media_type
               FROM messages
               JOIN chats ON messages.chat_jid = chats.jid
               WHERE messages.chat_jid = ? AND messages.timestamp < ?
               ORDER BY messages.timestamp DESC
               LIMIT ?""",
            (chat_jid, timestamp, before_count),
            db_path,
        )
        before_messages = [_row_to_message(row) for row in before_rows]
        before_messages.reverse()  # Show in chronological order

        # Get messages after
        after_rows = _execute_query(
            """SELECT messages.timestamp, messages.sender, chats.name, messages.content,
               messages.is_from_me, messages.chat_jid, messages.id, messages.media_type
               FROM messages
               JOIN chats ON messages.chat_jid = chats.jid
               WHERE messages.chat_jid = ? AND messages.timestamp > ?
               ORDER BY messages.timestamp ASC
               LIMIT ?""",
            (chat_jid, timestamp, after_count),
            db_path,
        )
        after_messages = [_row_to_message(row) for row in after_rows]

        return MessageContext(
            message=target_message, before=before_messages, after=after_messages
        )

    except DatabaseError:
        return None


def list_chats(
    query_filter: Optional[str] = None,
    limit: int = 20,
    offset: int = 0,
    include_last_message: bool = True,
    sort_by: str = "last_active",
    db_path: Optional[str] = None,
) -> List[Chat]:
    """Get chats matching the specified criteria.

    Args:
        query_filter: Optional search filter for name or JID.
        limit: Maximum number of results.
        offset: Number of results to skip.
        include_last_message: Whether to include the last message.
        sort_by: Field to sort by ("last_active" or "name").
        db_path: Optional path to the database file.

    Returns:
        List of matching chats.
    """
    # Build base query
    query_parts = [
        "SELECT chats.jid, chats.name, chats.last_message_time,",
        "messages.content as last_message,",
        "messages.sender as last_sender,",
        "messages.is_from_me as last_is_from_me",
        "FROM chats",
    ]

    if include_last_message:
        query_parts.append(
            "LEFT JOIN messages ON chats.jid = messages.chat_jid "
            "AND chats.last_message_time = messages.timestamp"
        )

    where_clauses = []
    params = []

    if query_filter:
        where_clauses.append("(LOWER(chats.name) LIKE LOWER(?) OR chats.jid LIKE ?)")
        params.extend([f"%{query_filter}%", f"%{query_filter}%"])

    if where_clauses:
        query_parts.append("WHERE " + " AND ".join(where_clauses))

    # Add sorting
    order_by = (
        "chats.last_message_time DESC" if sort_by == "last_active" else "chats.name"
    )
    query_parts.append(f"ORDER BY {order_by}")

    # Add pagination
    query_parts.append("LIMIT ? OFFSET ?")
    params.extend([limit, offset])

    try:
        rows = _execute_query(" ".join(query_parts), tuple(params), db_path)
        return [_row_to_chat(row) for row in rows]
    except DatabaseError:
        return []


def search_contacts(
    query: str, limit: int = 50, db_path: Optional[str] = None
) -> List[Contact]:
    """Search contacts by name or phone number.

    Args:
        query: Search term.
        limit: Maximum number of results.
        db_path: Optional path to the database file.

    Returns:
        List of matching contacts.
    """
    search_pattern = f"%{query}%"

    try:
        rows = _execute_query(
            """SELECT DISTINCT jid, name
               FROM chats
               WHERE (LOWER(name) LIKE LOWER(?) OR LOWER(jid) LIKE LOWER(?))
               AND jid NOT LIKE '%@g.us'
               ORDER BY name, jid
               LIMIT ?""",
            (search_pattern, search_pattern, limit),
            db_path,
        )

        return [
            Contact(
                phone_number=row["jid"].split("@")[0], name=row["name"], jid=row["jid"]
            )
            for row in rows
        ]
    except DatabaseError:
        return []


def get_contact_chats(
    jid: str, limit: int = 20, offset: int = 0, db_path: Optional[str] = None
) -> List[Chat]:
    """Get all chats involving the contact.

    Args:
        jid: JID of the contact.
        limit: Maximum number of results.
        offset: Number of results to skip.
        db_path: Optional path to the database file.

    Returns:
        List of chats involving the contact.
    """
    try:
        rows = _execute_query(
            """SELECT DISTINCT c.jid, c.name, c.last_message_time,
               m.content as last_message, m.sender as last_sender, m.is_from_me as last_is_from_me
               FROM chats c
               JOIN messages m ON c.jid = m.chat_jid
               WHERE m.sender = ? OR c.jid = ?
               ORDER BY c.last_message_time DESC
               LIMIT ? OFFSET ?""",
            (jid, jid, limit, offset),
            db_path,
        )

        return [_row_to_chat(row) for row in rows]
    except DatabaseError:
        return []


def get_last_interaction(jid: str, db_path: Optional[str] = None) -> Optional[Message]:
    """Get most recent message involving the contact.

    Args:
        jid: JID of the contact.
        db_path: Optional path to the database file.

    Returns:
        Most recent message or None if not found.
    """
    try:
        rows = _execute_query(
            """SELECT m.timestamp, m.sender, c.name, m.content, m.is_from_me,
               c.jid as chat_jid, m.id, m.media_type
               FROM messages m
               JOIN chats c ON m.chat_jid = c.jid
               WHERE m.sender = ? OR c.jid = ?
               ORDER BY m.timestamp DESC
               LIMIT 1""",
            (jid, jid),
            db_path,
        )

        if not rows:
            return None

        return _row_to_message(rows[0])

    except DatabaseError:
        return None


def get_chat(
    chat_jid: str, include_last_message: bool = True, db_path: Optional[str] = None
) -> Optional[Chat]:
    """Get chat metadata by JID.

    Args:
        chat_jid: JID of the chat.
        include_last_message: Whether to include the last message.
        db_path: Optional path to the database file.

    Returns:
        Chat object or None if not found.
    """
    query = """
        SELECT c.jid, c.name, c.last_message_time,
        m.content as last_message, m.sender as last_sender, m.is_from_me as last_is_from_me
        FROM chats c
    """

    if include_last_message:
        query += """
            LEFT JOIN messages m ON c.jid = m.chat_jid
            AND c.last_message_time = m.timestamp
        """

    query += " WHERE c.jid = ?"

    try:
        rows = _execute_query(query, (chat_jid,), db_path)

        if not rows:
            return None

        return _row_to_chat(rows[0])

    except DatabaseError:
        return None


def get_direct_chat_by_contact(
    sender_phone_number: str, db_path: Optional[str] = None
) -> Optional[Chat]:
    """Get chat metadata by sender phone number.

    Args:
        sender_phone_number: Phone number to search for.
        db_path: Optional path to the database file.

    Returns:
        Chat object or None if not found.
    """
    try:
        rows = _execute_query(
            """SELECT c.jid, c.name, c.last_message_time,
               m.content as last_message, m.sender as last_sender, m.is_from_me as last_is_from_me
               FROM chats c
               LEFT JOIN messages m ON c.jid = m.chat_jid
               AND c.last_message_time = m.timestamp
               WHERE c.jid LIKE ? AND c.jid NOT LIKE '%@g.us'
               LIMIT 1""",
            (f"%{sender_phone_number}%",),
            db_path,
        )

        if not rows:
            return None

        return _row_to_chat(rows[0])

    except DatabaseError:
        return None
