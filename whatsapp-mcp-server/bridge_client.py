"""Bridge client for communicating with the WhatsApp bridge API.

This module provides functions for sending requests to the Go bridge server.
"""

import os
from typing import Tuple, Optional
import requests
import audio
from config import get_api_base_url
from exceptions import (
    ValidationError,
    APIError,
    NetworkError,
    ConversionError,
)


def _validate_recipient(recipient: str) -> None:
    """Validate recipient parameter for sending messages.

    Args:
        recipient: The recipient to validate

    Raises:
        ValidationError: If recipient is invalid
    """
    if not recipient:
        raise ValidationError("Recipient must be provided")


def _validate_media_path(media_path: str) -> None:
    """Validate media path parameter.

    Args:
        media_path: The media path to validate

    Raises:
        ValidationError: If media path is invalid
    """
    if not media_path:
        raise ValidationError("Media path must be provided")
    if not os.path.isfile(media_path):
        raise ValidationError(f"Media file not found: {media_path}")


def _send_request(url: str, payload: dict) -> dict:
    """Send a POST request to the bridge API.

    Args:
        url: The URL to send the request to
        payload: The request payload

    Returns:
        The response JSON as a dictionary

    Raises:
        NetworkError: If the request fails due to network issues
        APIError: If the API returns an error response
    """
    try:
        response = requests.post(url, json=payload, timeout=30)

        if response.status_code == 200:
            return response.json()

        # Handle error responses
        raise APIError(
            message="API request failed",
            status_code=response.status_code,
            response_text=response.text
        )

    except requests.Timeout as e:
        raise NetworkError(f"Request timeout: {str(e)}") from e

    except requests.ConnectionError as e:
        raise NetworkError(f"Connection error: {str(e)}") from e

    except requests.RequestException as e:
        raise NetworkError(f"Request error: {str(e)}") from e


def send_message(recipient: str, message: str) -> Tuple[bool, str]:
    """Send a text message via WhatsApp.

    Args:
        recipient: The recipient phone number or JID
        message: The message text to send

    Returns:
        Tuple of (success, status_message)

    Raises:
        ValidationError: If recipient is invalid
    """
    _validate_recipient(recipient)

    try:
        url = f"{get_api_base_url()}/send"
        payload = {
            "recipient": recipient,
            "message": message,
        }

        result = _send_request(url, payload)
        return result.get("success", False), result.get("message", "Unknown response")

    except (ValidationError, NetworkError, APIError) as e:
        return False, str(e)


def send_file(recipient: str, media_path: str) -> Tuple[bool, str]:
    """Send a file (image, video, document) via WhatsApp.

    Args:
        recipient: The recipient phone number or JID
        media_path: The path to the media file

    Returns:
        Tuple of (success, status_message)

    Raises:
        ValidationError: If recipient or media path is invalid
    """
    _validate_recipient(recipient)
    _validate_media_path(media_path)

    try:
        url = f"{get_api_base_url()}/send"
        payload = {
            "recipient": recipient,
            "media_path": media_path
        }

        result = _send_request(url, payload)
        return result.get("success", False), result.get("message", "Unknown response")

    except (ValidationError, NetworkError, APIError) as e:
        return False, str(e)


def send_audio_message(recipient: str, media_path: str) -> Tuple[bool, str]:
    """Send an audio message via WhatsApp.

    Args:
        recipient: The recipient phone number or JID
        media_path: The path to the audio file (will be converted to Opus .ogg)

    Returns:
        Tuple of (success, status_message)

    Raises:
        ValidationError: If recipient or media path is invalid
        ConversionError: If audio conversion fails
    """
    _validate_recipient(recipient)
    _validate_media_path(media_path)

    try:
        # Convert to Opus OGG if needed
        converted_path = media_path
        if not media_path.endswith(".ogg"):
            try:
                converted_path = audio.convert_to_opus_ogg_temp(media_path)
            except Exception as e:
                raise ConversionError(
                    f"Error converting file to Opus OGG. You likely need to install ffmpeg: {str(e)}"
                ) from e

        url = f"{get_api_base_url()}/send"
        payload = {
            "recipient": recipient,
            "media_path": converted_path
        }

        result = _send_request(url, payload)
        return result.get("success", False), result.get("message", "Unknown response")

    except (ValidationError, ConversionError, NetworkError, APIError) as e:
        return False, str(e)


def download_media(message_id: str, chat_jid: str) -> Optional[str]:
    """Download media from a message and return the local file path.

    Args:
        message_id: The ID of the message containing the media
        chat_jid: The JID of the chat containing the message

    Returns:
        The local file path if download was successful, None otherwise
    """
    try:
        url = f"{get_api_base_url()}/download"
        payload = {
            "message_id": message_id,
            "chat_jid": chat_jid
        }

        result = _send_request(url, payload)

        if result.get("success", False):
            path = result.get("path")
            print(f"Media downloaded successfully: {path}")
            return path
        else:
            print(f"Download failed: {result.get('message', 'Unknown error')}")
            return None

    except (NetworkError, APIError) as e:
        print(f"Error downloading media: {str(e)}")
        return None
