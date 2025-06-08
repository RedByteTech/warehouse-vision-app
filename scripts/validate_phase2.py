#!/usr/bin/env python3
"""
RedByteAi Phase 2 HAL Validation Script.

This script validates that the Hardware Abstraction Layer components are working correctly:
- BaseCamera interface
- Camera controllers (Axis VAPIX, ONVIF)
- Turntable controller (Serial)
- Device discovery (ONVIF WS-Discovery)
"""

import sys
import os
import asyncio
import tempfile
from typing import Dict, Any

# Add the parent directory to the path so we can import redbyte_ai modules
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

try:
    from redbyte_ai.hal import (
        AxisVapixCameraController, OnvifCameraController, SerialTurntableController, BaseCamera
    )
    from redbyte_ai.core.discovery import discover_onvif_cameras, discover_all_cameras
    from redbyte_ai.utils.exceptions import (
        RedByteAiError, CameraError, TurntableError, CameraParameterError, TurntableMotionError
    )
    from redbyte_ai.utils.logging_config import setup_logging
except ImportError as e:
    print(f"❌ Error importing RedByteAi modules: {e}")
    print("Make sure you're running this from the project root directory")
    sys.exit(1)

def test_base_camera_interface():
    """Test that BaseCamera interface can be imported and validated."""
    print("🔧 Testing BaseCamera interface...")
    
    try:
        # Test abstract base class properties
        assert hasattr(BaseCamera, '__abstractmethods__')
        assert len(BaseCamera.__abstractmethods__) > 0
        
        # Check required abstract methods exist
        required_methods = [
            'connect', 'disconnect', 'capture_still', 'start_video_recording',
            'stop_video_recording', 'get_ptz_capabilities', 'set_ptz_position',
            'get_current_ptz_position', 'get_status', 'configure_setting', 'get_setting'
        ]
        
        for method in required_methods:
            assert hasattr(BaseCamera, method), f"Missing abstract method: {method}"
        
        # Test that we can't instantiate BaseCamera directly
        try:
            BaseCamera("test")
            assert False, "Should not be able to instantiate abstract BaseCamera"
        except TypeError:
            pass  # Expected
        
        print("   ✅ BaseCamera interface is correctly defined")
        return True
        
    except Exception as e:
        print(f"   ❌ BaseCamera interface test failed: {e}")
        return False

def test_camera_controllers_instantiation():
    """Test that camera controllers can be instantiated."""
    print("📷 Testing camera controller instantiation...")
    
    try:
        # Test Axis VAPIX controller
        axis_camera = AxisVapixCameraController("test_axis")
        assert axis_camera.camera_id == "test_axis"
        assert not axis_camera.connected
        assert isinstance(axis_camera, BaseCamera)
        
        # Test ONVIF controller
        onvif_camera = OnvifCameraController("test_onvif")
        assert onvif_camera.camera_id == "test_onvif"
        assert not onvif_camera.connected
        assert isinstance(onvif_camera, BaseCamera)
        
        print("   ✅ Camera controllers instantiate correctly")
        return True
        
    except Exception as e:
        print(f"   ❌ Camera controller instantiation test failed: {e}")
        return False

def test_turntable_controller_instantiation():
    """Test that turntable controller can be instantiated."""
    print("🔄 Testing turntable controller instantiation...")
    
    try:
        turntable = SerialTurntableController("test_turntable")
        assert turntable.turntable_id == "test_turntable"
        assert not turntable.connected
        assert not turntable.is_moving
        
        print("   ✅ Turntable controller instantiates correctly")
        return True
        
    except Exception as e:
        print(f"   ❌ Turntable controller instantiation test failed: {e}")
        return False

async def test_camera_connection_validation():
    """Test camera connection validation and error handling."""
    print("🔌 Testing camera connection validation...")
    
    try:
        # Test with invalid config (missing required fields)
        axis_camera = AxisVapixCameraController("test_axis")
        
        try:
            await axis_camera.connect({})  # Missing required fields
            assert False, "Should have raised CameraConnectionError"
        except CameraConnectionError:
            pass  # Expected
        
        try:
            await axis_camera.connect({'ip': '192.168.1.100'})  # Missing username/password
            assert False, "Should have raised CameraConnectionError"
        except CameraConnectionError:
            pass  # Expected
        
        # Test validation methods work
        try:
            await axis_camera.capture_still()  # Should fail - not connected
            assert False, "Should have raised CameraConnectionError"
        except CameraConnectionError:
            pass  # Expected
        
        print("   ✅ Camera connection validation works correctly")
        return True
        
    except Exception as e:
        print(f"   ❌ Camera connection validation test failed: {e}")
        return False

async def test_turntable_connection_validation():
    """Test turntable connection validation and error handling."""
    print("🔌 Testing turntable connection validation...")
    
    try:
        turntable = SerialTurntableController("test_turntable")
        
        try:
            await turntable.connect({})  # Missing required port
            assert False, "Should have raised TurntableConnectionError"
        except TurntableConnectionError:
            pass  # Expected
        
        # Test validation methods work
        try:
            await turntable.rotate_degrees(45, 5)  # Should fail - not connected
            assert False, "Should have raised TurntableConnectionError"
        except TurntableConnectionError:
            pass  # Expected
        
        print("   ✅ Turntable connection validation works correctly")
        return True
        
    except Exception as e:
        print(f"   ❌ Turntable connection validation test failed: {e}")
        return False

async def test_device_discovery():
    """Test device discovery functionality."""
    print("🔍 Testing device discovery...")
    
    try:
        # Test ONVIF discovery (will timeout quickly since no real devices)
        devices = await discover_onvif_cameras(timeout_seconds=1)
        assert isinstance(devices, list)
        
        # Test comprehensive discovery
        all_results = await discover_all_cameras(timeout_seconds=1)
        assert isinstance(all_results, dict)
        assert 'onvif' in all_results
        assert 'zeroconf' in all_results
        assert 'errors' in all_results
        
        print(f"   ✅ Device discovery completed (found {len(devices)} ONVIF devices)")
        return True
        
    except Exception as e:
        print(f"   ❌ Device discovery test failed: {e}")
        return False

async def test_camera_context_manager():
    """Test camera async context manager functionality."""
    print("🔄 Testing camera context manager...")
    
    try:
        async with AxisVapixCameraController("test_context") as camera:
            assert camera.camera_id == "test_context"
            # Context manager should work even if not connected
        
        print("   ✅ Camera context manager works correctly")
        return True
        
    except Exception as e:
        print(f"   ❌ Camera context manager test failed: {e}")
        return False

async def test_turntable_context_manager():
    """Test turntable async context manager functionality."""
    print("🔄 Testing turntable context manager...")
    
    try:
        async with SerialTurntableController("test_context") as turntable:
            assert turntable.turntable_id == "test_context"
            # Context manager should work even if not connected
        
        print("   ✅ Turntable context manager works correctly")
        return True
        
    except Exception as e:
        print(f"   ❌ Turntable context manager test failed: {e}")
        return False

def test_error_hierarchy():
    """Test that custom exceptions inherit correctly."""
    print("⚠️  Testing HAL exception hierarchy...")
    
    try:
        from redbyte_ai.utils.exceptions import (
            RedByteAiError, CameraError, TurntableError,
            CameraConnectionError, TurntableConnectionError
        )
        
        # Test exception hierarchy
        assert issubclass(CameraConnectionError, CameraError)
        assert issubclass(CameraError, RedByteAiError)
        assert issubclass(TurntableConnectionError, TurntableError)
        assert issubclass(TurntableError, RedByteAiError)
        
        print("   ✅ HAL exception hierarchy is correct")
        return True
        
    except Exception as e:
        print(f"   ❌ HAL exception hierarchy test failed: {e}")
        return False

def test_parameter_validation():
    """Test parameter validation in HAL components."""
    print("✅ Testing parameter validation...")
    
    try:
        from redbyte_ai.utils.exceptions import CameraParameterError, TurntableMotionError
        
        # Test BaseCamera PTZ parameter validation
        camera = AxisVapixCameraController("test_validation")
        
        # Test invalid speed
        try:
            camera._validate_ptz_parameters(speed=1.5)  # Speed > 1.0
            assert False, "Should have raised CameraParameterError"
        except CameraParameterError:
            pass  # Expected
        
        # Test invalid pan range
        try:
            camera._validate_ptz_parameters(pan=200)  # Pan > 180
            assert False, "Should have raised CameraParameterError"
        except CameraParameterError:
            pass  # Expected
        
        # Test valid parameters (should not raise)
        camera._validate_ptz_parameters(pan=45, tilt=-30, zoom=2.0, speed=0.5)
        
        print("   ✅ Parameter validation works correctly")
        return True
        
    except Exception as e:
        print(f"   ❌ Parameter validation test failed: {e}")
        return False

async def main():
    """Main validation function."""
    print("🚀 RedByteAi Phase 2 HAL Validation")
    print("=" * 50)
    
    # Set up basic logging
    setup_logging(log_level_str='WARNING', console_output=True)  # Reduce noise
    
    # Track test results
    results = []
    
    # Test BaseCamera interface
    results.append(test_base_camera_interface())
    
    # Test camera controllers
    results.append(test_camera_controllers_instantiation())
    
    # Test turntable controller
    results.append(test_turntable_controller_instantiation())
    
    # Test connection validation
    results.append(await test_camera_connection_validation())
    results.append(await test_turntable_connection_validation())
    
    # Test device discovery
    results.append(await test_device_discovery())
    
    # Test context managers
    results.append(await test_camera_context_manager())
    results.append(await test_turntable_context_manager())
    
    # Test exception hierarchy
    results.append(test_error_hierarchy())
    
    # Test parameter validation
    results.append(test_parameter_validation())
    
    # Summary
    print("\n" + "=" * 50)
    print("📊 Phase 2 HAL Validation Summary:")
    
    test_names = [
        "BaseCamera Interface",
        "Camera Controller Instantiation",
        "Turntable Controller Instantiation", 
        "Camera Connection Validation",
        "Turntable Connection Validation",
        "Device Discovery",
        "Camera Context Manager",
        "Turntable Context Manager",
        "Exception Hierarchy",
        "Parameter Validation"
    ]
    
    passed = sum(results)
    total = len(results)
    
    for name, result in zip(test_names, results):
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"   {name}: {status}")
    
    print(f"\nOverall: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 Phase 2 HAL is working correctly!")
        print("Ready to proceed to Phase 3: Core Control & Synchronization")
        return 0
    else:
        print("⚠️  Some HAL components need attention before proceeding")
        return 1

if __name__ == '__main__':
    sys.exit(asyncio.run(main())) 