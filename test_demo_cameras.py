#!/usr/bin/env python3
"""
Test script for demo camera functionality
"""

import sys
import logging
import asyncio
import os
from redbyte_ai.core.device_manager import DeviceManager
from redbyte_ai.utils.config_loader import ConfigLoader

async def test_demo_cameras():
    """Test demo camera connections and functionality"""
    print("=" * 60)
    print("RedByteAi Demo Camera Test")
    print("=" * 60)
    
    try:
        # Load demo configuration
        print("Loading demo configuration...")
        config_loader = ConfigLoader('config/demo_config.yaml')
        config_loader.load_config()
        print(f"✓ Demo configuration loaded successfully")
        
        # Initialize device manager
        print("\nInitializing device manager...")
        device_manager = DeviceManager(config_loader)
        
        # Initialize devices
        print("Initializing demo cameras...")
        await device_manager.initialize()
        
        cameras = device_manager.list_cameras()
        print(f"✓ Found {len(cameras)} configured demo cameras: {cameras}")
        
        # Test each camera
        print("\n" + "=" * 40)
        print("Demo Camera Functionality Test")
        print("=" * 40)
        
        for camera_id in cameras:
            print(f"\n--- Testing camera: {camera_id} ---")
            
            try:
                device_info = device_manager.get_device_info(camera_id)
                print(f"  Type: {device_info.controller_type}")
                print(f"  Status: {device_info.status.value}")
                print(f"  IP: {device_info.config.get('ip', 'N/A')}")
                
                # Connect camera
                print(f"  Connecting...")
                await device_manager.connect_device(camera_id)
                device_info = device_manager.get_device_info(camera_id)
                print(f"  ✓ Status: {device_info.status.value}")
                
                # Get camera controller and test operations
                camera = device_manager.get_camera(camera_id)
                print(f"  Controller: {camera.__class__.__name__}")
                
                # Test basic status
                status = await camera.get_status()
                print(f"  ✓ Camera Status: Connected={status['connected']}, Model={status['model']}")
                
                # Test device info
                info = await camera.get_device_info()
                print(f"  ✓ Device Info: {info['manufacturer']} {info['model']} v{info['firmware_version']}")
                
                # Test PTZ capabilities
                ptz_caps = await camera.get_ptz_capabilities()
                print(f"  ✓ PTZ Capabilities: Pan={ptz_caps['pan']}, Tilt={ptz_caps['tilt']}, Zoom={ptz_caps['zoom']}")
                
                # Test PTZ movement
                print(f"  Testing PTZ movement...")
                await camera.set_ptz_position(pan=45.0, tilt=30.0, zoom=2.0, speed=0.8)
                position = await camera.get_current_ptz_position()
                print(f"  ✓ PTZ Position: Pan={position['pan']}, Tilt={position['tilt']}, Zoom={position['zoom']}")
                
                # Test still capture
                print(f"  Testing still image capture...")
                image_data = await camera.capture_still({'resolution': (1920, 1080), 'quality': 90})
                print(f"  ✓ Captured image: {len(image_data)} bytes")
                
                # Test video recording
                print(f"  Testing video recording...")
                recording_id = await camera.start_video_recording({'resolution': (1920, 1080)})
                print(f"  ✓ Started recording: {recording_id}")
                
                # Record for a short time
                await asyncio.sleep(1.0)
                
                video_path = await camera.stop_video_recording()
                print(f"  ✓ Stopped recording: {video_path}")
                
                # Test settings
                print(f"  Testing camera settings...")
                await camera.configure_setting('quality', 85)
                quality = await camera.get_setting('quality')
                print(f"  ✓ Setting configured: quality={quality}")
                
                print(f"  ✅ Camera {camera_id} test completed successfully")
                
            except Exception as e:
                print(f"  ❌ Error testing camera {camera_id}: {str(e)}")
                import traceback
                traceback.print_exc()
        
        # Test system status
        print("\n" + "=" * 40)
        print("System Status Test")
        print("=" * 40)
        
        try:
            system_status = await device_manager.get_system_status()
            print(f"✓ System initialized: {system_status['initialized']}")
            print(f"✓ Total devices: {system_status['total_devices']}")
            print(f"✓ Connected devices: {system_status['connected_devices']}")
            print(f"✓ Cameras: {system_status['summary']['cameras']['connected']}/{system_status['summary']['cameras']['total']}")
            
            # Health check
            health = await device_manager.health_check()
            print(f"✓ System healthy: {health['overall_healthy']}")
            if not health['overall_healthy']:
                print(f"  Issues: {health['issues']}")
                
        except Exception as e:
            print(f"❌ System status test failed: {e}")
        
        # Test discovery (should work even with demo cameras)
        print("\n" + "=" * 40)
        print("Network Discovery Test")
        print("=" * 40)
        
        try:
            print("Discovering devices on network...")
            discovered = await device_manager.discover_devices(timeout=3.0)
            print(f"✓ Discovered {len(discovered)} real devices:")
            for device in discovered:
                print(f"  - {device['ip']} ({device['type']})")
        except Exception as e:
            print(f"❌ Discovery failed: {str(e)}")
        
        # Create demo output directory
        demo_output_dir = "demo_outputs"
        if not os.path.exists(demo_output_dir):
            os.makedirs(demo_output_dir)
            print(f"✓ Created demo output directory: {demo_output_dir}")
        
        # Shutdown
        print("\nShutting down device manager...")
        await device_manager.shutdown()
        
        print("\n" + "=" * 60)
        print("✅ Demo Camera Test Completed Successfully!")
        print("=" * 60)
        
    except Exception as e:
        print(f"❌ Demo test failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return False
        
    return True

def main():
    """Main function to run the async test"""
    # Set up logging
    logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
    
    # Run the async test
    success = asyncio.run(test_demo_cameras())
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main() 