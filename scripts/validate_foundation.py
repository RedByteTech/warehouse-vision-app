#!/usr/bin/env python3
"""
RedByteAi Foundation Validation Script.

This script validates that the foundation components of RedByteAi are working correctly:
- Configuration loading
- Logging setup
- Exception handling
- Basic system integration
"""

import sys
import os
import tempfile
import yaml
from pathlib import Path

# Add the parent directory to the path so we can import redbyte_ai modules
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

try:
    from redbyte_ai.utils.config_loader import ConfigLoader, ConfigurationError
    from redbyte_ai.utils.logging_config import setup_redbyteai_logging, log_system_info
    from redbyte_ai.utils.exceptions import RedByteAiError, CameraConnectionError
except ImportError as e:
    print(f"❌ Error importing RedByteAi modules: {e}")
    print("Make sure you're running this from the project root directory")
    sys.exit(1)

def test_configuration():
    """Test configuration loading."""
    print("🔧 Testing configuration loading...")
    
    # Create a test configuration
    test_config = {
        'system': {
            'log_level': 'INFO',
            'log_file': 'logs/validation.log'
        },
        'cameras': [
            {
                'id': 'test_camera',
                'type': 'axis_vapix',
                'ip': '192.168.1.100',
                'username': 'admin',
                'password': 'test'
            }
        ],
        'turntable': {
            'id': 'test_turntable',
            'type': 'serial_stepper',
            'port': 'COM3',
            'baud_rate': 115200
        }
    }
    
    # Write to temporary file
    with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
        yaml.dump(test_config, f)
        temp_config_path = f.name
    
    try:
        # Test config loading
        loader = ConfigLoader(temp_config_path)
        config = loader.load_config()
        
        # Test configuration access
        assert loader.get('system.log_level') == 'INFO'
        assert len(loader.get_camera_configs()) == 1
        assert loader.get_camera_config('test_camera')['type'] == 'axis_vapix'
        assert loader.get_turntable_port() == 'COM3'
        
        # Test validation
        loader.validate_config()
        
        print("   ✅ Configuration loading works correctly")
        return loader
        
    except Exception as e:
        print(f"   ❌ Configuration test failed: {e}")
        return None
    finally:
        os.unlink(temp_config_path)

def test_logging(config_loader=None):
    """Test logging setup."""
    print("📝 Testing logging setup...")
    
    try:
        # Test logging setup
        logger = setup_redbyteai_logging(config_loader)
        
        # Test different log levels
        logger.debug("Debug message")
        logger.info("Info message")
        logger.warning("Warning message")
        logger.error("Error message")
        
        # Test system info logging
        log_system_info(logger)
        
        print("   ✅ Logging setup works correctly")
        return logger
        
    except Exception as e:
        print(f"   ❌ Logging test failed: {e}")
        return None

def test_exceptions():
    """Test custom exceptions."""
    print("⚠️  Testing exception handling...")
    
    try:
        # Test exception creation
        error = CameraConnectionError("Test connection error")
        assert isinstance(error, RedByteAiError)
        assert str(error) == "Test connection error"
        
        # Test exception raising and catching
        try:
            raise error
        except RedByteAiError as caught:
            assert caught is error
        
        print("   ✅ Exception handling works correctly")
        return True
        
    except Exception as e:
        print(f"   ❌ Exception test failed: {e}")
        return False

def test_integration():
    """Test integration between components."""
    print("🔗 Testing component integration...")
    
    try:
        # Create test config with logging settings
        test_config = {
            'system': {
                'log_level': 'DEBUG',
                'log_file': None  # Console only for this test
            },
            'cameras': [
                {
                    'id': 'integration_test_camera',
                    'type': 'onvif',
                    'ip': '192.168.1.200'
                }
            ]
        }
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            yaml.dump(test_config, f)
            temp_config_path = f.name
        
        try:
            # Load config
            loader = ConfigLoader(temp_config_path)
            loader.load_config()
            
            # Set up logging using config
            logger = setup_redbyteai_logging(loader)
            
            # Test that logging works with config
            logger.info("Integration test: Config and logging working together")
            
            # Test exception logging
            try:
                raise CameraConnectionError("Integration test error")
            except CameraConnectionError as e:
                logger.error(f"Caught expected error: {e}")
            
            print("   ✅ Component integration works correctly")
            return True
            
        finally:
            os.unlink(temp_config_path)
            
    except Exception as e:
        print(f"   ❌ Integration test failed: {e}")
        return False

def main():
    """Main validation function."""
    print("🚀 RedByteAi Foundation Validation")
    print("=" * 50)
    
    # Track test results
    results = []
    
    # Test configuration
    config_loader = test_configuration()
    results.append(config_loader is not None)
    
    # Test logging
    logger = test_logging(config_loader)
    results.append(logger is not None)
    
    # Test exceptions
    exceptions_ok = test_exceptions()
    results.append(exceptions_ok)
    
    # Test integration
    integration_ok = test_integration()
    results.append(integration_ok)
    
    # Summary
    print("\n" + "=" * 50)
    print("📊 Validation Summary:")
    
    test_names = [
        "Configuration Loading",
        "Logging Setup", 
        "Exception Handling",
        "Component Integration"
    ]
    
    passed = sum(results)
    total = len(results)
    
    for name, result in zip(test_names, results):
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"   {name}: {status}")
    
    print(f"\nOverall: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All foundation components are working correctly!")
        print("Ready to proceed to Phase 2: Hardware Abstraction Layer")
        return 0
    else:
        print("⚠️  Some foundation components need attention before proceeding")
        return 1

if __name__ == '__main__':
    sys.exit(main()) 