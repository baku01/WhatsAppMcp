"""Custom exceptions for WhatsApp MCP server.

This module defines custom exception classes for better error handling
and more informative error messages.
"""

from typing import Optional, Any


class WhatsAppMCPError(Exception):
    """Base exception for all WhatsApp MCP errors."""

    def __init__(self, message: str, details: Optional[Any] = None):
        """Initialize the exception.

        Args:
            message: Error message.
            details: Optional additional details about the error.
        """
        self.message = message
        self.details = details
        super().__init__(self.message)

    def __str__(self) -> str:
        """Return string representation of the error."""
        if self.details:
            return f"{self.message}: {self.details}"
        return self.message


class DatabaseError(WhatsAppMCPError):
    """Exception raised for database-related errors."""

    pass


class ConfigurationError(WhatsAppMCPError):
    """Exception raised for configuration-related errors."""

    pass


class ValidationError(WhatsAppMCPError):
    """Exception raised for validation errors."""

    pass


class NotFoundError(WhatsAppMCPError):
    """Exception raised when a resource is not found."""

    pass


class APIError(WhatsAppMCPError):
    """Exception raised for API-related errors."""

    def __init__(
        self,
        message: str,
        status_code: Optional[int] = None,
        response_text: Optional[str] = None,
        details: Optional[Any] = None
    ):
        """Initialize the API error.

        Args:
            message: Error message.
            status_code: HTTP status code if applicable.
            response_text: Response text from the API.
            details: Optional additional details about the error.
        """
        self.status_code = status_code
        self.response_text = response_text
        super().__init__(message, details)

    def __str__(self) -> str:
        """Return string representation of the error."""
        parts = [self.message]
        if self.status_code:
            parts.append(f"HTTP {self.status_code}")
        if self.response_text:
            parts.append(f"Response: {self.response_text}")
        if self.details:
            parts.append(f"Details: {self.details}")
        return " | ".join(parts)


class MediaError(WhatsAppMCPError):
    """Exception raised for media-related errors."""

    pass


class AuthenticationError(WhatsAppMCPError):
    """Exception raised for authentication-related errors."""

    pass


class NetworkError(WhatsAppMCPError):
    """Exception raised for network-related errors."""

    pass


class ConversionError(WhatsAppMCPError):
    """Exception raised for media conversion errors."""

    pass
