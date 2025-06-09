#!/usr/bin/env python3
"""
Web UI Launcher for RedByteAi Warehouse-Vision.

This script properly launches the FastAPI web interface without async event loop conflicts.
Fixes the "RuntimeError: asyncio.run() cannot be called from a running event loop" issue.
"""

import argparse
import asyncio
import sys
from pathlib import Path
from typing import Optional

import uvicorn

# Add project root to Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from redbyte_ai.iface.web_interface import create_web_interface


async def main() -> None:
    """Main async entry point for web interface."""
    parser = argparse.ArgumentParser(
        description="Launch RedByteAi Web Interface",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python scripts/launch_web.py                    # Default: localhost:8000
  python scripts/launch_web.py --port 8080        # Custom port
  python scripts/launch_web.py --config my.yaml   # Custom config
  python scripts/launch_web.py --debug            # Debug mode
        """,
    )
    
    parser.add_argument(
        "--config", "-c",
        type=str,
        help="Path to configuration YAML file"
    )
    parser.add_argument(
        "--host",
        default="0.0.0.0",
        help="Host address to bind to (default: 0.0.0.0)"
    )
    parser.add_argument(
        "--port", "-p",
        type=int,
        default=8000,
        help="Port to bind to (default: 8000)"
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable debug mode with verbose logging"
    )
    parser.add_argument(
        "--test-mode",
        action="store_true",
        help="Run in test mode (starts server briefly then exits)"
    )
    
    args = parser.parse_args()
    
    print(f"Starting RedByteAi Web Interface on {args.host}:{args.port}")
    if args.debug:
        print("Debug mode enabled")
    if args.config:
        print(f"Using config: {args.config}")
    
    # Create web interface
    web_interface = create_web_interface(
        config_path=args.config,
        host=args.host,
        port=args.port,
        debug=args.debug
    )
    
    try:
        # Start the interface components
        await web_interface.start()
        
        if args.test_mode:
            print("Test mode: Web interface started successfully")
            print("Stopping test server...")
            await web_interface.stop()
            print("Test completed successfully")
            return
        
        print(f"Web interface ready at http://{args.host}:{args.port}")
        print(f"Dashboard: http://{args.host}:{args.port}/dashboard")
        print(f"API docs: http://{args.host}:{args.port}/docs")
        print("Press Ctrl+C to stop")
        
        # Start the uvicorn server using async interface
        config = uvicorn.Config(
            app=web_interface.api.app,
            host=args.host,
            port=args.port,
            log_level="info" if args.debug else "warning",
            access_log=args.debug
        )
        
        server = uvicorn.Server(config)
        
        # Run the server
        await server.serve()
            
    except KeyboardInterrupt:
        print("\nShutdown requested...")
    except Exception as e:
        print(f"Failed to start web interface: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
        
    finally:
        await web_interface.stop()
        print("Web interface stopped")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nGoodbye!")
        sys.exit(0)
    except Exception as e:
        print(f"Fatal error: {e}")
        sys.exit(1) 