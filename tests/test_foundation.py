"""
Test suite for RedByteAi foundation components.

Tests configuration loading, logging setup, and exception handling.
"""

import pytest
import tempfile
import os
import yaml
import logging
from pathlib import Path

from redbyte_ai.utils.config_loader import ConfigLoader, ConfigurationError
from redbyte_ai.utils.logging_config import setup_logging, setup_redbyteai_logging
from redbyte_ai.utils.exceptions import (
    RedByteAiError,
    CameraError,
    CameraConnectionError,
    TurntableError,
    SyncManagerError,
    DeviceError,
    WorkflowError,
    ConfigurationError,
    NetworkError,
    APIError,
    FileOperationError,
    ImageProcessingError,
    VideoGenerationError,
    MotionControlError,
    BatchProcessingError,
    add_error_context
)

class TestConfigLoader:
    """Test configuration loading and validation."""
    
    def test_config_loader_initialization(self):
        """Test ConfigLoader can be initialized."""
        loader = ConfigLoader()
        assert loader.config_path.endswith(os.path.join('config', 'config.yaml'))
        assert not loader._loaded
    
    def test_load_valid_config(self):
        """Test loading a valid configuration file."""
        config_data = {
            'system': {
                'logging': {
                    'level': 'DEBUG'
                }
            },
            'cameras': [
                {
                    'id': 'test_camera',
                    'type': 'axis_vapix',
                    'ip': '192.168.1.100'
                }
            ]
        }
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            yaml.dump(config_data, f)
            temp_path = f.name
        
        try:
            loader = ConfigLoader(temp_path)
            loader.load_config()
            
            loaded_config = loader.get_config()
            assert loaded_config['system']['logging']['level'] == 'DEBUG'
            assert loader._loaded
            assert loader.get_logging_config()['level'] == 'DEBUG'
            
        finally:
            os.unlink(temp_path)
    
    def test_load_nonexistent_config_loads_defaults(self):
        """Test loading a non-existent configuration file loads defaults."""
        loader = ConfigLoader('nonexistent.yaml')
        loader.load_config()
        
        # Should not raise error, but load default config
        default_config = loader.get_config()
        assert default_config is not None
        assert 'system' in default_config
        assert 'cameras' in default_config

    def test_load_invalid_config_raises_error(self):
        """Test that loading an invalid config file raises ConfigurationError."""
        # Config with a camera missing a required 'id' field
        config_data = {
            'cameras': [
                {'type': 'onvif', 'ip': '192.168.1.101'}
            ]
        }
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            yaml.dump(config_data, f)
            temp_path = f.name

        try:
            loader = ConfigLoader(temp_path)
            with pytest.raises(ConfigurationError, match="missing required 'id' field"):
                loader.load_config()
        finally:
            os.unlink(temp_path)

    def test_camera_config_access(self):
        """Test accessing camera configurations."""
        config_data = {
            'system': {'logging': {'level': 'INFO'}},
            'cameras': [
                {
                    'id': 'camera1',
                    'type': 'axis_vapix',
                    'ip': '192.168.1.100'
                },
                {
                    'id': 'camera2',
                    'type': 'onvif',
                    'ip': '192.168.1.101'
                }
            ]
        }
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            yaml.dump(config_data, f)
            temp_path = f.name
        
        try:
            loader = ConfigLoader(temp_path)
            loader.load_config()
            
            cameras = loader.get_camera_configs()
            assert len(cameras) == 2
            
            camera1 = loader.get_camera_config('camera1')
            assert camera1 is not None
            assert camera1['type'] == 'axis_vapix'
            
            assert loader.get_camera_config('nonexistent') is None
        finally:
            os.unlink(temp_path)

class TestLoggingConfig:
    """Test logging configuration."""
    
    def test_setup_logging_console_only(self):
        """Test setting up console-only logging."""
        logger = setup_logging(
            log_level_str='DEBUG',
            console_output=True,
            colored_console=False
        )
        
        assert logger.level == logging.DEBUG
        assert len(logger.handlers) >= 1
        assert isinstance(logger.handlers[0], logging.StreamHandler)
    
    def test_setup_logging_with_file(self):
        """Test setting up logging with file output."""
        with tempfile.TemporaryDirectory() as temp_dir:
            try:
                log_file = os.path.join(temp_dir, 'test.log')

                logger = setup_logging(
                    log_level_str='INFO',
                    log_file_path=log_file,
                    console_output=True
                )

                assert logger.level == logging.INFO
                assert len(logger.handlers) >= 2  # Console + file

                logger.info("Test message")
                assert os.path.exists(log_file)
            finally:
                # Shutdown logging to release file handles before the directory is removed.
                logging.shutdown()
    
    def test_setup_redbyteai_logging(self):
        """Test RedByteAi-specific logging setup."""
        logger = setup_redbyteai_logging()
        
        assert logger is not None
        assert isinstance(logger, logging.Logger)

class TestExceptions:
    """Test custom exception classes."""
    
    def test_exception_hierarchy(self):
        """Test that custom exceptions inherit correctly."""
        assert issubclass(CameraConnectionError, RedByteAiError)
        assert issubclass(TurntableError, RedByteAiError)
        assert issubclass(SyncManagerError, RedByteAiError)
    
    def test_exception_instantiation(self):
        """Test creating exception instances."""
        error = CameraConnectionError("Connection failed")
        assert str(error) == "Connection failed"
        assert isinstance(error, RedByteAiError)
    
    @pytest.mark.parametrize("original_exc, context, expected_msg", [
        (ValueError("Original error"), "Camera operation", "Camera operation: Original error"),
        (TypeError("Bad type"), "Workflow execution", "Workflow execution: Bad type")
    ])
    def test_add_error_context(self, original_exc, context, expected_msg):
        """Test adding context to exceptions."""
        enhanced = add_error_context(original_exc, context)
        
        assert expected_msg in str(enhanced)
        assert enhanced.__cause__ is original_exc

class TestIntegration:
    """Integration tests for foundation components."""
    
    def test_config_and_logging_integration(self):
        """Test that config loader works with logging setup."""
        config_data = {
            'system': {
                'logging': {
                    'level': 'WARNING',
                    'log_file': 'test_integration.log'
                }
            },
            'cameras': [
                {
                    'id': 'test_camera',
                    'type': 'axis_vapix',
                    'ip': '192.168.1.100'
                }
            ]
        }
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            yaml.dump(config_data, f)
            temp_path = f.name
        
        try:
            loader = ConfigLoader(temp_path)
            loader.load_config()
            
            logger = setup_redbyteai_logging(loader)
            
            assert logger.level == logging.WARNING
        finally:
            os.unlink(temp_path)
            # Also shutdown logging here to be safe for subsequent tests
            logging.shutdown()

if __name__ == '__main__':
    pytest.main([__file__]) 