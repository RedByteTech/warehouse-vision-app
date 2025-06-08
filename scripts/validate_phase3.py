#!/usr/bin/env python3
"""
RedByteAi Phase 3 Core Control & Synchronization Validation Script.

This script validates that the Core Control and Synchronization components are working correctly:
- Device Manager functionality  
- Configuration Loader
- NTP/PTP Synchronization Managers
- System integration and coordination
"""

import sys
import os
import asyncio
import tempfile
from typing import Dict, Any

# Add the parent directory to the path so we can import redbyte_ai modules
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

try:
    from redbyte_ai.core import (
        DeviceManager, DeviceType, DeviceStatus, DeviceInfo,
        NtpSyncManager, PtpSyncManager, SyncStatus, SyncStats, create_ntp_manager, create_ptp_manager, discover_onvif_cameras, discover_all_cameras
    )
    from redbyte_ai.utils.config_loader import ConfigLoader
    from redbyte_ai.utils.exceptions import (
        DeviceManagerError, DeviceNotFoundError, ConfigurationError,
        SyncManagerError, NtpSyncFailedError, RedByteAiError
    )
    from redbyte_ai.utils.logging_config import setup_logging
    from redbyte_ai.hal import AxisVapixCameraController, OnvifCameraController
except ImportError as e:
    print(f"❌ Error importing RedByteAi modules: {e}")
    print("Make sure you're running this from the project root directory")
    sys.exit(1)

def test_config_loader():
    """Test Configuration Loader functionality."""
    print("📄 Testing Configuration Loader...")
    
    try:
        # Test with temporary config file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write("""
system:
  name: "Test RedByteAi"
  logging:
    level: "DEBUG"
cameras:
  test_camera:
    id: "test_camera"
    type: "axis_vapix"
    ip: "192.168.1.100"
turntable:
  id: "test_turntable"
  port: "COM3"
""")
            config_path = f.name
        
        try:
            # Test loading configuration
            config_loader = ConfigLoader(config_path)
            config_loader.load_config()
            
            # Test getting various config sections
            system_config = config_loader.get_system_config()
            assert system_config['name'] == "Test RedByteAi"
            
            camera_configs = config_loader.get_camera_configs()
            assert len(camera_configs) == 1
            assert camera_configs[0]['id'] == "test_camera"
            
            turntable_config = config_loader.get_turntable_config()
            assert turntable_config['id'] == "test_turntable"
            
            print("   ✅ Configuration Loader works correctly")
            return True
            
        finally:
            # Cleanup
            os.unlink(config_path)
        
    except Exception as e:
        print(f"   ❌ Configuration Loader test failed: {e}")
        return False

async def test_device_manager_basic():
    """Test basic Device Manager functionality."""
    print("🔧 Testing Device Manager basic functionality...")
    
    try:
        # Create device manager with in-memory config
        config_loader = ConfigLoader()
        config_loader.reset_to_defaults()
        
        device_manager = DeviceManager(config_loader)
        
        # Test initialization
        await device_manager.initialize()
        assert device_manager._initialized
        
        # Test adding cameras
        camera_config = {
            'ip': '192.168.1.100',
            'username': 'admin',
            'password': 'test'
        }
        
        await device_manager.add_camera(
            'test_camera', 
            'axis_vapix', 
            camera_config,
            auto_connect=False
        )
        
        # Test camera retrieval
        camera = device_manager.get_camera('test_camera')
        assert isinstance(camera, AxisVapixCameraController)
        
        # Test device info
        device_info = device_manager.get_device_info('test_camera')
        assert device_info.device_id == 'test_camera'
        assert device_info.device_type == DeviceType.CAMERA
        
        # Test device listing
        cameras = device_manager.list_cameras()
        assert 'test_camera' in cameras
        
        # Test status
        status = await device_manager.get_system_status()
        assert status['total_devices'] == 1
        assert 'test_camera' in status['devices']
        
        # Test removal
        await device_manager.remove_device('test_camera')
        assert len(device_manager.list_devices()) == 0
        
        # Test shutdown
        await device_manager.shutdown()
        
        print("   ✅ Device Manager basic functionality works correctly")
        return True
        
    except Exception as e:
        print(f"   ❌ Device Manager basic test failed: {e}")
        return False

async def test_ntp_sync_manager():
    """Test NTP Synchronization Manager."""
    print("🕐 Testing NTP Synchronization Manager...")
    
    try:
        # Create NTP manager
        ntp_manager = NtpSyncManager(
            ntp_servers=['pool.ntp.org'],
            sync_interval=10
        )
        
        # Test initial state
        assert ntp_manager._status == SyncStatus.NOT_STARTED
        
        # Test adding mock device
        class MockDevice:
            async def configure_setting(self, name, value):
                pass
            async def get_status(self):
                return {'ntp_sync_status': {'synchronized': True, 'offset_ms': 2.5}}
        
        mock_device = MockDevice()
        ntp_manager.add_device('mock_camera', mock_device)
        
        # Test status before start
        status = await ntp_manager.get_sync_status()
        assert status['managed_devices'] == 1
        assert 'mock_camera' in status['devices']
        
        # Test stopping (without starting to avoid network dependencies)
        await ntp_manager.stop()
        assert ntp_manager._status == SyncStatus.NOT_STARTED
        
        print("   ✅ NTP Synchronization Manager works correctly")
        return True
        
    except Exception as e:
        print(f"   ❌ NTP Synchronization Manager test failed: {e}")
        return False

async def test_ptp_sync_manager():
    """Test PTP Synchronization Manager."""
    print("⏱️  Testing PTP Synchronization Manager...")
    
    try:
        # Create PTP manager
        ptp_manager = PtpSyncManager(domain=0)
        
        # Test initial state
        assert ptp_manager._status == SyncStatus.NOT_STARTED
        
        # Test adding mock devices
        class MockDevice:
            async def configure_setting(self, name, value):
                pass
            async def get_status(self):
                return {
                    'ptp_capable': True,
                    'ptp_sync_status': {'synchronized': True, 'offset_ns': 50000}
                }
        
        mock_device1 = MockDevice()
        mock_device2 = MockDevice()
        
        ptp_manager.add_device('master_camera', mock_device1)
        ptp_manager.add_device('slave_camera', mock_device2)
        
        # Test status before start
        status = await ptp_manager.get_sync_status()
        assert status['managed_devices'] == 2
        
        print("   ✅ PTP Synchronization Manager works correctly")
        return True
        
    except Exception as e:
        print(f"   ❌ PTP Synchronization Manager test failed: {e}")
        return False

async def test_integration():
    """Test integration between Device Manager and Sync Managers."""
    print("🔗 Testing Device Manager + Sync Manager integration...")
    
    try:
        # Create components
        config_loader = ConfigLoader()
        config_loader.reset_to_defaults()
        
        device_manager = DeviceManager(config_loader)
        await device_manager.initialize()
        
        ntp_manager = NtpSyncManager()
        
        # Add cameras to device manager
        camera_config = {'ip': '192.168.1.100', 'username': 'admin', 'password': 'test'}
        await device_manager.add_camera('camera1', 'axis_vapix', camera_config, auto_connect=False)
        
        # Add cameras to sync manager
        camera1 = device_manager.get_camera('camera1')
        ntp_manager.add_device('camera1', camera1)
        
        # Test status coordination
        device_status = await device_manager.get_system_status()
        sync_status = await ntp_manager.get_sync_status()
        
        assert device_status['total_devices'] == 1
        assert sync_status['managed_devices'] == 1
        
        # Cleanup
        await ntp_manager.stop()
        await device_manager.shutdown()
        
        print("   ✅ Device Manager + Sync Manager integration works correctly")
        return True
        
    except Exception as e:
        print(f"   ❌ Integration test failed: {e}")
        return False

async def main():
    """Main validation function."""
    print("🚀 RedByteAi Phase 3 Core Control & Synchronization Validation")
    print("=" * 70)
    
    # Set up basic logging
    setup_logging(log_level_str='WARNING', console_output=True)
    
    # Track test results
    results = []
    
    # Test Configuration Loader
    results.append(test_config_loader())
    
    # Test Device Manager functionality
    results.append(await test_device_manager_basic())
    
    # Test Synchronization Managers
    results.append(await test_ntp_sync_manager())
    results.append(await test_ptp_sync_manager())
    
    # Test integration
    results.append(await test_integration())
    
    # Summary
    print("\n" + "=" * 70)
    print("📊 Phase 3 Core Control & Synchronization Validation Summary:")
    
    test_names = [
        "Configuration Loader",
        "Device Manager Basic",
        "NTP Synchronization Manager",
        "PTP Synchronization Manager",
        "Integration Testing"
    ]
    
    passed = sum(results)
    total = len(results)
    
    for name, result in zip(test_names, results):
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"   {name}: {status}")
    
    print(f"\nOverall: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 Phase 3 Core Control & Synchronization is working correctly!")
        print("✨ Ready to proceed to Phase 4: Application Logic & Workflows")
        return 0
    else:
        print("⚠️  Some core components need attention before proceeding")
        return 1

if __name__ == '__main__':
    sys.exit(asyncio.run(main())) 