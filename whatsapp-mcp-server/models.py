"""Data models for WhatsApp MCP server.

This module defines dataclasses for WhatsApp messages, chats, contacts, and related data.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, List, Dict, Any


@dataclass
class Message:
    """Represents a WhatsApp message.

    Attributes:
        timestamp: When the message was sent (can be None)
        sender: JID of the sender (can be None)
        content: Text content of the message (can be None)
        is_from_me: Whether the message was sent by the current user (can be None)
        chat_jid: JID of the chat (can be None)
        id: Unique message ID (can be None)
        chat_name: Optional name of the chat
        media_type: Optional type of media (image, video, audio, document)
    """
    timestamp: Optional[datetime] = None
    sender: Optional[str] = None
    content: Optional[str] = None
    is_from_me: Optional[bool] = None
    chat_jid: Optional[str] = None
    id: Optional[str] = None
    chat_name: Optional[str] = None
    media_type: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert the message to a dictionary.

        Returns:
            Dictionary representation of the message.
        """
        return {
            "id": self.id,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "sender": self.sender,
            "content": self.content,
            "is_from_me": self.is_from_me,
            "chat_jid": self.chat_jid,
            "chat_name": self.chat_name,
            "media_type": self.media_type,
        }


@dataclass
class Chat:
    """Represents a WhatsApp chat (conversation).

    Attributes:
        jid: JID of the chat
        name: Optional name of the chat
        last_message_time: Optional timestamp of the last message
        last_message: Optional content of the last message
        last_sender: Optional sender of the last message
        last_is_from_me: Optional flag indicating if last message was from current user
    """
    jid: str
    name: Optional[str]
    last_message_time: Optional[datetime]
    last_message: Optional[str] = None
    last_sender: Optional[str] = None
    last_is_from_me: Optional[bool] = None

    @property
    def is_group(self) -> bool:
        """Determine if chat is a group based on JID pattern.

        Returns:
            True if the chat is a group, False otherwise.
        """
        return self.jid.endswith("@g.us")

    @property
    def is_broadcast(self) -> bool:
        """Determine if chat is a broadcast list based on JID pattern.

        Returns:
            True if the chat is a broadcast list, False otherwise.
        """
        return self.jid.endswith("@broadcast")

    def to_dict(self) -> Dict[str, Any]:
        """Convert the chat to a dictionary.

        Returns:
            Dictionary representation of the chat.
        """
        return {
            "jid": self.jid,
            "name": self.name,
            "last_message_time": self.last_message_time.isoformat() if self.last_message_time else None,
            "last_message": self.last_message,
            "last_sender": self.last_sender,
            "last_is_from_me": self.last_is_from_me,
            "is_group": self.is_group,
            "is_broadcast": self.is_broadcast,
        }


@dataclass
class Contact:
    """Represents a WhatsApp contact.

    Attributes:
        phone_number: Phone number of the contact
        name: Optional name of the contact
        jid: JID of the contact
    """
    phone_number: str
    name: Optional[str]
    jid: str

    def to_dict(self) -> Dict[str, Any]:
        """Convert the contact to a dictionary.

        Returns:
            Dictionary representation of the contact.
        """
        return {
            "phone_number": self.phone_number,
            "name": self.name,
            "jid": self.jid,
        }


@dataclass
class MessageContext:
    """Represents the context around a specific message.

    Attributes:
        message: The target message
        before: Messages before the target message
        after: Messages after the target message
    """
    message: Message
    before: List[Message] = field(default_factory=list)
    after: List[Message] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert the message context to a dictionary.

        Returns:
            Dictionary representation of the message context.
        """
        return {
            "message": self.message.to_dict(),
            "before": [msg.to_dict() for msg in self.before],
            "after": [msg.to_dict() for msg in self.after],
        }


@dataclass
class SendMessageRequest:
    """Request model for sending a message.

    Attributes:
        recipient: Phone number or JID of the recipient
        message: Text message to send
        media_path: Optional path to media file
    """
    recipient: str
    message: str
    media_path: Optional[str] = None

    def validate(self) -> None:
        """Validate the request.

        Raises:
            ValueError: If the request is invalid.
        """
        if not self.recipient:
            raise ValueError("Recipient is required")
        if not self.message and not self.media_path:
            raise ValueError("Message or media path is required")


@dataclass
class DownloadMediaRequest:
    """Request model for downloading media.

    Attributes:
        message_id: ID of the message containing the media
        chat_jid: JID of the chat containing the message
    """
    message_id: str
    chat_jid: str

    def validate(self) -> None:
        """Validate the request.

        Raises:
            ValueError: If the request is invalid.
        """
        if not self.message_id:
            raise ValueError("Message ID is required")
        if not self.chat_jid:
            raise ValueError("Chat JID is required")


@dataclass
class APIResponse:
    """Standard API response model.

    Attributes:
        success: Whether the request was successful
        message: Optional message describing the result
        data: Optional additional data
    """
    success: bool
    message: Optional[str] = None
    data: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert the response to a dictionary.

        Returns:
            Dictionary representation of the response.
        """
        result: Dict[str, Any] = {
            "success": self.success,
        }
        if self.message:
            result["message"] = self.message
        if self.data:
            result["data"] = self.data
        return result
