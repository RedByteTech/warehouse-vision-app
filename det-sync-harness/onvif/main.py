#!/usr/bin/env python3
"""
ONVIF Camera Simulator with PTP Clock Synchronization
Simulates an IP camera with ONVIF compliance and PTP-disciplined timing.

This simulator provides:
- ONVIF Device Management Service
- ONVIF Media Service  
- RTSP streaming simulation
- PTP-synchronized time reporting
- Event generation with accurate timestamps
"""

import os
import sys
import time
import threading
import logging
from datetime import datetime, timezone
from flask import Flask, request, Response
from waitress import serve

# Import ONVIF service modules
from device_service import DeviceService
from media_service import MediaService  
from ptz_service import PTZService
from clock_sync import PTClockSync

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('/var/log/onvif_simulator.log')
    ]
)
logger = logging.getLogger(__name__)

class ONVIFCameraSimulator:
    """Main ONVIF Camera Simulator class."""
    
    def __init__(self):
        """Initialize the ONVIF camera simulator."""
        self.app = Flask(__name__)
        
        # Configuration from environment
        self.camera_name = os.getenv('CAMERA_NAME', 'TestCamera01')
        self.onvif_port = int(os.getenv('ONVIF_PORT', 80))
        self.rtsp_port = int(os.getenv('RTSP_PORT', 8554))
        self.ptp_interface = os.getenv('PTP_INTERFACE', 'eth0')
        
        # Initialize PTP clock synchronization
        self.clock_sync = PTClockSync(self.ptp_interface)
        
        # Initialize ONVIF services
        self.device_service = DeviceService(self.camera_name, self.clock_sync)
        self.media_service = MediaService(self.rtsp_port, self.clock_sync)
        self.ptz_service = PTZService(self.clock_sync)
        
        # Setup Flask routes
        self._setup_routes()
        
        # Status tracking
        self.start_time = time.time()
        self.request_count = 0
        
        logger.info(f"ONVIF Camera Simulator initialized: {self.camera_name}")
        logger.info(f"PTP Interface: {self.ptp_interface}")
        logger.info(f"ONVIF Port: {self.onvif_port}, RTSP Port: {self.rtsp_port}")

    def _setup_routes(self):
        """Setup Flask routes for ONVIF services."""
        
        # ONVIF Device Service endpoints
        @self.app.route('/onvif/device_service', methods=['POST'])
        def device_service():
            """Handle ONVIF Device Service requests."""
            self.request_count += 1
            return self.device_service.handle_request(request)
        
        @self.app.route('/onvif/device_service', methods=['GET'])
        def device_service_wsdl():
            """Serve Device Service WSDL."""
            return self.device_service.get_wsdl()
        
        # ONVIF Media Service endpoints  
        @self.app.route('/onvif/media_service', methods=['POST'])
        def media_service():
            """Handle ONVIF Media Service requests."""
            self.request_count += 1
            return self.media_service.handle_request(request)
            
        @self.app.route('/onvif/media_service', methods=['GET'])
        def media_service_wsdl():
            """Serve Media Service WSDL."""
            return self.media_service.get_wsdl()
        
        # ONVIF PTZ Service endpoints
        @self.app.route('/onvif/ptz_service', methods=['POST'])
        def ptz_service():
            """Handle ONVIF PTZ Service requests."""
            self.request_count += 1
            return self.ptz_service.handle_request(request)
            
        @self.app.route('/onvif/ptz_service', methods=['GET']) 
        def ptz_service_wsdl():
            """Serve PTZ Service WSDL."""
            return self.ptz_service.get_wsdl()
        
        # Status and health endpoints
        @self.app.route('/status', methods=['GET'])
        def status():
            """Get simulator status."""
            ptp_status = self.clock_sync.get_status()
            current_time = self.clock_sync.get_current_time()
            
            status_data = {
                'camera_name': self.camera_name,
                'uptime_seconds': time.time() - self.start_time,
                'request_count': self.request_count,
                'ptp_synchronized': ptp_status['synchronized'],
                'ptp_offset_ns': ptp_status['offset_ns'],
                'system_time_utc': current_time.isoformat(),
                'services': {
                    'device': True,
                    'media': True, 
                    'ptz': True,
                    'rtsp': True
                }
            }
            
            return Response(
                content_type='application/json',
                response=str(status_data).replace("'", '"')
            )
        
        @self.app.route('/health', methods=['GET'])
        def health():
            """Health check endpoint."""
            return Response("OK", status=200)
        
        # Root endpoint for basic info
        @self.app.route('/', methods=['GET'])
        def root():
            """Root endpoint with basic camera info."""
            return f"""
            <html>
            <head><title>ONVIF Camera Simulator</title></head>
            <body>
                <h1>ONVIF Camera Simulator</h1>
                <p><strong>Camera:</strong> {self.camera_name}</p>
                <p><strong>PTP Sync:</strong> {self.clock_sync.is_synchronized()}</p>
                <p><strong>Services:</strong></p>
                <ul>
                    <li><a href="/onvif/device_service">Device Service</a></li>
                    <li><a href="/onvif/media_service">Media Service</a></li>
                    <li><a href="/onvif/ptz_service">PTZ Service</a></li>
                    <li><a href="/status">Status</a></li>
                </ul>
                <p><strong>RTSP Stream:</strong> rtsp://localhost:{self.rtsp_port}/stream</p>
            </body>
            </html>
            """

    def start(self):
        """Start the ONVIF camera simulator."""
        logger.info("Starting ONVIF Camera Simulator...")
        
        # Start PTP clock synchronization in background
        clock_thread = threading.Thread(target=self.clock_sync.start_sync_loop, daemon=True)
        clock_thread.start()
        
        # Wait for initial PTP synchronization
        logger.info("Waiting for PTP synchronization...")
        sync_timeout = 30  # 30 seconds
        start_wait = time.time()
        
        while not self.clock_sync.is_synchronized() and (time.time() - start_wait) < sync_timeout:
            time.sleep(1)
            
        if self.clock_sync.is_synchronized():
            logger.info("PTP synchronization achieved!")
            status = self.clock_sync.get_status()
            logger.info(f"Clock offset: {status['offset_ns']} ns")
        else:
            logger.warning("PTP synchronization timeout - proceeding with system clock")
        
        # Start HTTP server
        logger.info(f"Starting ONVIF HTTP server on port {self.onvif_port}")
        try:
            serve(
                self.app,
                host='0.0.0.0',
                port=self.onvif_port,
                threads=10,
                connection_limit=100,
                cleanup_interval=30
            )
        except Exception as e:
            logger.error(f"Failed to start HTTP server: {e}")
            sys.exit(1)

def main():
    """Main entry point."""
    try:
        # Create and start the simulator
        simulator = ONVIFCameraSimulator()
        simulator.start()
        
    except KeyboardInterrupt:
        logger.info("Received shutdown signal")
    except Exception as e:
        logger.error(f"Simulator error: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main() 