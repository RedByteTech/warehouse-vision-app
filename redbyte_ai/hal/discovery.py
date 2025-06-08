"""
Network Discovery for Camera Devices.

This module provides functions to discover various types of cameras on the
local network using protocols like ONVIF WS-Discovery and Zeroconf for VAPIX.
"""

import asyncio
import logging
from typing import List, Dict, Any

from zeroconf import ServiceBrowser, Zeroconf, ServiceListener
from wsdiscovery.discovery import ThreadedWSDiscovery
from wsdiscovery import QName

logger = logging.getLogger(__name__)

async def discover_onvif_cameras(timeout: float = 10.0) -> List[Any]:
    """
    Discover ONVIF cameras using Web-Services Discovery.
    
    Args:
        timeout: Time to wait for discovery responses.
        
    Returns:
        A list of discovered ONVIF camera services.
    """
    logger.info("Discovering ONVIF cameras...")
    try:
        wsd = ThreadedWSDiscovery()
        wsd.start()
        
        # Search for ONVIF devices using QName
        onvif_type = QName("http://www.onvif.org/ver10/network/wsdl", "Device")
        services = wsd.searchServices(types=[onvif_type])
        
        # Wait for discovery timeout
        await asyncio.sleep(timeout)
        
        wsd.stop()
        logger.info(f"Found {len(services)} ONVIF cameras")
        return services
    except Exception as e:
        logger.error(f"Error during ONVIF discovery: {e}")
        return []

class AxisDeviceListener(ServiceListener):
    """Listener for Zeroconf to find Axis devices."""
    def __init__(self):
        self.devices = []

    def remove_service(self, zeroconf: Zeroconf, type_: str, name: str) -> None:
        """Called when a service is removed."""
        pass

    def add_service(self, zeroconf: Zeroconf, type_: str, name: str) -> None:
        """Called when a service is added."""
        info = zeroconf.get_service_info(type_, name)
        if info:
            # Get the first IPv4 address
            address = None
            for addr in info.addresses:
                if len(addr) == 4:  # IPv4 address
                    address = ".".join(str(p) for p in addr)
                    break
            
            if address:
                model = info.properties.get(b'model', b'Unknown').decode('utf-8')
                self.devices.append({"host": address, "port": info.port, "model": model})
                logger.info(f"Discovered Axis device: {name} at {address}:{info.port}")

    def update_service(self, zeroconf: Zeroconf, type_: str, name: str) -> None:
        """Called when a service is updated."""
        pass

async def discover_axis_cameras(timeout: float = 10.0) -> List[Dict[str, Any]]:
    """
    Discover Axis cameras using Zeroconf (Bonjour/mDNS).
    
    Args:
        timeout: Time to wait for discovery.
        
    Returns:
        A list of discovered Axis cameras.
    """
    logger.info("Discovering Axis cameras via Zeroconf...")
    zeroconf = Zeroconf()
    listener = AxisDeviceListener()
    
    # Use the updated ServiceBrowser API
    browser = ServiceBrowser(zeroconf, "_axis-video._tcp.local.", listener)
    
    await asyncio.sleep(timeout)
    
    browser.cancel()
    zeroconf.close()
    logger.info(f"Found {len(listener.devices)} Axis cameras")
    return listener.devices

if __name__ == '__main__':
    async def main():
        onvif_devices = await discover_onvif_cameras()
        print("ONVIF Devices:")
        for dev in onvif_devices:
            print(f"  {dev.getEPR()} - {dev.getXAddrs()}")

        axis_devices = await discover_axis_cameras()
        print("\nAxis Devices:")
        for dev in axis_devices:
            print(f"  {dev['host']}:{dev['port']} - {dev['model']}")

    asyncio.run(main()) 