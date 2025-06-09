#!/usr/bin/env python3
"""
Test script to run web server briefly and test live dashboard access.
"""

import asyncio
import signal
import sys
import time
from threading import Timer

import uvicorn
from redbyte_ai.iface.web_interface import create_web_interface

# Global variable to control server
server_running = False

def signal_handler(signum, frame):
    """Handle shutdown signal."""
    global server_running
    print("\nShutdown signal received...")
    server_running = False
    sys.exit(0)

def auto_shutdown():
    """Auto-shutdown after 30 seconds."""
    global server_running
    print("Auto-shutdown triggered after 30 seconds")
    server_running = False

async def test_live_dashboard():
    """Test live dashboard by running actual server."""
    global server_running
    
    # Set up signal handler
    signal.signal(signal.SIGINT, signal_handler)
    
    print("Creating web interface...")
    web_interface = create_web_interface(debug=True, port=8001)  # Use port 8001 to avoid conflicts
    
    print("Starting web interface on port 8001...")
    await web_interface.start()
    
    # Set auto-shutdown timer
    Timer(30.0, auto_shutdown).start()
    
    print("=" * 60)
    print("🚀 Web interface is now running!")
    print("Dashboard URL: http://localhost:8001/dashboard")
    print("API docs: http://localhost:8001/docs")
    print("=" * 60)
    print("Test the dashboard in your browser now.")
    print("Server will auto-shutdown in 30 seconds or press Ctrl+C to stop.")
    print("=" * 60)
    
    server_running = True
    
    # Run the server
    config = uvicorn.Config(
        app=web_interface.api.app,
        host="127.0.0.1",
        port=8001,
        log_level="info"
    )
    
    server = uvicorn.Server(config)
    
    try:
        await server.serve()
    except KeyboardInterrupt:
        print("\nKeyboard interrupt received")
    except Exception as e:
        print(f"Server error: {e}")
    finally:
        print("Stopping web interface...")
        await web_interface.stop()
        print("Test completed")

if __name__ == "__main__":
    asyncio.run(test_live_dashboard()) 