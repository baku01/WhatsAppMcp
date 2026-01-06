"""Configuration for WhatsApp MCP server.

This module loads configuration from environment variables with sensible defaults.
"""

import os
import os.path
from typing import Optional

# Default paths
_DEFAULT_BRIDGE_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    '..',
    'whatsapp-bridge'
)

# Database configuration
def get_messages_db_path() -> str:
    """Get the path to the messages database.

    Returns:
        Path to the messages database file.
    """
    return os.path.join(
        os.getenv("STORE_DIR", os.path.join(_DEFAULT_BRIDGE_DIR, "store")),
        "messages.db"
    )


def get_store_dir() -> str:
    """Get the directory for storing session data.

    Returns:
        Path to the store directory.
    """
    return os.path.join(_DEFAULT_BRIDGE_DIR, "store")


# API configuration
def get_api_base_url() -> str:
    """Get the base URL for the WhatsApp bridge API.

    Returns:
        Base URL for the API.
    """
    return os.getenv("WHATSAPP_API_BASE_URL", "http://localhost:8080/api")


def get_api_host() -> str:
    """Get the host for the WhatsApp bridge API.

    Returns:
        API host address.
    """
    return os.getenv("WHATSAPP_API_HOST", "localhost")


def get_api_port() -> int:
    """Get the port for the WhatsApp bridge API.

    Returns:
        API port number.
    """
    return int(os.getenv("WHATSAPP_API_PORT", "8080"))


# Logging configuration
def get_log_level() -> str:
    """Get the logging level.

    Returns:
        Logging level (DEBUG, INFO, WARN, ERROR).
    """
    return os.getenv("LOG_LEVEL", "INFO")


# Legacy configuration constants (for backward compatibility)
MESSAGES_DB_PATH = get_messages_db_path()
WHATSAPP_API_BASE_URL = get_api_base_url()


class Config:
    """Configuration class for WhatsApp MCP server.

    This class provides a centralized way to access configuration values.
    """

    def __init__(self):
        """Initialize configuration from environment variables."""
        self._messages_db_path: Optional[str] = None
        self._api_base_url: Optional[str] = None
        self._log_level: Optional[str] = None

    @property
    def messages_db_path(self) -> str:
        """Get the path to the messages database."""
        if self._messages_db_path is None:
            self._messages_db_path = get_messages_db_path()
        return self._messages_db_path

    @property
    def api_base_url(self) -> str:
        """Get the base URL for the WhatsApp bridge API."""
        if self._api_base_url is None:
            self._api_base_url = get_api_base_url()
        return self._api_base_url

    @property
    def log_level(self) -> str:
        """Get the logging level."""
        if self._log_level is None:
            self._log_level = get_log_level()
        return self._log_level

    def reload(self):
        """Reload configuration from environment variables."""
        self._messages_db_path = None
        self._api_base_url = None
        self._log_level = None


# Global configuration instance
config = Config()
