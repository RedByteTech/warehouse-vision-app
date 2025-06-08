#!/usr/bin/env python3
"""
Simple camera discovery script
"""

import asyncio
import logging
from redbyte_ai.hal.discovery import discover_axis_cameras, discover_onvif_cameras

async def main():
    print("=" * 50)
    print("Camera Discovery Test")
    print("=" * 50)
    
    print("Discovering AXIS cameras...")
    try:
        axis_cameras = await discover_axis_cameras(timeout=10)
        print(f"Found {len(axis_cameras)} AXIS cameras:")
        for i, camera in enumerate(axis_cameras, 1):
            print(f"  {i}. {camera}")
    except Exception as e:
        print(f"AXIS discovery failed: {e}")
    
    print("\nDiscovering ONVIF cameras...")
    try:
        onvif_cameras = await discover_onvif_cameras(timeout=10)
        print(f"Found {len(onvif_cameras)} ONVIF cameras:")
        for i, camera in enumerate(onvif_cameras, 1):
            print(f"  {i}. {camera}")
    except Exception as e:
        print(f"ONVIF discovery failed: {e}")

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main()) 