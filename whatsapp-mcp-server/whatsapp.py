from typing import List, Optional, Tuple
from datetime import datetime
import database
import bridge_client
from models import Message, Chat, Contact, MessageContext

def search_contacts(query: str) -> List[Contact]:
    return database.search_contacts(query)

def list_messages(
    after: Optional[str] = None,
    before: Optional[str] = None,
    sender_phone_number: Optional[str] = None,
    chat_jid: Optional[str] = None,
    query: Optional[str] = None,
    limit: int = 20,
    page: int = 0,
    include_context: bool = False,
    context_before: int = 1,
    context_after: int = 1
) -> List[Message]:
    """Get messages matching the specified criteria with optional context."""
    
    # Convert ISO strings to datetime
    after_dt = None
    if after:
        try:
            after_dt = datetime.fromisoformat(after)
        except ValueError:
            raise ValueError(f"Invalid date format for 'after': {after}. Please use ISO-8601 format.")

    before_dt = None
    if before:
        try:
            before_dt = datetime.fromisoformat(before)
        except ValueError:
            raise ValueError(f"Invalid date format for 'before': {before}. Please use ISO-8601 format.")

    offset = page * limit
    
    messages = database.list_messages(
        after=after_dt,
        before=before_dt,
        sender_phone_number=sender_phone_number,
        chat_jid=chat_jid,
        query=query,
        limit=limit,
        offset=offset
    )
    
    if include_context and messages:
        messages_with_context = []
        for msg in messages:
            if msg.id:
                context = database.get_message_context(msg.id, context_before, context_after)
                if context:
                    messages_with_context.extend(context.before)
                    messages_with_context.append(context.message)
                    messages_with_context.extend(context.after)
        return messages_with_context
        
    return messages

def list_chats(
    query: Optional[str] = None,
    limit: int = 20,
    page: int = 0,
    include_last_message: bool = True,
    sort_by: str = "last_active"
) -> List[Chat]:
    offset = page * limit
    return database.list_chats(
        query_filter=query,
        limit=limit,
        offset=offset,
        include_last_message=include_last_message,
        sort_by=sort_by
    )

def get_chat(chat_jid: str, include_last_message: bool = True) -> Optional[Chat]:
    return database.get_chat(chat_jid, include_last_message)

def get_direct_chat_by_contact(sender_phone_number: str) -> Optional[Chat]:
    return database.get_direct_chat_by_contact(sender_phone_number)

def get_contact_chats(jid: str, limit: int = 20, page: int = 0) -> List[Chat]:
    offset = page * limit
    return database.get_contact_chats(jid, limit, offset)

def get_last_interaction(jid: str) -> Optional[Message]:
    return database.get_last_interaction(jid)

def get_message_context(
    message_id: str,
    before: int = 5,
    after: int = 5
) -> Optional[MessageContext]:
    return database.get_message_context(message_id, before, after)

def send_message(recipient: str, message: str) -> Tuple[bool, str]:
    # Adapting the tuple return to what main.py might expect if we want to keep it simple,
    # but main.py calls this and returns a dict.
    # The original whatsapp.py returned (bool, str).
    # Let's keep that signature for compatibility with how main.py calls it?
    # main.py: success, status_message = whatsapp_send_message(recipient, message)
    return bridge_client.send_message(recipient, message)

def send_file(recipient: str, media_path: str) -> Tuple[bool, str]:
    return bridge_client.send_file(recipient, media_path)

def send_audio_message(recipient: str, media_path: str) -> Tuple[bool, str]:
    return bridge_client.send_audio_message(recipient, media_path)

def download_media(message_id: str, chat_jid: str) -> Optional[str]:
    return bridge_client.download_media(message_id, chat_jid)
