#!/usr/bin/env python3
"""
Minimal test script to debug dashboard loading issue.
"""

import asyncio
import logging

from redbyte_ai.iface.web_interface import create_web_interface

async def test_dashboard():
    """Test dashboard functionality directly."""
    
    # Setup logging
    logging.basicConfig(level=logging.INFO)
    
    print("Creating web interface...")
    web_interface = create_web_interface(debug=True)
    
    print("Starting web interface...")
    await web_interface.start()
    
    print("Web interface started successfully!")
    print("Testing dashboard route internally...")
    
    # Test the dashboard route by accessing the FastAPI app directly
    from fastapi.testclient import TestClient
    
    try:
        client = TestClient(web_interface.api.app)
        response = client.get("/dashboard")
        
        print(f"Dashboard response status: {response.status_code}")
        if response.status_code == 200:
            print("Dashboard is accessible!")
            print(f"Content length: {len(response.text)} characters")
            # Print first 500 chars of response
            print("First 500 chars of response:")
            print(response.text[:500])
            print("..." if len(response.text) > 500 else "")
        else:
            print("Dashboard returned error!")
            print(f"Response: {response.text}")
            
    except Exception as e:
        print(f"Error accessing dashboard: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        print("Stopping web interface...")
        await web_interface.stop()
        print("Test completed")

if __name__ == "__main__":
    asyncio.run(test_dashboard()) 