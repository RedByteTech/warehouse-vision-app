#!/usr/bin/env python3
"""
Demo script for the configuration validation API.

This script demonstrates the new /api/config/validate endpoints
and shows how they can be used to validate RedByteAi configurations.
"""

import json
import tempfile
from pathlib import Path

import requests
import yaml

# Sample configurations for testing
VALID_CONFIG = {
    "system": {
        "name": "Demo System",
        "logging": {
            "level": "INFO",
            "console_output": True,
            "file_output": True,
            "log_directory": "logs"
        }
    },
    "cameras": {
        "demo_camera": {
            "type": "demo",
            "connection_params": {},
            "auto_connect": True
        },
        "network_camera": {
            "type": "onvif",
            "connection_params": {
                "ip_address": "192.168.1.100",
                "username": "admin",
                "password": "password123"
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

INVALID_CONFIG = {
    "system": {
        "name": "Invalid System",
        "logging": {
            "level": "INVALID_LEVEL"  # This will cause an error
        }
    },
    "cameras": {
        "bad_camera": {
            "type": "unsupported_type",  # This will cause an error
            "connection_params": {}
        }
    },
    "turntable": {
        # Missing required 'port' field - this will cause an error
        "baudrate": 9600
    },
    "workflows": {
        "image_format": "unsupported_format",  # This will cause an error
        "image_quality": 150  # Out of range - this will cause an error
    }
}


def demo_json_validation(api_url: str):
    """Demonstrate JSON configuration validation."""
    print("=" * 60)
    print("JSON Configuration Validation Demo")
    print("=" * 60)
    
    # Test valid configuration
    print("\n1. Testing VALID configuration:")
    print("-" * 40)
    
    response = requests.post(f"{api_url}/api/config/validate", json={
        "config": VALID_CONFIG,
        "validate_devices": True,
        "validate_connectivity": False
    })
    
    if response.status_code == 200:
        data = response.json()
        print(f"✅ Validation Result: {'VALID' if data['data']['valid'] else 'INVALID'}")
        print(f"📊 Summary: {json.dumps(data['data']['summary'], indent=2)}")
        if data['data']['warnings']:
            print(f"⚠️  Warnings: {len(data['data']['warnings'])} found")
            for warning in data['data']['warnings']:
                print(f"   - {warning['field']}: {warning['message']}")
    else:
        print(f"❌ Error: {response.status_code} - {response.text}")
    
    # Test invalid configuration
    print("\n2. Testing INVALID configuration:")
    print("-" * 40)
    
    response = requests.post(f"{api_url}/api/config/validate", json={
        "config": INVALID_CONFIG,
        "validate_devices": True,
        "validate_connectivity": False
    })
    
    if response.status_code == 200:
        data = response.json()
        print(f"❌ Validation Result: {'VALID' if data['data']['valid'] else 'INVALID'}")
        print(f"🚨 Errors: {len(data['data']['errors'])} found")
        for error in data['data']['errors']:
            print(f"   - {error['field']}: {error['message']}")
        print(f"📊 Summary: {json.dumps(data['data']['summary'], indent=2)}")
    else:
        print(f"❌ Error: {response.status_code} - {response.text}")


def demo_file_validation(api_url: str):
    """Demonstrate file upload validation."""
    print("\n" + "=" * 60)
    print("File Upload Validation Demo")
    print("=" * 60)
    
    # Create temporary YAML file
    with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
        yaml.dump(VALID_CONFIG, f, default_flow_style=False)
        yaml_path = f.name
    
    try:
        print("\n1. Testing YAML file upload:")
        print("-" * 40)
        
        with open(yaml_path, 'rb') as f:
            files = {'file': ('config.yaml', f, 'application/x-yaml')}
            data = {'validate_devices': True, 'validate_connectivity': False}
            response = requests.post(f"{api_url}/api/config/validate/file", files=files, params=data)
        
        if response.status_code == 200:
            result = response.json()
            print(f"✅ File Validation Result: {'VALID' if result['data']['valid'] else 'INVALID'}")
            print(f"📊 Camera Count: {result['data']['summary']['camera_count']}")
            print(f"🔧 Turntable: {result['data']['summary']['turntable_validation']}")
        else:
            print(f"❌ Error: {response.status_code} - {response.text}")
    finally:
        Path(yaml_path).unlink(missing_ok=True)
    
    # Test invalid file
    print("\n2. Testing invalid file format:")
    print("-" * 40)
    
    with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
        f.write("This is not valid YAML or JSON")
        txt_path = f.name
    
    try:
        with open(txt_path, 'rb') as f:
            files = {'file': ('invalid.txt', f, 'text/plain')}
            response = requests.post(f"{api_url}/api/config/validate/file", files=files)
        
        if response.status_code == 400:
            print(f"✅ Expected error caught: {response.json()['detail']}")
        else:
            print(f"❌ Unexpected response: {response.status_code} - {response.text}")
    finally:
        Path(txt_path).unlink(missing_ok=True)


def demo_schema_endpoint(api_url: str):
    """Demonstrate configuration schema retrieval."""
    print("\n" + "=" * 60)
    print("Configuration Schema Demo")
    print("=" * 60)
    
    response = requests.get(f"{api_url}/api/config/schema")
    
    if response.status_code == 200:
        data = response.json()
        schema = data['data']
        print("✅ Schema retrieved successfully!")
        print(f"📝 Schema type: {schema['type']}")
        print(f"🔧 Available properties: {list(schema['properties'].keys())}")
        
        # Show camera types
        camera_schema = schema['properties']['cameras']['oneOf'][1]['items']['properties']['type']
        print(f"📷 Supported camera types: {camera_schema['enum']}")
        
        # Show image formats
        workflow_schema = schema['properties']['workflows']['properties']
        if 'image_format' in workflow_schema:
            print(f"🖼️  Supported image formats: {workflow_schema['image_format']['enum']}")
    else:
        print(f"❌ Error: {response.status_code} - {response.text}")


def main():
    """Main demo function."""
    api_url = "http://localhost:8000"  # Default FastAPI server URL
    
    print("🚀 RedByteAi Configuration Validation API Demo")
    print(f"🌐 API URL: {api_url}")
    
    try:
        # Check if API is available
        response = requests.get(f"{api_url}/api/system/status", timeout=5)
        if response.status_code != 200:
            print(f"❌ API not available at {api_url}")
            print("💡 Make sure the RedByteAi API server is running:")
            print("   python -m redbyte_ai.iface.api")
            return
    except requests.exceptions.RequestException:
        print(f"❌ Could not connect to API at {api_url}")
        print("💡 Make sure the RedByteAi API server is running:")
        print("   python -m redbyte_ai.iface.api")
        return
    
    # Run demos
    demo_json_validation(api_url)
    demo_file_validation(api_url)
    demo_schema_endpoint(api_url)
    
    print("\n" + "=" * 60)
    print("✅ Demo completed successfully!")
    print("📚 Try the interactive API docs at: " + f"{api_url}/docs")
    print("=" * 60)


if __name__ == "__main__":
    main() 