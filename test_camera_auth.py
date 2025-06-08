#!/usr/bin/env python3
"""
Camera authentication and connection test script
"""

import sys
import logging
import asyncio
import aiohttp
from typing import List, Dict, Any

async def test_camera_connection(ip: str, port: int = 80, username: str = None, password: str = None):
    """Test basic HTTP connection to camera"""
    print(f"\n--- Testing connection to {ip}:{port} ---")
    
    # Test basic connectivity
    try:
        timeout = aiohttp.ClientTimeout(total=5)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            url = f"http://{ip}:{port}/"
            print(f"Testing basic HTTP connection to {url}")
            
            async with session.get(url) as response:
                print(f"✓ HTTP Response: {response.status} {response.reason}")
                if response.status == 200:
                    content = await response.text()
                    print(f"  Content length: {len(content)} bytes")
                    if "axis" in content.lower():
                        print("  ✓ Detected AXIS camera")
                
    except Exception as e:
        print(f"❌ Basic connection failed: {e}")
        return False
    
    # Test VAPIX API endpoints
    vapix_endpoints = [
        "/axis-cgi/param.cgi?action=list&group=root.Brand",
        "/axis-cgi/basicdeviceinfo.cgi",
        "/axis-cgi/applications/list.cgi"
    ]
    
    for endpoint in vapix_endpoints:
        try:
            url = f"http://{ip}:{port}{endpoint}"
            print(f"Testing VAPIX endpoint: {endpoint}")
            
            auth = None
            if username and password:
                auth = aiohttp.BasicAuth(username, password)
            
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(url, auth=auth) as response:
                    print(f"  Response: {response.status} {response.reason}")
                    if response.status == 200:
                        content = await response.text()
                        print(f"  ✓ Success - Content: {content[:100]}...")
                    elif response.status == 401:
                        print(f"  ⚠ Authentication required")
                    elif response.status == 404:
                        print(f"  ⚠ Endpoint not found")
                        
        except Exception as e:
            print(f"  ❌ Error: {e}")
    
    return True

async def test_common_credentials(ip: str, port: int = 80):
    """Test common default credentials"""
    print(f"\n--- Testing common credentials for {ip} ---")
    
    common_creds = [
        ("root", "pass"),
        ("root", "root"),
        ("admin", "admin"),
        ("admin", "password"),
        ("admin", ""),
        ("", ""),
        ("root", "a9exegengf73"),  # Your current password
        ("user", "user"),
        ("axis", "axis")
    ]
    
    for username, password in common_creds:
        try:
            print(f"Trying {username}:{password}")
            
            url = f"http://{ip}:{port}/axis-cgi/param.cgi?action=list&group=root.Brand"
            auth = aiohttp.BasicAuth(username, password) if username or password else None
            
            timeout = aiohttp.ClientTimeout(total=3)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(url, auth=auth) as response:
                    if response.status == 200:
                        content = await response.text()
                        print(f"  ✓ SUCCESS with {username}:{password}")
                        print(f"    Response: {content[:200]}...")
                        return username, password
                    elif response.status == 401:
                        print(f"  ❌ Authentication failed")
                    else:
                        print(f"  ⚠ Unexpected response: {response.status}")
                        
        except Exception as e:
            print(f"  ❌ Error: {e}")
    
    print("❌ No working credentials found")
    return None, None

async def main():
    """Main test function"""
    print("=" * 60)
    print("AXIS Camera Authentication & Connection Test")
    print("=" * 60)
    
    # Discovered camera IPs
    cameras = [
        {"ip": "169.254.199.12", "name": "AXIS P3245-LVE", "serial": "ACCC8EFD8B57"},
        {"ip": "169.254.192.239", "name": "AXIS Q6128-E", "serial": "ACCC8EAC2618"},
        {"ip": "169.254.87.65", "name": "AXIS M3105-L", "serial": "ACCC8EB98EFB"}
    ]
    
    working_credentials = {}
    
    for camera in cameras:
        ip = camera["ip"]
        name = camera["name"]
        
        print(f"\n{'='*60}")
        print(f"Testing Camera: {name} ({ip})")
        print(f"{'='*60}")
        
        # Test basic connection
        if await test_camera_connection(ip):
            # Test credentials
            username, password = await test_common_credentials(ip)
            if username is not None:
                working_credentials[ip] = {"username": username, "password": password}
        
        print("\n" + "-" * 60)
    
    # Summary
    print(f"\n{'='*60}")
    print("SUMMARY")
    print(f"{'='*60}")
    
    if working_credentials:
        print("✓ Working credentials found:")
        for ip, creds in working_credentials.items():
            camera_name = next(c["name"] for c in cameras if c["ip"] == ip)
            print(f"  {camera_name} ({ip}): {creds['username']}:{creds['password']}")
    else:
        print("❌ No working credentials found for any camera")
        print("\nTroubleshooting suggestions:")
        print("1. Check if cameras are in setup mode (may need physical reset)")
        print("2. Try accessing camera web interface directly in browser")
        print("3. Check camera documentation for default credentials")
        print("4. Cameras may need initial setup via AXIS Device Manager")

if __name__ == "__main__":
    # Set up logging
    logging.basicConfig(level=logging.WARNING)  # Reduce noise
    
    # Run the test
    asyncio.run(main()) 