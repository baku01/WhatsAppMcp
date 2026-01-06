import argparse
import asyncio
import contextlib
import json
import logging
import sys
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator, Dict, List

import anyio
import uvicorn
from mcp.server import Server
from mcp.server.sse import SseServerTransport
from mcp.server.stdio import stdio_server
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from mcp.types import (
    GetPromptResult,
    Prompt,
    PromptArgument,
    PromptMessage,
    ReadResourceResult,
    Resource,
    TextContent,
    TextResourceContents,
    Tool,
)
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Mount, Route
from starlette.types import ASGIApp, Receive, Scope, Send

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("whatsapp-mcp")

from whatsapp import download_media as whatsapp_download_media
from whatsapp import get_chat as whatsapp_get_chat
from whatsapp import get_contact_chats as whatsapp_get_contact_chats
from whatsapp import get_direct_chat_by_contact as whatsapp_get_direct_chat_by_contact
from whatsapp import get_last_interaction as whatsapp_get_last_interaction
from whatsapp import get_message_context as whatsapp_get_message_context
from whatsapp import list_chats as whatsapp_list_chats
from whatsapp import list_messages as whatsapp_list_messages
from whatsapp import search_contacts as whatsapp_search_contacts
from whatsapp import send_audio_message as whatsapp_audio_voice_message
from whatsapp import send_file as whatsapp_send_file
from whatsapp import send_message as whatsapp_send_message


class AlreadySentResponse(Response):
    """A Response that indicates the response was already sent by the ASGI handler."""

    def __init__(self):
        # Initialize with minimal headers - this won't actually be sent
        # because we override __call__ to do nothing
        super().__init__(content=b"", status_code=204)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        # Don't send anything - response was already sent by the ASGI handler
        pass


# Initialize MCP server
app = Server("whatsapp")


def convert_to_dict(obj):
    """Convert dataclass objects to dictionaries for JSON serialization."""
    if hasattr(obj, "to_dict"):
        return obj.to_dict()
    elif hasattr(obj, "__dict__"):
        return obj.__dict__
    elif isinstance(obj, list):
        return [convert_to_dict(item) for item in obj]
    return obj


# --- Tools ---


@app.list_tools()
async def list_tools() -> List[Tool]:
    """List available tools."""
    return [
        Tool(
            name="search_contacts",
            description="Search WhatsApp contacts by name or phone number",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Search term to match against contact names or phone numbers",
                    }
                },
                "required": ["query"],
            },
        ),
        Tool(
            name="list_messages",
            description="Get WhatsApp messages matching specified criteria with optional context",
            inputSchema={
                "type": "object",
                "properties": {
                    "after": {
                        "type": "string",
                        "description": "ISO-8601 formatted string to only return messages after this date",
                    },
                    "before": {
                        "type": "string",
                        "description": "ISO-8601 formatted string to only return messages before this date",
                    },
                    "sender_phone_number": {
                        "type": "string",
                        "description": "Phone number to filter messages by sender",
                    },
                    "chat_jid": {
                        "type": "string",
                        "description": "Chat JID to filter messages by chat",
                    },
                    "query": {
                        "type": "string",
                        "description": "Search term to filter messages by content",
                    },
                    "limit": {
                        "type": "integer",
                        "default": 20,
                        "description": "Maximum number of messages to return",
                    },
                    "page": {
                        "type": "integer",
                        "default": 0,
                        "description": "Page number for pagination",
                    },
                    "include_context": {
                        "type": "boolean",
                        "default": False,
                        "description": "Whether to include messages before and after matches",
                    },
                    "context_before": {
                        "type": "integer",
                        "default": 1,
                        "description": "Number of messages to include before each match",
                    },
                    "context_after": {
                        "type": "integer",
                        "default": 1,
                        "description": "Number of messages to include after each match",
                    },
                },
            },
        ),
        Tool(
            name="list_chats",
            description="Get WhatsApp chats matching specified criteria",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Search term to filter chats by name or JID",
                    },
                    "limit": {
                        "type": "integer",
                        "default": 20,
                        "description": "Maximum number of chats to return",
                    },
                    "page": {
                        "type": "integer",
                        "default": 0,
                        "description": "Page number for pagination",
                    },
                    "include_last_message": {
                        "type": "boolean",
                        "default": True,
                        "description": "Whether to include the last message in each chat",
                    },
                    "sort_by": {
                        "type": "string",
                        "default": "last_active",
                        "enum": ["last_active", "name"],
                        "description": "Field to sort results by",
                    },
                },
            },
        ),
        Tool(
            name="get_chat",
            description="Get WhatsApp chat metadata by JID",
            inputSchema={
                "type": "object",
                "properties": {
                    "chat_jid": {
                        "type": "string",
                        "description": "The JID of the chat to retrieve",
                    },
                    "include_last_message": {
                        "type": "boolean",
                        "default": True,
                        "description": "Whether to include the last message",
                    },
                },
                "required": ["chat_jid"],
            },
        ),
        Tool(
            name="get_direct_chat_by_contact",
            description="Get WhatsApp chat metadata by sender phone number",
            inputSchema={
                "type": "object",
                "properties": {
                    "sender_phone_number": {
                        "type": "string",
                        "description": "The phone number to search for",
                    }
                },
                "required": ["sender_phone_number"],
            },
        ),
        Tool(
            name="get_contact_chats",
            description="Get all WhatsApp chats involving the contact",
            inputSchema={
                "type": "object",
                "properties": {
                    "jid": {
                        "type": "string",
                        "description": "The contact's JID to search for",
                    },
                    "limit": {
                        "type": "integer",
                        "default": 20,
                        "description": "Maximum number of chats to return",
                    },
                    "page": {
                        "type": "integer",
                        "default": 0,
                        "description": "Page number for pagination",
                    },
                },
                "required": ["jid"],
            },
        ),
        Tool(
            name="get_last_interaction",
            description="Get most recent WhatsApp message involving the contact",
            inputSchema={
                "type": "object",
                "properties": {
                    "jid": {
                        "type": "string",
                        "description": "The JID of the contact to search for",
                    }
                },
                "required": ["jid"],
            },
        ),
        Tool(
            name="get_message_context",
            description="Get context around a specific WhatsApp message",
            inputSchema={
                "type": "object",
                "properties": {
                    "message_id": {
                        "type": "string",
                        "description": "The ID of the message to get context for",
                    },
                    "before": {
                        "type": "integer",
                        "default": 5,
                        "description": "Number of messages to include before the target message",
                    },
                    "after": {
                        "type": "integer",
                        "default": 5,
                        "description": "Number of messages to include after the target message",
                    },
                },
                "required": ["message_id"],
            },
        ),
        Tool(
            name="send_message",
            description="Send a WhatsApp message to a person or group. For group chats use the JID.",
            inputSchema={
                "type": "object",
                "properties": {
                    "recipient": {
                        "type": "string",
                        "description": "The recipient - either a phone number with country code but no + or other symbols, or a JID (e.g., '123456789@s.whatsapp.net' or a group JID like '123456789@g.us')",
                    },
                    "message": {
                        "type": "string",
                        "description": "The message text to send",
                    },
                },
                "required": ["recipient", "message"],
            },
        ),
        Tool(
            name="send_file",
            description="Send a file such as a picture, raw audio, video or document via WhatsApp to the specified recipient. For group messages use the JID.",
            inputSchema={
                "type": "object",
                "properties": {
                    "recipient": {
                        "type": "string",
                        "description": "The recipient - either a phone number with country code but no + or other symbols, or a JID (e.g., '123456789@s.whatsapp.net' or a group JID like '123456789@g.us')",
                    },
                    "media_path": {
                        "type": "string",
                        "description": "The absolute path to the media file to send (image, video, document)",
                    },
                },
                "required": ["recipient", "media_path"],
            },
        ),
        Tool(
            name="send_audio_message",
            description="Send any audio file as a WhatsApp audio message to the specified recipient. For group messages use the JID. If it errors due to ffmpeg not being installed, use send_file instead.",
            inputSchema={
                "type": "object",
                "properties": {
                    "recipient": {
                        "type": "string",
                        "description": "The recipient - either a phone number with country code but no + or other symbols, or a JID (e.g., '123456789@s.whatsapp.net' or a group JID like '123456789@g.us')",
                    },
                    "media_path": {
                        "type": "string",
                        "description": "The absolute path to the audio file to send (will be converted to Opus .ogg if it's not a .ogg file)",
                    },
                },
                "required": ["recipient", "media_path"],
            },
        ),
        Tool(
            name="download_media",
            description="Download media from a WhatsApp message and get the local file path",
            inputSchema={
                "type": "object",
                "properties": {
                    "message_id": {
                        "type": "string",
                        "description": "The ID of the message containing the media",
                    },
                    "chat_jid": {
                        "type": "string",
                        "description": "The JID of the chat containing the message",
                    },
                },
                "required": ["message_id", "chat_jid"],
            },
        ),
    ]


@app.call_tool()
async def call_tool(name: str, arguments: Dict[str, Any]) -> List[TextContent]:
    """Handle tool calls."""
    try:
        if name == "search_contacts":
            result = whatsapp_search_contacts(arguments["query"])
            return [TextContent(type="text", text=str(convert_to_dict(result)))]

        elif name == "list_messages":
            result = whatsapp_list_messages(
                after=arguments.get("after"),
                before=arguments.get("before"),
                sender_phone_number=arguments.get("sender_phone_number"),
                chat_jid=arguments.get("chat_jid"),
                query=arguments.get("query"),
                limit=arguments.get("limit", 20),
                page=arguments.get("page", 0),
                include_context=arguments.get("include_context", False),
                context_before=arguments.get("context_before", 1),
                context_after=arguments.get("context_after", 1),
            )
            return [TextContent(type="text", text=str(convert_to_dict(result)))]

        elif name == "list_chats":
            result = whatsapp_list_chats(
                query=arguments.get("query"),
                limit=arguments.get("limit", 20),
                page=arguments.get("page", 0),
                include_last_message=arguments.get("include_last_message", True),
                sort_by=arguments.get("sort_by", "last_active"),
            )
            return [TextContent(type="text", text=str(convert_to_dict(result)))]

        elif name == "get_chat":
            result = whatsapp_get_chat(
                arguments["chat_jid"], arguments.get("include_last_message", True)
            )
            return [TextContent(type="text", text=str(convert_to_dict(result)))]

        elif name == "get_direct_chat_by_contact":
            result = whatsapp_get_direct_chat_by_contact(
                arguments["sender_phone_number"]
            )
            return [TextContent(type="text", text=str(convert_to_dict(result)))]

        elif name == "get_contact_chats":
            result = whatsapp_get_contact_chats(
                arguments["jid"], arguments.get("limit", 20), arguments.get("page", 0)
            )
            return [TextContent(type="text", text=str(convert_to_dict(result)))]

        elif name == "get_last_interaction":
            result = whatsapp_get_last_interaction(arguments["jid"])
            return [TextContent(type="text", text=str(convert_to_dict(result)))]

        elif name == "get_message_context":
            result = whatsapp_get_message_context(
                arguments["message_id"],
                arguments.get("before", 5),
                arguments.get("after", 5),
            )
            return [TextContent(type="text", text=str(convert_to_dict(result)))]

        elif name == "send_message":
            success, status_message = whatsapp_send_message(
                arguments["recipient"], arguments["message"]
            )
            return [
                TextContent(
                    type="text",
                    text=str({"success": success, "message": status_message}),
                )
            ]

        elif name == "send_file":
            success, status_message = whatsapp_send_file(
                arguments["recipient"], arguments["media_path"]
            )
            return [
                TextContent(
                    type="text",
                    text=str({"success": success, "message": status_message}),
                )
            ]

        elif name == "send_audio_message":
            success, status_message = whatsapp_audio_voice_message(
                arguments["recipient"], arguments["media_path"]
            )
            return [
                TextContent(
                    type="text",
                    text=str({"success": success, "message": status_message}),
                )
            ]

        elif name == "download_media":
            file_path = whatsapp_download_media(
                arguments["message_id"], arguments["chat_jid"]
            )
            if file_path:
                return [
                    TextContent(
                        type="text",
                        text=str(
                            {
                                "success": True,
                                "message": "Media downloaded successfully",
                                "file_path": file_path,
                            }
                        ),
                    )
                ]
            else:
                return [
                    TextContent(
                        type="text",
                        text=str(
                            {"success": False, "message": "Failed to download media"}
                        ),
                    )
                ]

        else:
            return [TextContent(type="text", text=f"Unknown tool: {name}")]

    except Exception as e:
        return [TextContent(type="text", text=f"Error: {str(e)}")]


# --- Resources ---


@app.list_resources()
async def list_resources() -> List[Resource]:
    """List available resources."""
    return [
        Resource(
            uri="whatsapp://chats",  # type: ignore[arg-type]
            name="All Chats",
            description="List of all available WhatsApp chats",
            mimeType="application/json",
        )
    ]


@app.read_resource()  # type: ignore[misc]
async def read_resource(uri: str) -> ReadResourceResult:
    """Read a specific resource."""
    uri = str(uri)
    if uri == "whatsapp://chats":
        chats = whatsapp_list_chats(limit=50)
        return ReadResourceResult(
            contents=[  # type: ignore[list-item]
                TextResourceContents(
                    uri=uri,  # type: ignore[arg-type]
                    mimeType="application/json",
                    text=json.dumps(convert_to_dict(chats), default=str),
                )
            ]
        )
    elif uri.startswith("whatsapp://chat/"):
        # Format: whatsapp://chat/{jid}
        jid = uri.replace("whatsapp://chat/", "")
        chat = whatsapp_get_chat(jid)
        if chat:
            return ReadResourceResult(
                contents=[  # type: ignore[list-item]
                    TextResourceContents(
                        uri=uri,  # type: ignore[arg-type]
                        mimeType="application/json",
                        text=json.dumps(convert_to_dict(chat), default=str),
                    )
                ]
            )
        else:
            raise ValueError(f"Chat not found: {jid}")

    raise ValueError(f"Resource not found: {uri}")


# --- Prompts ---


@app.list_prompts()
async def list_prompts() -> List[Prompt]:
    """List available prompts."""
    return [
        Prompt(
            name="summarize_chat",
            description="Summarize the last 50 messages of a chat",
            arguments=[
                PromptArgument(
                    name="chat_jid",
                    description="The JID of the chat to summarize",
                    required=True,
                )
            ],
        )
    ]


@app.get_prompt()
async def get_prompt(
    name: str, arguments: Dict[str, str] | None = None
) -> GetPromptResult:
    """Get a prompt by name."""
    if name == "summarize_chat":
        chat_jid = arguments.get("chat_jid") if arguments else None
        if not chat_jid:
            raise ValueError("chat_jid is required")

        messages = whatsapp_list_messages(chat_jid=chat_jid, limit=50)
        messages_text = json.dumps(convert_to_dict(messages), default=str)

        return GetPromptResult(
            description=f"Summary of chat {chat_jid}",
            messages=[
                PromptMessage(
                    role="user",
                    content=TextContent(
                        type="text",
                        text=f"Please summarize the following WhatsApp chat conversation:\n\n{messages_text}",
                    ),
                )
            ],
        )

    raise ValueError(f"Prompt not found: {name}")


# --- Transports ---


async def run_sse(host: str, port: int):
    """Run the server using SSE transport (Standard MCP over HTTP).

    Following the official MCP SDK SSE example pattern:
    - GET /sse -> SSE connection endpoint
    - POST /messages/ -> Message handling endpoint
    """
    sse = SseServerTransport("/messages/")

    async def handle_sse(request: Request) -> Response:
        """Handle SSE connection requests.

        Per SDK docs: must return Response() after SSE connection ends
        to avoid "TypeError: 'NoneType' object is not callable" error.
        """
        try:
            async with sse.connect_sse(
                request.scope, request.receive, request._send
            ) as streams:
                await app.run(
                    streams[0], streams[1], app.create_initialization_options()
                )
        except Exception as e:
            logger.error(f"Error in SSE connection: {e}")
            raise
        # Return empty response to avoid NoneType error when client disconnects
        return Response()

    async def homepage(request: Request) -> Response:
        return JSONResponse(
            {
                "status": "running",
                "transport": "sse",
                "endpoints": {"sse": "/sse", "messages": "/messages/"},
            }
        )

    # Following the official SDK pattern:
    # - Route for SSE endpoint
    # - Mount for message handling (ASGI app)
    routes = [
        Route("/", endpoint=homepage),
        Route("/sse", endpoint=handle_sse, methods=["GET"]),
        Mount("/messages/", app=sse.handle_post_message),
    ]

    middleware = [
        Middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_methods=["*"],
            allow_headers=["*"],
            expose_headers=["*"],
        )
    ]

    starlette_app = Starlette(routes=routes, middleware=middleware)

    logger.info(f"Starting SSE server on http://{host}:{port}")
    logger.info(f"  SSE endpoint: http://{host}:{port}/sse")
    logger.info(f"  Messages endpoint: http://{host}:{port}/messages/")

    config = uvicorn.Config(
        starlette_app,
        host=host,
        port=port,
        log_level="info",
    )
    server = uvicorn.Server(config)
    await server.serve()


async def run_streamable_http(host: str, port: int):
    """Run the server using Streamable HTTP transport with proper session management."""

    # Create the session manager for handling StreamableHTTP connections
    session_manager = StreamableHTTPSessionManager(
        app=app,
        json_response=True,
        stateless=True,  # Stateless mode for simpler deployment
    )

    @asynccontextmanager
    async def lifespan(starlette_app: Starlette) -> AsyncIterator[None]:
        """Manage the lifecycle of the StreamableHTTP session manager."""
        logger.info("Starting StreamableHTTP session manager...")
        async with session_manager.run():
            logger.info("StreamableHTTP session manager started successfully")
            try:
                yield
            finally:
                logger.info("Shutting down StreamableHTTP session manager...")

    async def handle_mcp_request(request: Request) -> Response:
        """Handle MCP requests via StreamableHTTP.

        Wraps the ASGI handler to work with Starlette Route.
        Returns AlreadySentResponse since the handler sends its own response.
        """
        try:
            await session_manager.handle_request(
                request.scope, request.receive, request._send
            )
        except Exception as e:
            logger.error(f"Error handling StreamableHTTP request: {e}")
            raise
        return AlreadySentResponse()

    async def homepage(request: Request):
        return JSONResponse(
            {
                "status": "running",
                "transport": "streamable-http",
                "endpoints": {"mcp": "/mcp"},
            }
        )

    async def health_check(request: Request):
        return JSONResponse({"status": "healthy"})

    # Use Route instead of Mount to avoid redirect issues
    # Accept GET, POST, DELETE for MCP protocol
    routes = [
        Route("/", endpoint=homepage, methods=["GET"]),
        Route("/health", endpoint=health_check, methods=["GET"]),
        Route("/mcp", endpoint=handle_mcp_request, methods=["GET", "POST", "DELETE"]),
    ]

    middleware = [
        Middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_methods=["*"],
            allow_headers=["*"],
            expose_headers=["mcp-session-id", "*"],
        )
    ]

    starlette_app = Starlette(
        routes=routes,
        middleware=middleware,
        lifespan=lifespan,
    )

    logger.info(f"Starting Streamable HTTP server on http://{host}:{port}")
    logger.info(f"  MCP endpoint: http://{host}:{port}/mcp")
    logger.info(f"  Health check: http://{host}:{port}/health")

    config = uvicorn.Config(
        starlette_app,
        host=host,
        port=port,
        log_level="info",
    )
    server = uvicorn.Server(config)
    await server.serve()


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description="WhatsApp MCP Server")
    parser.add_argument(
        "--transport",
        default="stdio",
        choices=["stdio", "sse", "streamable-http"],
        help="Transport mode (stdio, sse, streamable-http)",
    )
    parser.add_argument("--port", type=int, default=8000, help="Port for SSE/HTTP")
    parser.add_argument("--host", default="0.0.0.0", help="Host for SSE/HTTP")

    args = parser.parse_args()

    if args.transport == "stdio":

        async def run_stdio():
            async with stdio_server() as (read_stream, write_stream):
                await app.run(
                    read_stream, write_stream, app.create_initialization_options()
                )

        try:
            asyncio.run(run_stdio())
        except KeyboardInterrupt:
            logger.info("STDIO server interrupted by user")
        except Exception as e:
            logger.error(f"Error in STDIO server: {e}")
            sys.exit(1)

    elif args.transport == "sse":
        try:
            asyncio.run(run_sse(args.host, args.port))
        except KeyboardInterrupt:
            logger.info("SSE server interrupted by user")
        except Exception as e:
            logger.error(f"Error in SSE server: {e}")
            sys.exit(1)

    elif args.transport == "streamable-http":
        try:
            asyncio.run(run_streamable_http(args.host, args.port))
        except KeyboardInterrupt:
            logger.info("StreamableHTTP server interrupted by user")
        except Exception as e:
            logger.error(f"Error in StreamableHTTP server: {e}")
            sys.exit(1)


if __name__ == "__main__":
    main()
