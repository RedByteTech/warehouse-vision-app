#!/usr/bin/env python3
"""
ONVIF Media Service Implementation (Simplified)

Provides basic ONVIF Media Service functionality for testing.
"""

import logging
from flask import Response

logger = logging.getLogger(__name__)

class MediaService:
    """ONVIF Media Service implementation."""
    
    def __init__(self, rtsp_port: int, clock_sync):
        """Initialize Media Service."""
        self.rtsp_port = rtsp_port
        self.clock_sync = clock_sync
        logger.info(f"Media Service initialized with RTSP port {rtsp_port}")

    def handle_request(self, request) -> Response:
        """Handle Media Service requests."""
        request_data = request.get_data(as_text=True)
        
        if 'GetProfiles' in request_data:
            return self._get_profiles()
        elif 'GetStreamUri' in request_data:
            return self._get_stream_uri()
        else:
            return self._soap_fault("Operation not supported")

    def _get_profiles(self) -> Response:
        """Get media profiles."""
        soap_response = f"""<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope xmlns:soap="http://www.w3.org/2003/05/soap-envelope"
               xmlns:trt="http://www.onvif.org/ver10/media/wsdl"
               xmlns:tt="http://www.onvif.org/ver10/schema">
    <soap:Body>
        <trt:GetProfilesResponse>
            <trt:Profiles token="Profile1" fixed="true">
                <tt:Name>MainProfile</tt:Name>
                <tt:VideoSourceConfiguration token="VideoSource1">
                    <tt:Name>VideoSourceConfig</tt:Name>
                    <tt:UseCount>1</tt:UseCount>
                    <tt:SourceToken>VideoSource1</tt:SourceToken>
                    <tt:Bounds x="0" y="0" width="1920" height="1080"/>
                </tt:VideoSourceConfiguration>
                <tt:VideoEncoderConfiguration token="VideoEncoder1">
                    <tt:Name>VideoEncoderConfig</tt:Name>
                    <tt:UseCount>1</tt:UseCount>
                    <tt:Encoding>H264</tt:Encoding>
                    <tt:Resolution>
                        <tt:Width>1920</tt:Width>
                        <tt:Height>1080</tt:Height>
                    </tt:Resolution>
                    <tt:Quality>5</tt:Quality>
                    <tt:RateControl>
                        <tt:FrameRateLimit>30</tt:FrameRateLimit>
                        <tt:EncodingInterval>1</tt:EncodingInterval>
                        <tt:BitrateLimit>8000</tt:BitrateLimit>
                    </tt:RateControl>
                </tt:VideoEncoderConfiguration>
            </trt:Profiles>
        </trt:GetProfilesResponse>
    </soap:Body>
</soap:Envelope>"""
        
        return Response(soap_response, content_type='application/soap+xml; charset=utf-8')

    def _get_stream_uri(self) -> Response:
        """Get stream URI."""
        soap_response = f"""<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope xmlns:soap="http://www.w3.org/2003/05/soap-envelope"
               xmlns:trt="http://www.onvif.org/ver10/media/wsdl"
               xmlns:tt="http://www.onvif.org/ver10/schema">
    <soap:Body>
        <trt:GetStreamUriResponse>
            <trt:MediaUri>
                <tt:Uri>rtsp://172.20.0.30:{self.rtsp_port}/stream</tt:Uri>
                <tt:InvalidAfterConnect>false</tt:InvalidAfterConnect>
                <tt:InvalidAfterReboot>false</tt:InvalidAfterReboot>
                <tt:Timeout>PT30S</tt:Timeout>
            </trt:MediaUri>
        </trt:GetStreamUriResponse>
    </soap:Body>
</soap:Envelope>"""
        
        return Response(soap_response, content_type='application/soap+xml; charset=utf-8')

    def _soap_fault(self, error_message: str) -> Response:
        """Generate SOAP fault response."""
        soap_fault = f"""<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope xmlns:soap="http://www.w3.org/2003/05/soap-envelope">
    <soap:Body>
        <soap:Fault>
            <soap:Code><soap:Value>soap:Receiver</soap:Value></soap:Code>
            <soap:Reason><soap:Text xml:lang="en">{error_message}</soap:Text></soap:Reason>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>"""
        
        return Response(soap_fault, content_type='application/soap+xml; charset=utf-8', status=500)

    def get_wsdl(self) -> Response:
        """Return simplified Media Service WSDL."""
        return Response("<!-- Media Service WSDL -->", content_type='text/xml; charset=utf-8') 