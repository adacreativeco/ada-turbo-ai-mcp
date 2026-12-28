"""Unified CLI entrypoint for ADA Turbo (MCP stdio/HTTP/SSE + Pixel Office Web Visualizer)."""

from __future__ import annotations

import argparse
import threading

from .paths import ensure_utf8_stdio, load_dotenv_if_present


def main(argv: list[str] | None = None) -> None:
    ensure_utf8_stdio()
    load_dotenv_if_present()

    parser = argparse.ArgumentParser(
        prog="ada-turbo",
        description="ADA Turbo v2.0 — Agency Operating System (MCP Server + Pixel Office Visualizer)",
    )
    parser.add_argument(
        "--web",
        "-w",
        action="store_true",
        help="Start only the interactive Pixel Office Web Visualizer (blocking).",
    )
    parser.add_argument(
        "--no-web",
        action="store_true",
        help="Run MCP server only without starting the background Pixel Office web server.",
    )
    parser.add_argument(
        "--port",
        "-p",
        type=int,
        default=8000,
        help="Port for the Pixel Office web visualizer (default: 8000).",
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Bind host for the web/HTTP server (default: 127.0.0.1 for security).",
    )
    parser.add_argument(
        "--transport",
        choices=("stdio", "streamable-http", "sse"),
        default="stdio",
        help="MCP transport protocol (default: stdio).",
    )
    parser.add_argument(
        "--mcp-port",
        type=int,
        default=8001,
        help="Port for remote MCP HTTP/SSE transport (default: 8001).",
    )

    args = parser.parse_args(argv)

    if args.web:
        from .web_server import run_server

        run_server(port=args.port, auto_port=True, host=args.host, quiet=False)
        return

    # Start background Pixel Office visualizer unless --no-web or remote HTTP transport without web
    if not args.no_web and args.transport == "stdio":
        from .web_server import run_server

        web_thread = threading.Thread(
            target=run_server,
            kwargs={"port": args.port, "auto_port": True, "host": args.host, "quiet": True},
            daemon=True,
            name="ada-web-bg",
        )
        web_thread.start()

    from .mcp_server import main as run_mcp

    run_mcp(transport=args.transport, host=args.host, port=args.mcp_port)


if __name__ == "__main__":
    main()
