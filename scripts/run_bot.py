#!/usr/bin/env python3
"""Launch the demo pipeline or the dashboard API."""

import argparse
import sys


def main() -> None:
    parser = argparse.ArgumentParser(description="EXPTradeAI launcher")
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("demo", help="Run the demo signal pipeline")
    api_parser = sub.add_parser("api", help="Start the FastAPI dashboard")
    api_parser.add_argument("--host", default="0.0.0.0")
    api_parser.add_argument("--port", type=int, default=8000)
    api_parser.add_argument("--reload", action="store_true")

    args = parser.parse_args()

    if args.command == "demo":
        from exptradeai.scripts.demo_run import main as demo_main
        demo_main()
    elif args.command == "api":
        import uvicorn
        uvicorn.run(
            "exptradeai.ui.dashboard_api:app",
            host=args.host,
            port=args.port,
            reload=args.reload,
        )
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
