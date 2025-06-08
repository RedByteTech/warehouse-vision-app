"""
Network Device Discovery for PhotoRobot.

This module implements ONVIF WS-Discovery to automatically find compatible cameras
and other devices on the local network.
"""

import asyncio
import socket
import struct
import uuid
import xml.etree.ElementTree as ET
from typing import Dict, Any, List, Optional, TYPE_CHECKING
import logging
import time

try:
    from zeroconf import ServiceBrowser, Zeroconf
    ZEROCONF_AVAILABLE = True
except ImportError:
    ZEROCONF_AVAILABLE = False
    ServiceBrowser = None
    Zeroconf = None

# Type checking imports
if TYPE_CHECKING and ZEROCONF_AVAILABLE:
    from zeroconf import Zeroconf as ZeroconfType
else:
    ZeroconfType = Any

from ..utils.exceptions import (
    DiscoveryError,
    NetworkError,
    NetworkTimeoutError
)

logger = logging.getLogger(__name__)

class OnvifDiscovery:
    """
    ONVIF WS-Discovery implementation for finding cameras on the network.
    
    Uses multicast UDP to discover ONVIF-compliant devices according to
    the WS-Discovery specification.
    """
    
    def __init__(self):
        """Initialize ONVIF discovery."""
        self.multicast_addr = "239.255.255.250"
        self.multicast_port = 3702
        self.discovered_devices: List[Dict[str, Any]] = []
    
    async def discover_onvif_cameras(
        self, 
        timeout_seconds: int = 5,
        interface: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Discover ONVIF cameras on the local network.
        
        Args:
            timeout_seconds: Discovery timeout in seconds
            interface: Network interface to use (None for all interfaces)
        
        Returns:
            List of discovered camera dictionaries with keys:
            - ip_address: Camera IP address
            - xaddrs: ONVIF service endpoints
            - scopes: Device scopes (manufacturer, model, etc.)
            - types: Device types
            - uuid: Device UUID
        
        Raises:
            DiscoveryError: If discovery fails
            NetworkTimeoutError: If discovery times out
        """
        try:
            self.discovered_devices.clear()
            
            logger.info(f"Starting ONVIF discovery (timeout: {timeout_seconds}s)")
            
            # Create discovery socket
            sock = await self._create_multicast_socket(interface)
            
            try:
                # Send probe message
                await self._send_probe_message(sock)
                
                # Listen for responses
                await self._listen_for_responses(sock, timeout_seconds)
                
                logger.info(f"ONVIF discovery completed. Found {len(self.discovered_devices)} devices")
                return self.discovered_devices.copy()
                
            finally:
                sock.close()
                
        except Exception as e:
            if isinstance(e, (DiscoveryError, NetworkTimeoutError)):
                raise
            else:
                raise DiscoveryError(f"ONVIF discovery failed: {e}") from e
    
    async def _create_multicast_socket(self, interface: Optional[str] = None) -> socket.socket:
        """Create and configure multicast UDP socket."""
        try:
            # Create UDP socket
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            
            # Allow socket reuse
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            
            # Set socket to non-blocking
            sock.setblocking(False)
            
            # Bind to any available port
            sock.bind(('', 0))
            
            # Set multicast TTL
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
            
            # Set multicast interface if specified
            if interface:
                sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(interface))
            
            return sock
            
        except Exception as e:
            raise NetworkError(f"Failed to create multicast socket: {e}") from e
    
    async def _send_probe_message(self, sock: socket.socket) -> None:
        """Send WS-Discovery probe message."""
        try:
            # Generate unique message ID
            message_id = str(uuid.uuid4())
            
            # Build SOAP probe message
            probe_xml = self._build_probe_message(message_id)
            
            # Send to multicast address
            dest = (self.multicast_addr, self.multicast_port)
            await asyncio.get_event_loop().run_in_executor(
                None, sock.sendto, probe_xml.encode('utf-8'), dest
            )
            
            logger.debug(f"Sent ONVIF probe message (ID: {message_id})")
            
        except Exception as e:
            raise NetworkError(f"Failed to send probe message: {e}") from e
    
    async def _listen_for_responses(self, sock: socket.socket, timeout_seconds: int) -> None:
        """Listen for probe match responses."""
        try:
            end_time = time.time() + timeout_seconds
            
            while time.time() < end_time:
                try:
                    # Calculate remaining timeout
                    remaining_timeout = end_time - time.time()
                    if remaining_timeout <= 0:
                        break
                    
                    # Wait for data with timeout
                    ready = await asyncio.wait_for(
                        asyncio.get_event_loop().run_in_executor(
                            None, self._socket_ready_for_read, sock
                        ),
                        timeout=min(remaining_timeout, 0.5)
                    )
                    
                    if ready:
                        # Receive data
                        data, addr = await asyncio.get_event_loop().run_in_executor(
                            None, sock.recvfrom, 65536
                        )
                        
                        # Process response
                        await self._process_probe_response(data.decode('utf-8'), addr[0])
                        
                except asyncio.TimeoutError:
                    # Timeout on individual receive - continue listening
                    continue
                except Exception as e:
                    logger.warning(f"Error receiving probe response: {e}")
                    continue
            
        except Exception as e:
            raise NetworkError(f"Error listening for responses: {e}") from e
    
    def _socket_ready_for_read(self, sock: socket.socket) -> bool:
        """Check if socket has data ready to read."""
        try:
            import select
            ready, _, _ = select.select([sock], [], [], 0)
            return bool(ready)
        except Exception:
            return False
    
    async def _process_probe_response(self, response_xml: str, source_ip: str) -> None:
        """Process a probe match response."""
        try:
            # Parse XML response
            root = ET.fromstring(response_xml)
            
            # Extract namespace info
            namespaces = {
                'soap': 'http://www.w3.org/2003/05/soap-envelope',
                'wsa': 'http://www.w3.org/2005/08/addressing',
                'wsd': 'http://docs.oasis-open.org/ws-dd/ns/discovery/2009/01',
                'tdn': 'http://www.onvif.org/ver10/network/wsdl'
            }
            
            # Look for ProbeMatch elements
            probe_matches = root.findall('.//wsd:ProbeMatch', namespaces)
            
            for match in probe_matches:
                device_info = await self._extract_device_info(match, namespaces, source_ip)
                if device_info:
                    # Check if we already have this device
                    existing = False
                    for existing_device in self.discovered_devices:
                        if existing_device['ip_address'] == device_info['ip_address']:
                            existing = True
                            break
                    
                    if not existing:
                        self.discovered_devices.append(device_info)
                        logger.debug(f"Found ONVIF device: {device_info['ip_address']}")
                        
        except ET.ParseError as e:
            logger.debug(f"Failed to parse probe response from {source_ip}: {e}")
        except Exception as e:
            logger.warning(f"Error processing probe response from {source_ip}: {e}")
    
    async def _extract_device_info(
        self, 
        probe_match: ET.Element, 
        namespaces: Dict[str, str],
        source_ip: str
    ) -> Optional[Dict[str, Any]]:
        """Extract device information from ProbeMatch element."""
        try:
            device_info = {
                'ip_address': source_ip,
                'discovery_time': time.time(),
                'xaddrs': [],
                'scopes': [],
                'types': [],
                'uuid': None
            }
            
            # Extract endpoint reference (UUID)
            endpoint_ref = probe_match.find('.//wsa:EndpointReference/wsa:Address', namespaces)
            if endpoint_ref is not None:
                uuid_text = endpoint_ref.text
                if uuid_text and uuid_text.startswith('urn:uuid:'):
                    device_info['uuid'] = uuid_text[9:]  # Remove 'urn:uuid:' prefix
            
            # Extract XAddrs (service endpoints)
            xaddrs_elem = probe_match.find('.//wsd:XAddrs', namespaces)
            if xaddrs_elem is not None and xaddrs_elem.text:
                # XAddrs can contain multiple URLs separated by spaces
                xaddrs = xaddrs_elem.text.strip().split()
                device_info['xaddrs'] = xaddrs
                
                # Extract IP from first XAddr if available
                if xaddrs:
                    first_xaddr = xaddrs[0]
                    # Try to extract IP from URL like "http://192.168.1.100:80/onvif/device_service"
                    try:
                        import urllib.parse
                        parsed = urllib.parse.urlparse(first_xaddr)
                        if parsed.hostname:
                            device_info['ip_address'] = parsed.hostname
                    except Exception:
                        pass  # Keep original source_ip
            
            # Extract Scopes (manufacturer, model, etc.)
            scopes_elem = probe_match.find('.//wsd:Scopes', namespaces)
            if scopes_elem is not None and scopes_elem.text:
                scopes = scopes_elem.text.strip().split()
                device_info['scopes'] = scopes
                
                # Parse scope information
                parsed_scopes = self._parse_scopes(scopes)
                device_info.update(parsed_scopes)
            
            # Extract Types
            types_elem = probe_match.find('.//wsd:Types', namespaces)
            if types_elem is not None and types_elem.text:
                types = types_elem.text.strip().split()
                device_info['types'] = types
            
            # Only return device if it has essential information
            if device_info['xaddrs']:
                return device_info
            else:
                return None
                
        except Exception as e:
            logger.warning(f"Error extracting device info: {e}")
            return None
    
    def _parse_scopes(self, scopes: List[str]) -> Dict[str, str]:
        """Parse ONVIF scopes to extract device information."""
        parsed = {}
        
        for scope in scopes:
            try:
                if scope.startswith('onvif://www.onvif.org/'):
                    # Parse ONVIF-specific scopes
                    scope_part = scope[22:]  # Remove prefix
                    
                    if scope_part.startswith('hardware/'):
                        parsed['hardware'] = scope_part[9:]
                    elif scope_part.startswith('name/'):
                        parsed['name'] = scope_part[5:]
                    elif scope_part.startswith('location/'):
                        parsed['location'] = scope_part[9:]
                    elif scope_part.startswith('type/'):
                        device_type = scope_part[5:]
                        if 'Network_Video_Transmitter' in device_type:
                            parsed['device_type'] = 'Camera'
                        else:
                            parsed['device_type'] = device_type
                
                # Try to extract manufacturer and model from other scope formats
                if '/' in scope:
                    parts = scope.split('/')
                    for i, part in enumerate(parts):
                        if part.lower() in ['mfr', 'manufacturer'] and i + 1 < len(parts):
                            parsed['manufacturer'] = parts[i + 1]
                        elif part.lower() in ['model'] and i + 1 < len(parts):
                            parsed['model'] = parts[i + 1]
                            
            except Exception as e:
                logger.debug(f"Error parsing scope '{scope}': {e}")
        
        return parsed
    
    def _build_probe_message(self, message_id: str) -> str:
        """Build WS-Discovery probe message XML."""
        probe_xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope 
    xmlns:soap="http://www.w3.org/2003/05/soap-envelope" 
    xmlns:wsa="http://www.w3.org/2005/08/addressing" 
    xmlns:wsd="http://docs.oasis-open.org/ws-dd/ns/discovery/2009/01" 
    xmlns:tdn="http://www.onvif.org/ver10/network/wsdl">
    <soap:Header>
        <wsa:Action>http://docs.oasis-open.org/ws-dd/ns/discovery/2009/01/Probe</wsa:Action>
        <wsa:MessageID>urn:uuid:{message_id}</wsa:MessageID>
        <wsa:To>urn:docs-oasis-open-org:ws-dd:ns:discovery:2009:01</wsa:To>
    </soap:Header>
    <soap:Body>
        <wsd:Probe>
            <wsd:Types>tdn:NetworkVideoTransmitter</wsd:Types>
        </wsd:Probe>
    </soap:Body>
</soap:Envelope>'''
        
        return probe_xml

class ZeroconfDiscovery:
    """
    Zeroconf/mDNS discovery for network devices.
    
    Alternative discovery method using Zeroconf/Bonjour for devices
    that advertise services via mDNS.
    """
    
    def __init__(self):
        """Initialize Zeroconf discovery."""
        if not ZEROCONF_AVAILABLE:
            raise ImportError(
                "zeroconf is required for Zeroconf discovery. "
                "Install with: pip install zeroconf"
            )
        
        self.discovered_services: List[Dict[str, Any]] = []
    
    async def discover_services(
        self, 
        service_type: str = "_onvif._tcp.local.",
        timeout_seconds: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Discover services using Zeroconf/mDNS.
        
        Args:
            service_type: Service type to discover (e.g., "_onvif._tcp.local.")
            timeout_seconds: Discovery timeout in seconds
        
        Returns:
            List of discovered services
        
        Raises:
            DiscoveryError: If discovery fails
        """
        try:
            self.discovered_services.clear()
            
            logger.info(f"Starting Zeroconf discovery for {service_type} (timeout: {timeout_seconds}s)")
            
            # Create zeroconf instance
            zeroconf = Zeroconf()
            
            try:
                # Create service browser
                browser = ServiceBrowser(zeroconf, service_type, self)
                
                # Wait for discovery
                await asyncio.sleep(timeout_seconds)
                
                logger.info(f"Zeroconf discovery completed. Found {len(self.discovered_services)} services")
                return self.discovered_services.copy()
                
            finally:
                zeroconf.close()
                
        except Exception as e:
            raise DiscoveryError(f"Zeroconf discovery failed: {e}") from e
    
    def add_service(self, zeroconf: Any, service_type: str, name: str) -> None:
        """Called when a service is discovered."""
        try:
            info = zeroconf.get_service_info(service_type, name)
            if info:
                service_info = {
                    'name': name,
                    'type': service_type,
                    'addresses': [socket.inet_ntoa(addr) for addr in info.addresses],
                    'port': info.port,
                    'properties': {k.decode('utf-8'): v.decode('utf-8') for k, v in info.properties.items()},
                    'server': info.server
                }
                
                self.discovered_services.append(service_info)
                logger.debug(f"Found Zeroconf service: {name}")
                
        except Exception as e:
            logger.warning(f"Error processing Zeroconf service {name}: {e}")
    
    def remove_service(self, zeroconf: Any, service_type: str, name: str) -> None:
        """Called when a service is removed."""
        pass  # Not needed for discovery
    
    def update_service(self, zeroconf: Any, service_type: str, name: str) -> None:
        """Called when a service is updated."""
        pass  # Not needed for discovery

# Convenience functions

async def discover_onvif_cameras(timeout_seconds: int = 5) -> List[Dict[str, Any]]:
    """
    Discover ONVIF cameras on the network.
    
    Args:
        timeout_seconds: Discovery timeout in seconds
    
    Returns:
        List of discovered cameras
    
    Raises:
        DiscoveryError: If discovery fails
    """
    discovery = OnvifDiscovery()
    return await discovery.discover_onvif_cameras(timeout_seconds)

async def discover_zeroconf_services(
    service_type: str = "_onvif._tcp.local.",
    timeout_seconds: int = 5
) -> List[Dict[str, Any]]:
    """
    Discover services using Zeroconf.
    
    Args:
        service_type: Service type to discover
        timeout_seconds: Discovery timeout in seconds
    
    Returns:
        List of discovered services
    
    Raises:
        DiscoveryError: If discovery fails
    """
    if not ZEROCONF_AVAILABLE:
        raise DiscoveryError("Zeroconf library not available")
    
    discovery = ZeroconfDiscovery()
    return await discovery.discover_services(service_type, timeout_seconds)

async def discover_all_cameras(timeout_seconds: int = 5) -> Dict[str, List[Dict[str, Any]]]:
    """
    Discover cameras using all available methods.
    
    Args:
        timeout_seconds: Discovery timeout in seconds
    
    Returns:
        Dictionary with discovery results from different methods
    """
    results = {
        'onvif': [],
        'zeroconf': [],
        'errors': []
    }
    
    # Try ONVIF discovery
    try:
        results['onvif'] = await discover_onvif_cameras(timeout_seconds)
    except Exception as e:
        results['errors'].append(f"ONVIF discovery failed: {e}")
        logger.warning(f"ONVIF discovery failed: {e}")
    
    # Try Zeroconf discovery if available
    if ZEROCONF_AVAILABLE:
        try:
            results['zeroconf'] = await discover_zeroconf_services("_onvif._tcp.local.", timeout_seconds)
        except Exception as e:
            results['errors'].append(f"Zeroconf discovery failed: {e}")
            logger.warning(f"Zeroconf discovery failed: {e}")
    else:
        results['errors'].append("Zeroconf library not available")
    
    return results 