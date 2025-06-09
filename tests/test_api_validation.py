"""
Test suite for API configuration validation endpoints.

This module provides comprehensive tests for the /api/config/validate endpoint,
covering schema validation, device validation, edge cases, and error handling.
"""

import json
import tempfile
from pathlib import Path
from typing import Any, Dict

import pytest
from fastapi.testclient import TestClient

from redbyte_ai.iface.api import create_api_server
from redbyte_ai.utils.config_loader import ConfigLoader


@pytest.fixture
def api_client():
    """Create a FastAPI test client for testing."""
    # Create a temporary config for testing
    test_config = {
        "system": {
            "name": "Test System",
            "logging": {"level": "INFO", "console_output": True, "file_output": False}
        },
        "cameras": {},
        "synchronization": {"method": "ntp", "tolerance_ms": 10},
        "workflows": {"default_output_directory": "test_outputs", "image_format": "jpeg"}
    }
    
    # Create temporary config file
    with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
        import yaml
        yaml.dump(test_config, f)
        config_path = f.name
    
    try:
        api_server = create_api_server(config_path=config_path, debug=True)
        client = TestClient(api_server.app)
        yield client
    finally:
        # Clean up temporary file
        Path(config_path).unlink(missing_ok=True)


class TestConfigValidationEndpoint:
    """Test cases for the /api/config/validate endpoint."""

    def test_validate_minimal_valid_config(self, api_client):
        """Test validation of minimal valid configuration."""
        config = {
            "system": {"name": "Test System"},
            "cameras": {},
        }
        
        response = api_client.post("/api/config/validate", json={
            "config": config,
            "validate_devices": True,
            "validate_connectivity": False
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["valid"] is True
        assert data["data"]["summary"]["schema_validation"] == "passed"

    def test_validate_complete_valid_config(self, api_client):
        """Test validation of complete valid configuration."""
        config = {
            "system": {
                "name": "Complete Test System",
                "logging": {
                    "level": "INFO",
                    "console_output": True,
                    "file_output": True,
                    "log_directory": "logs"
                }
            },
            "cameras": {
                "camera1": {
                    "type": "demo",
                    "connection_params": {},
                    "auto_connect": True
                },
                "camera2": {
                    "type": "onvif",
                    "connection_params": {
                        "ip_address": "192.168.1.100",
                        "username": "admin",
                        "password": "password"
                    },
                    "auto_connect": False
                }
            },
            "turntable": {
                "port": "/dev/ttyUSB0",
                "baudrate": 9600,
                "timeout": 1.0
            },
            "synchronization": {
                "method": "ntp",
                "ntp_servers": ["pool.ntp.org"],
                "sync_interval": 300,
                "tolerance_ms": 10
            },
            "workflows": {
                "default_output_directory": "outputs",
                "image_format": "jpeg",
                "image_quality": 95
            }
        }
        
        response = api_client.post("/api/config/validate", json={
            "config": config,
            "validate_devices": True,
            "validate_connectivity": False
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["valid"] is True
        assert data["data"]["summary"]["camera_count"] == 2
        assert data["data"]["summary"]["turntable_validation"] == "passed"

    def test_validate_cameras_as_list(self, api_client):
        """Test validation of cameras configured as a list."""
        config = {
            "system": {"name": "Test System"},
            "cameras": [
                {
                    "id": "cam1",
                    "type": "demo",
                    "connection_params": {},
                    "auto_connect": True
                },
                {
                    "id": "cam2",
                    "type": "axis",
                    "connection_params": {
                        "hostname": "camera.local",
                        "username": "admin"
                    }
                }
            ]
        }
        
        response = api_client.post("/api/config/validate", json={
            "config": config,
            "validate_devices": True
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["valid"] is True
        assert data["data"]["summary"]["camera_count"] == 2

    def test_validate_invalid_camera_type(self, api_client):
        """Test validation of invalid camera type."""
        config = {
            "system": {"name": "Test System"},
            "cameras": {
                "camera1": {
                    "type": "invalid_type",
                    "connection_params": {}
                }
            }
        }
        
        response = api_client.post("/api/config/validate", json={
            "config": config,
            "validate_devices": True
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["valid"] is False
        assert len(data["data"]["errors"]) > 0
        assert any("Invalid camera type" in error["message"] for error in data["data"]["errors"])

    def test_validate_missing_camera_type(self, api_client):
        """Test validation of camera missing required type field."""
        config = {
            "system": {"name": "Test System"},
            "cameras": {
                "camera1": {
                    "connection_params": {"ip_address": "192.168.1.100"}
                }
            }
        }
        
        response = api_client.post("/api/config/validate", json={
            "config": config,
            "validate_devices": True
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["valid"] is False
        assert any("missing required 'type' field" in error["message"] for error in data["data"]["errors"])

    def test_validate_invalid_logging_level(self, api_client):
        """Test validation of invalid logging level."""
        config = {
            "system": {
                "name": "Test System",
                "logging": {
                    "level": "INVALID_LEVEL"
                }
            }
        }
        
        response = api_client.post("/api/config/validate", json={
            "config": config,
            "validate_devices": True
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["valid"] is False
        assert any("Invalid logging level" in error["message"] for error in data["data"]["errors"])

    def test_validate_invalid_sync_method(self, api_client):
        """Test validation of invalid synchronization method."""
        config = {
            "system": {"name": "Test System"},
            "synchronization": {
                "method": "invalid_method",
                "tolerance_ms": 10
            }
        }
        
        response = api_client.post("/api/config/validate", json={
            "config": config,
            "validate_devices": True
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["valid"] is False
        assert any("Invalid synchronization method" in error["message"] for error in data["data"]["errors"])

    def test_validate_invalid_image_format(self, api_client):
        """Test validation of invalid image format."""
        config = {
            "system": {"name": "Test System"},
            "workflows": {
                "image_format": "bmp",  # Not supported
                "image_quality": 95
            }
        }
        
        response = api_client.post("/api/config/validate", json={
            "config": config,
            "validate_devices": True
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["valid"] is False
        assert any("Invalid image format" in error["message"] for error in data["data"]["errors"])

    def test_validate_invalid_image_quality(self, api_client):
        """Test validation of invalid image quality."""
        config = {
            "system": {"name": "Test System"},
            "workflows": {
                "image_format": "jpeg",
                "image_quality": 150  # Out of range
            }
        }
        
        response = api_client.post("/api/config/validate", json={
            "config": config,
            "validate_devices": True
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["valid"] is False
        assert any("between 1 and 100" in error["message"] for error in data["data"]["errors"])

    def test_validate_turntable_missing_port(self, api_client):
        """Test validation of turntable configuration missing port."""
        config = {
            "system": {"name": "Test System"},
            "turntable": {
                "baudrate": 9600,
                "timeout": 1.0
            }
        }
        
        response = api_client.post("/api/config/validate", json={
            "config": config,
            "validate_devices": True
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["valid"] is False
        assert any("missing required 'port' field" in error["message"] for error in data["data"]["errors"])

    def test_validate_no_cameras_warning(self, api_client):
        """Test validation generates warning when no cameras are configured."""
        config = {
            "system": {"name": "Test System"},
        }
        
        response = api_client.post("/api/config/validate", json={
            "config": config,
            "validate_devices": True
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["valid"] is True  # Valid but with warnings
        assert len(data["data"]["warnings"]) > 0
        assert any("No cameras configured" in warning["message"] for warning in data["data"]["warnings"])

    def test_validate_network_camera_without_address_warning(self, api_client):
        """Test validation generates warning for network cameras without IP/hostname."""
        config = {
            "system": {"name": "Test System"},
            "cameras": {
                "camera1": {
                    "type": "onvif",
                    "connection_params": {
                        "username": "admin",
                        "password": "password"
                        # Missing ip_address/hostname
                    }
                }
            }
        }
        
        response = api_client.post("/api/config/validate", json={
            "config": config,
            "validate_devices": True
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert len(data["data"]["warnings"]) > 0
        assert any("should specify ip_address or hostname" in warning["message"] for warning in data["data"]["warnings"])

    def test_validate_with_connectivity_check(self, api_client):
        """Test validation with connectivity checking enabled."""
        config = {
            "system": {"name": "Test System"},
            "cameras": {
                "camera1": {
                    "type": "demo",
                    "connection_params": {}
                }
            }
        }
        
        response = api_client.post("/api/config/validate", json={
            "config": config,
            "validate_devices": True,
            "validate_connectivity": True
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        # Should include warning about connectivity validation not being fully implemented
        assert any("not fully implemented" in warning["message"] for warning in data["data"]["warnings"])

    def test_validate_malformed_config(self, api_client):
        """Test validation of malformed configuration structure."""
        config = "not a dictionary"
        
        response = api_client.post("/api/config/validate", json={
            "config": config,
            "validate_devices": True
        })
        
        # FastAPI/Pydantic returns 422 for invalid request body structure
        assert response.status_code == 422  # Unprocessable Entity due to malformed input


class TestConfigValidationFileEndpoint:
    """Test cases for the /api/config/validate/file endpoint."""

    def test_validate_yaml_file(self, api_client):
        """Test validation of uploaded YAML configuration file."""
        config = {
            "system": {"name": "Test System"},
            "cameras": {
                "camera1": {
                    "type": "demo",
                    "connection_params": {}
                }
            }
        }
        
        # Create temporary YAML file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            import yaml
            yaml.dump(config, f)
            yaml_path = f.name
        
        try:
            with open(yaml_path, 'rb') as f:
                response = api_client.post(
                    "/api/config/validate/file",
                    files={"file": ("config.yaml", f, "application/x-yaml")},
                    params={"validate_devices": True, "validate_connectivity": False}
                )
            
            assert response.status_code == 200
            data = response.json()
            assert data["success"] is True
            assert data["data"]["valid"] is True
        finally:
            Path(yaml_path).unlink(missing_ok=True)

    def test_validate_json_file(self, api_client):
        """Test validation of uploaded JSON configuration file."""
        config = {
            "system": {"name": "Test System"},
            "cameras": {
                "camera1": {
                    "type": "demo",
                    "connection_params": {}
                }
            }
        }
        
        # Create temporary JSON file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(config, f)
            json_path = f.name
        
        try:
            with open(json_path, 'rb') as f:
                response = api_client.post(
                    "/api/config/validate/file",
                    files={"file": ("config.json", f, "application/json")},
                    params={"validate_devices": True}
                )
            
            assert response.status_code == 200
            data = response.json()
            assert data["success"] is True
            assert data["data"]["valid"] is True
        finally:
            Path(json_path).unlink(missing_ok=True)

    def test_validate_invalid_file_format(self, api_client):
        """Test validation of invalid file format."""
        # Create temporary text file with invalid content
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
            f.write("This is not YAML or JSON")
            txt_path = f.name
        
        try:
            with open(txt_path, 'rb') as f:
                response = api_client.post(
                    "/api/config/validate/file",
                    files={"file": ("config.txt", f, "text/plain")},
                    params={"validate_devices": True}
                )
            
            assert response.status_code == 400
            data = response.json()
            assert "Configuration must be a JSON object/YAML mapping" in data["detail"]
        finally:
            Path(txt_path).unlink(missing_ok=True)


class TestConfigSchemaEndpoint:
    """Test cases for the /api/config/schema endpoint."""

    def test_get_config_schema(self, api_client):
        """Test retrieval of configuration schema."""
        response = api_client.get("/api/config/schema")
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        
        schema = data["data"]
        assert schema["type"] == "object"
        assert "properties" in schema
        assert "system" in schema["properties"]
        assert "cameras" in schema["properties"]
        assert "turntable" in schema["properties"]


@pytest.mark.integration
class TestConfigValidationIntegration:
    """Integration tests for configuration validation with actual ConfigLoader."""

    def test_validate_against_real_config_loader(self, api_client):
        """Test validation integrates properly with ConfigLoader validation."""
        # This test ensures our API validation matches ConfigLoader behavior
        config = {
            "cameras": [
                {
                    "id": "test_camera",
                    "type": "demo"
                    # Missing connection_params - this should be handled gracefully
                }
            ]
        }
        
        response = api_client.post("/api/config/validate", json={
            "config": config,
            "validate_devices": True
        })
        
        assert response.status_code == 200
        data = response.json()
        # Should validate successfully since connection_params is optional for demo cameras
        assert data["success"] is True

    def test_validation_summary_completeness(self, api_client):
        """Test that validation summary includes all expected fields."""
        config = {
            "system": {"name": "Test"},
            "cameras": {"cam1": {"type": "demo"}},
            "turntable": {"port": "/dev/ttyUSB0"},
            "synchronization": {"method": "ntp"},
            "workflows": {"image_format": "jpeg"}
        }
        
        response = api_client.post("/api/config/validate", json={
            "config": config,
            "validate_devices": True
        })
        
        assert response.status_code == 200
        data = response.json()
        summary = data["data"]["summary"]
        
        # Check all expected summary fields are present
        expected_fields = [
            "schema_validation", "system_validation", "camera_count", 
            "camera_validation", "turntable_validation", "synchronization_validation",
            "workflow_validation", "total_errors", "total_warnings", "overall_status"
        ]
        
        for field in expected_fields:
            assert field in summary, f"Missing summary field: {field}" 