#!/usr/bin/env python3
"""
ONVIF Device Service Implementation

Provides ONVIF Device Management Service functionality including:
- GetSystemDateAndTime with PTP-synchronized time
- GetDeviceInformation  
- GetCapabilities
- Network configuration
- System control operations
"""

import logging
from datetime import datetime, timezone
from flask import Response
from typing import Dict, Any

logger = logging.getLogger(__name__)

class DeviceService:
    """ONVIF Device Management Service implementation."""
    
    def __init__(self, camera_name: str, clock_sync):
        """
        Initialize Device Service.
        
        Args:
            camera_name: Name/identifier for this camera
            clock_sync: PTP clock synchronization instance
        """
        self.camera_name = camera_name
        self.clock_sync = clock_sync
        
        # Device information
        self.device_info = {
            'Manufacturer': 'RedByteAI',
            'Model': 'SyncTestCamera',
            'FirmwareVersion': '1.0.0',
            'SerialNumber': f'SYNC-{camera_name}-001', 
            'HardwareId': 'PTP-CAM-SIM'
        }
        
        logger.info(f"Device Service initialized for {camera_name}")

    def handle_request(self, request) -> Response:
        """
        Handle ONVIF Device Service SOAP requests.
        
        Args:
            request: Flask request object
            
        Returns:
            SOAP response
        """
        try:
            # Parse SOAP request (simplified for simulation)
            request_data = request.get_data(as_text=True)
            
            # Determine request type based on SOAP action or body content
            if 'GetSystemDateAndTime' in request_data:
                return self._get_system_date_time()
            elif 'GetDeviceInformation' in request_data:
                return self._get_device_information()
            elif 'GetCapabilities' in request_data:
                return self._get_capabilities()
            elif 'GetNetworkInterfaces' in request_data:
                return self._get_network_interfaces()
            elif 'GetDNS' in request_data:
                return self._get_dns()
            elif 'GetNTP' in request_data:
                return self._get_ntp()
            elif 'SetSystemDateAndTime' in request_data:
                return self._set_system_date_time(request_data)
            elif 'SystemReboot' in request_data:
                return self._system_reboot()
            else:
                return self._unsupported_operation()
                
        except Exception as e:
            logger.error(f"Device Service error: {e}")
            return self._soap_fault("Internal server error")

    def _get_system_date_time(self) -> Response:
        """Get current system date and time with PTP synchronization."""
        try:
            # Get PTP-synchronized time
            current_time = self.clock_sync.get_current_time()
            
            # Format as ONVIF DateTime structure
            onvif_datetime = self.clock_sync.get_onvif_datetime()
            
            # Get timezone info (simplified - using UTC)
            timezone_info = {
                'TZ': 'UTC+00:00',
                'UTCDateTime': onvif_datetime
            }
            
            # Build SOAP response
            soap_response = f"""<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope xmlns:soap="http://www.w3.org/2003/05/soap-envelope"
               xmlns:tds="http://www.onvif.org/ver10/device/wsdl"
               xmlns:tt="http://www.onvif.org/ver10/schema">
    <soap:Body>
        <tds:GetSystemDateAndTimeResponse>
            <tds:SystemDateAndTime>
                <tt:DateTimeType>Manual</tt:DateTimeType>
                <tt:DaylightSavings>false</tt:DaylightSavings>
                <tt:TimeZone>
                    <tt:TZ>{timezone_info['TZ']}</tt:TZ>
                </tt:TimeZone>
                <tt:UTCDateTime>
                    <tt:Time>
                        <tt:Hour>{onvif_datetime['Time']['Hour']}</tt:Hour>
                        <tt:Minute>{onvif_datetime['Time']['Minute']}</tt:Minute>
                        <tt:Second>{onvif_datetime['Time']['Second']}</tt:Second>
                    </tt:Time>
                    <tt:Date>
                        <tt:Year>{onvif_datetime['Date']['Year']}</tt:Year>
                        <tt:Month>{onvif_datetime['Date']['Month']}</tt:Month>
                        <tt:Day>{onvif_datetime['Date']['Day']}</tt:Day>
                    </tt:Date>
                </tt:UTCDateTime>
                <tt:LocalDateTime>
                    <tt:Time>
                        <tt:Hour>{onvif_datetime['Time']['Hour']}</tt:Hour>
                        <tt:Minute>{onvif_datetime['Time']['Minute']}</tt:Minute>
                        <tt:Second>{onvif_datetime['Time']['Second']}</tt:Second>
                    </tt:Time>
                    <tt:Date>
                        <tt:Year>{onvif_datetime['Date']['Year']}</tt:Year>
                        <tt:Month>{onvif_datetime['Date']['Month']}</tt:Month>
                        <tt:Day>{onvif_datetime['Date']['Day']}</tt:Day>
                    </tt:Date>
                </tt:LocalDateTime>
            </tds:SystemDateAndTime>
        </tds:GetSystemDateAndTimeResponse>
    </soap:Body>
</soap:Envelope>"""
            
            return Response(
                soap_response,
                content_type='application/soap+xml; charset=utf-8'
            )
            
        except Exception as e:
            logger.error(f"GetSystemDateAndTime error: {e}")
            return self._soap_fault("Failed to get system date and time")

    def _get_device_information(self) -> Response:
        """Get device information."""
        soap_response = f"""<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope xmlns:soap="http://www.w3.org/2003/05/soap-envelope"
               xmlns:tds="http://www.onvif.org/ver10/device/wsdl"
               xmlns:tt="http://www.onvif.org/ver10/schema">
    <soap:Body>
        <tds:GetDeviceInformationResponse>
            <tds:Manufacturer>{self.device_info['Manufacturer']}</tds:Manufacturer>
            <tds:Model>{self.device_info['Model']}</tds:Model>
            <tds:FirmwareVersion>{self.device_info['FirmwareVersion']}</tds:FirmwareVersion>
            <tds:SerialNumber>{self.device_info['SerialNumber']}</tds:SerialNumber>
            <tds:HardwareId>{self.device_info['HardwareId']}</tds:HardwareId>
        </tds:GetDeviceInformationResponse>
    </soap:Body>
</soap:Envelope>"""
        
        return Response(
            soap_response,
            content_type='application/soap+xml; charset=utf-8'
        )

    def _get_capabilities(self) -> Response:
        """Get device capabilities."""
        soap_response = """<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope xmlns:soap="http://www.w3.org/2003/05/soap-envelope"
               xmlns:tds="http://www.onvif.org/ver10/device/wsdl"
               xmlns:tt="http://www.onvif.org/ver10/schema">
    <soap:Body>
        <tds:GetCapabilitiesResponse>
            <tds:Capabilities>
                <tt:Device>
                    <tt:XAddr>http://172.20.0.30/onvif/device_service</tt:XAddr>
                    <tt:Network>
                        <tt:IPFilter>false</tt:IPFilter>
                        <tt:ZeroConfiguration>false</tt:ZeroConfiguration>
                        <tt:IPVersion6>false</tt:IPVersion6>
                        <tt:DynDNS>false</tt:DynDNS>
                    </tt:Network>
                    <tt:System>
                        <tt:DiscoveryResolve>false</tt:DiscoveryResolve>
                        <tt:DiscoveryBye>false</tt:DiscoveryBye>
                        <tt:RemoteDiscovery>false</tt:RemoteDiscovery>
                        <tt:SystemBackup>false</tt:SystemBackup>
                        <tt:SystemLogging>true</tt:SystemLogging>
                        <tt:FirmwareUpgrade>false</tt:FirmwareUpgrade>
                        <tt:SupportedVersions>
                            <tt:Major>2</tt:Major>
                            <tt:Minor>0</tt:Minor>
                        </tt:SupportedVersions>
                    </tt:System>
                    <tt:IO>
                        <tt:InputConnectors>0</tt:InputConnectors>
                        <tt:RelayOutputs>0</tt:RelayOutputs>
                    </tt:IO>
                    <tt:Security>
                        <tt:TLS1.1>false</tt:TLS1.1>
                        <tt:TLS1.2>true</tt:TLS1.2>
                        <tt:OnboardKeyGeneration>false</tt:OnboardKeyGeneration>
                        <tt:AccessPolicyConfig>false</tt:AccessPolicyConfig>
                        <tt:X.509Token>false</tt:X.509Token>
                        <tt:SAMLToken>false</tt:SAMLToken>
                        <tt:KerberosToken>false</tt:KerberosToken>
                        <tt:RELToken>false</tt:RELToken>
                    </tt:Security>
                </tt:Device>
                <tt:Media>
                    <tt:XAddr>http://172.20.0.30/onvif/media_service</tt:XAddr>
                    <tt:StreamingCapabilities>
                        <tt:RTPMulticast>false</tt:RTPMulticast>
                        <tt:RTP_TCP>true</tt:RTP_TCP>
                        <tt:RTP_RTSP_TCP>true</tt:RTP_RTSP_TCP>
                    </tt:StreamingCapabilities>
                </tt:Media>
                <tt:PTZ>
                    <tt:XAddr>http://172.20.0.30/onvif/ptz_service</tt:XAddr>
                </tt:PTZ>
            </tds:Capabilities>
        </tds:GetCapabilitiesResponse>
    </soap:Body>
</soap:Envelope>"""
        
        return Response(
            soap_response,
            content_type='application/soap+xml; charset=utf-8'
        )

    def _get_network_interfaces(self) -> Response:
        """Get network interface configuration."""
        soap_response = """<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope xmlns:soap="http://www.w3.org/2003/05/soap-envelope"
               xmlns:tds="http://www.onvif.org/ver10/device/wsdl"
               xmlns:tt="http://www.onvif.org/ver10/schema">
    <soap:Body>
        <tds:GetNetworkInterfacesResponse>
            <tds:NetworkInterfaces token="eth0">
                <tt:Enabled>true</tt:Enabled>
                <tt:Info>
                    <tt:Name>eth0</tt:Name>
                    <tt:HwAddress>02:42:ac:14:00:1e</tt:HwAddress>
                    <tt:MTU>1500</tt:MTU>
                </tt:Info>
                <tt:IPv4>
                    <tt:Enabled>true</tt:Enabled>
                    <tt:Config>
                        <tt:Manual>
                            <tt:Address>172.20.0.30</tt:Address>
                            <tt:PrefixLength>16</tt:PrefixLength>
                        </tt:Manual>
                        <tt:DHCP>false</tt:DHCP>
                    </tt:Config>
                </tt:IPv4>
            </tds:NetworkInterfaces>
        </tds:GetNetworkInterfacesResponse>
    </soap:Body>
</soap:Envelope>"""
        
        return Response(
            soap_response,
            content_type='application/soap+xml; charset=utf-8'
        )

    def _get_dns(self) -> Response:
        """Get DNS configuration."""
        soap_response = """<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope xmlns:soap="http://www.w3.org/2003/05/soap-envelope"
               xmlns:tds="http://www.onvif.org/ver10/device/wsdl"
               xmlns:tt="http://www.onvif.org/ver10/schema">
    <soap:Body>
        <tds:GetDNSResponse>
            <tds:DNSInformation>
                <tt:FromDHCP>false</tt:FromDHCP>
                <tt:DNSFromDHCP>
                    <tt:Type>IPv4</tt:Type>
                    <tt:IPv4Address>8.8.8.8</tt:IPv4Address>
                </tt:DNSFromDHCP>
            </tds:DNSInformation>
        </tds:GetDNSResponse>
    </soap:Body>
</soap:Envelope>"""
        
        return Response(
            soap_response,
            content_type='application/soap+xml; charset=utf-8'
        )

    def _get_ntp(self) -> Response:
        """Get NTP configuration."""
        soap_response = """<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope xmlns:soap="http://www.w3.org/2003/05/soap-envelope"
               xmlns:tds="http://www.onvif.org/ver10/device/wsdl"
               xmlns:tt="http://www.onvif.org/ver10/schema">
    <soap:Body>
        <tds:GetNTPResponse>
            <tds:NTPInformation>
                <tt:FromDHCP>false</tt:FromDHCP>
                <tt:NTPFromDHCP>
                    <tt:Type>IPv4</tt:Type>
                    <tt:IPv4Address>pool.ntp.org</tt:IPv4Address>
                </tt:NTPFromDHCP>
            </tds:NTPInformation>
        </tds:GetNTPResponse>
    </soap:Body>
</soap:Envelope>"""
        
        return Response(
            soap_response,
            content_type='application/soap+xml; charset=utf-8'
        )

    def _set_system_date_time(self, request_data: str) -> Response:
        """Set system date and time (simulation only)."""
        soap_response = """<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope xmlns:soap="http://www.w3.org/2003/05/soap-envelope"
               xmlns:tds="http://www.onvif.org/ver10/device/wsdl">
    <soap:Body>
        <tds:SetSystemDateAndTimeResponse/>
    </soap:Body>
</soap:Envelope>"""
        
        return Response(
            soap_response,
            content_type='application/soap+xml; charset=utf-8'
        )

    def _system_reboot(self) -> Response:
        """System reboot (simulation only)."""
        soap_response = """<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope xmlns:soap="http://www.w3.org/2003/05/soap-envelope"
               xmlns:tds="http://www.onvif.org/ver10/device/wsdl">
    <soap:Body>
        <tds:SystemRebootResponse>
            <tds:Message>System will reboot in 5 seconds</tds:Message>
        </tds:SystemRebootResponse>
    </soap:Body>
</soap:Envelope>"""
        
        return Response(
            soap_response,
            content_type='application/soap+xml; charset=utf-8'
        )

    def _unsupported_operation(self) -> Response:
        """Handle unsupported operations."""
        return self._soap_fault("Operation not supported")

    def _soap_fault(self, error_message: str) -> Response:
        """Generate SOAP fault response."""
        soap_fault = f"""<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope xmlns:soap="http://www.w3.org/2003/05/soap-envelope">
    <soap:Body>
        <soap:Fault>
            <soap:Code>
                <soap:Value>soap:Receiver</soap:Value>
            </soap:Code>
            <soap:Reason>
                <soap:Text xml:lang="en">{error_message}</soap:Text>
            </soap:Reason>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>"""
        
        return Response(
            soap_fault,
            content_type='application/soap+xml; charset=utf-8',
            status=500
        )

    def get_wsdl(self) -> Response:
        """Return Device Service WSDL (simplified)."""
        wsdl_content = """<?xml version="1.0" encoding="UTF-8"?>
<definitions xmlns="http://schemas.xmlsoap.org/wsdl/"
             xmlns:tds="http://www.onvif.org/ver10/device/wsdl"
             targetNamespace="http://www.onvif.org/ver10/device/wsdl">
    <!-- Simplified WSDL for testing purposes -->
    <types>
        <xsd:schema xmlns:xsd="http://www.w3.org/2001/XMLSchema"
                    targetNamespace="http://www.onvif.org/ver10/device/wsdl"/>
    </types>
    
    <message name="GetSystemDateAndTimeRequest"/>
    <message name="GetSystemDateAndTimeResponse"/>
    <message name="GetDeviceInformationRequest"/>
    <message name="GetDeviceInformationResponse"/>
    
    <portType name="DevicePortType">
        <operation name="GetSystemDateAndTime">
            <input message="tds:GetSystemDateAndTimeRequest"/>
            <output message="tds:GetSystemDateAndTimeResponse"/>
        </operation>
        <operation name="GetDeviceInformation">
            <input message="tds:GetDeviceInformationRequest"/>
            <output message="tds:GetDeviceInformationResponse"/>
        </operation>
    </portType>
</definitions>"""
        
        return Response(
            wsdl_content,
            content_type='text/xml; charset=utf-8'
        ) 