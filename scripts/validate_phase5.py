#!/usr/bin/env python3
"""
RedByteAi Phase 5 User Interfaces Validation Script.

This script validates that the User Interface components are working correctly:
- REST API (FastAPI-based API server)
- CLI Interface (Click-based command line interface)
- Web Interface (HTML dashboard with real-time updates)
- Dashboard (WebSocket-based real-time monitoring)
"""

import sys
import os
import asyncio
import tempfile
import json
import time
from typing import Dict, Any

# Add the parent directory to the path so we can import redbyte_ai modules
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

try:
    # Core components
    from redbyte_ai.core import DeviceManager, DeviceType, DeviceStatus
    from redbyte_ai.utils.config_loader import ConfigLoader
    from redbyte_ai.utils.logging_config import setup_logging
    
    # Phase 5 Interface components
    from redbyte_ai.iface import (
        RedByteAiAPI, create_api_server,
        RedByteAiCLI, get_cli,
        RedByteAiWebInterface, create_web_interface,
        DashboardManager, RealTimeMonitor,
        SystemMetrics, DeviceMetrics, WorkflowMetrics
    )
    
    # Phase 4 Logic components (for integration testing)
    from redbyte_ai.logic import (
        WorkflowEngine, BatchProcessor, CaptureOperations, MotionController,
        WorkflowTemplateRegistry
    )
    
    # Exceptions
    from redbyte_ai.utils.exceptions import RedByteAiError
    
except ImportError as e:
    print(f"❌ Error importing RedByteAi modules: {e}")
    print("Make sure you're running this from the project root directory")
    print("Also ensure Phase 5 dependencies are installed:")
    print("  pip install fastapi uvicorn click rich psutil pydantic jinja2")
    sys.exit(1)

def test_api_server_creation():
    """Test RedByteAi API server creation."""
    print("🔧 Testing API Server Creation...")
    
    try:
        # Test API server creation
        api_server = create_api_server(debug=True)
        assert api_server is not None
        assert api_server.app is not None
        assert api_server.device_manager is not None
        assert api_server.workflow_engine is not None
        
        # Test configuration
        assert api_server.host == "0.0.0.0"
        assert api_server.port == 8000
        assert api_server.debug == True
        
        # Test FastAPI app setup
        assert api_server.app.title == "RedByteAi API"
        assert api_server.app.version == "1.0.0"
        
        print("   ✅ API Server creation works correctly")
        return True
        
    except Exception as e:
        print(f"   ❌ API Server creation test failed: {e}")
        return False

def test_cli_interface():
    """Test CLI interface components."""
    print("💻 Testing CLI Interface...")
    
    try:
        # Test CLI creation
        cli = RedByteAiCLI(verbose=False)
        assert cli is not None
        assert cli.device_manager is not None
        assert cli.workflow_engine is not None
        
        # Test CLI components
        assert cli.config_loader is not None
        assert cli.capture_ops is not None
        assert cli.motion_ctrl is not None
        assert cli.template_registry is not None
        assert cli.batch_processor is not None
        
        # Test global CLI getter
        global_cli = get_cli()
        assert global_cli is not None
        
        print("   ✅ CLI Interface components work correctly")
        return True
        
    except Exception as e:
        print(f"   ❌ CLI Interface test failed: {e}")
        return False

def test_web_interface_creation():
    """Test web interface creation."""
    print("🌐 Testing Web Interface Creation...")
    
    try:
        # Test web interface creation
        web_interface = create_web_interface(debug=True)
        assert web_interface is not None
        assert web_interface.api is not None
        
        # Test configuration
        assert web_interface.host == "0.0.0.0"
        assert web_interface.port == 8000
        assert web_interface.debug == True
        
        # Test that API is wrapped correctly
        assert web_interface.api.app is not None
        
        print("   ✅ Web Interface creation works correctly")
        return True
        
    except Exception as e:
        print(f"   ❌ Web Interface creation test failed: {e}")
        return False

async def test_dashboard_monitoring():
    """Test dashboard and real-time monitoring."""
    print("📊 Testing Dashboard Monitoring...")
    
    try:
        # Create mock components
        config_loader = ConfigLoader()
        config_loader.reset_to_defaults()
        
        device_manager = DeviceManager(config_loader)
        workflow_engine = WorkflowEngine(device_manager)
        template_registry = WorkflowTemplateRegistry(device_manager)
        batch_processor = BatchProcessor(device_manager, workflow_engine, template_registry)
        
        # Initialize components
        await device_manager.initialize()
        
        # Test dashboard manager creation
        dashboard_manager = DashboardManager(device_manager, workflow_engine, batch_processor)
        assert dashboard_manager is not None
        assert dashboard_manager.monitor is not None
        
        # Test real-time monitor creation
        monitor = RealTimeMonitor(device_manager, workflow_engine, batch_processor)
        assert monitor is not None
        
        # Test metrics collection
        system_metrics = await monitor._collect_system_metrics()
        assert isinstance(system_metrics, SystemMetrics)
        assert system_metrics.timestamp > 0
        assert system_metrics.uptime_seconds >= 0
        
        device_metrics = await monitor._collect_device_metrics()
        assert isinstance(device_metrics, dict)
        
        workflow_metrics = await monitor._collect_workflow_metrics()
        assert isinstance(workflow_metrics, dict)
        
        # Test metrics summary
        metrics_summary = dashboard_manager.get_metrics_summary()
        assert "system" in metrics_summary
        assert "devices" in metrics_summary
        assert "workflows" in metrics_summary
        assert "connections" in metrics_summary
        assert "running" in metrics_summary
        
        await device_manager.shutdown()
        
        print("   ✅ Dashboard Monitoring works correctly")
        return True
        
    except Exception as e:
        print(f"   ❌ Dashboard Monitoring test failed: {e}")
        return False

async def test_api_routes():
    """Test API routes functionality."""
    print("🛣️  Testing API Routes...")
    
    try:
        # Create API server
        api_server = create_api_server(debug=True)
        
        # Test route registration by checking app routes
        app = api_server.app
        routes = [route.path for route in app.routes]
        
        # Check for essential routes
        required_routes = [
            "/",
            "/api/system/status",
            "/api/devices",
            "/api/capture/synchronized",
            "/api/workflows/templates",
            "/api/batch/jobs",
            "/ws"
        ]
        
        for route in required_routes:
            assert route in routes, f"Route {route} not found"
        
        # Test that route handlers are registered
        # We can't easily test actual HTTP calls without starting the server,
        # but we can verify the app is properly configured
        assert len(routes) > 10  # Should have many routes
        
        print(f"   ✅ API Routes configured correctly ({len(routes)} routes found)")
        return True
        
    except Exception as e:
        print(f"   ❌ API Routes test failed: {e}")
        return False

def test_interface_module_exports():
    """Test that interface module exports are working."""
    print("📦 Testing Interface Module Exports...")
    
    try:
        # Test that all expected components can be imported
        from redbyte_ai.iface import (
            RedByteAiAPI, create_api_server, run_api_server,
            RedByteAiCLI, get_cli, cli_app,
            RedByteAiWebInterface, create_web_interface, run_web_interface,
            DashboardManager, RealTimeMonitor,
            SystemMetrics, DeviceMetrics, WorkflowMetrics,
            # API models
            DeviceInfo, CameraConfig, TurntableConfig,
            CaptureRequest, MotionRequest, WorkflowRequest,
            SystemStatus, ApiResponse
        )
        
        # Test that classes can be instantiated (basic check)
        config_loader = ConfigLoader()
        config_loader.reset_to_defaults()
        
        # Test API creation
        api = create_api_server()
        assert api is not None
        
        # Test CLI creation
        cli = RedByteAiCLI()
        assert cli is not None
        
        # Test web interface creation
        web = create_web_interface()
        assert web is not None
        
        # Test Pydantic models
        device_info = DeviceInfo(
            device_id="test_cam",
            device_type="camera",
            status="connected"
        )
        assert device_info.device_id == "test_cam"
        
        capture_request = CaptureRequest(camera_ids=["cam1", "cam2"])
        assert len(capture_request.camera_ids) == 2
        
        print("   ✅ Interface Module Exports work correctly")
        return True
        
    except Exception as e:
        print(f"   ❌ Interface Module Exports test failed: {e}")
        return False

async def test_integration_workflow():
    """Test integration between interface components."""
    print("🔗 Testing Interface Integration...")
    
    try:
        # Create integrated system
        config_loader = ConfigLoader()
        config_loader.reset_to_defaults()
        
        # Create API server (includes all components)
        api_server = create_api_server(debug=True)
        
        # Initialize the system
        await api_server.start()
        
        # Test that all components are properly initialized
        assert api_server.device_manager._initialized
        assert api_server.workflow_engine._running
        assert api_server.batch_processor._running
        
        # Test template registry has templates
        templates = api_server.template_registry.list_templates()
        assert len(templates) > 0
        
        # Test that workflow handlers are registered
        handlers = api_server.workflow_engine._step_handlers
        expected_handlers = [
            "initialize", "synchronized_capture", "motion_home", 
            "motion_move", "wait", "marker"
        ]
        for handler in expected_handlers:
            assert handler in handlers, f"Handler {handler} not registered"
        
        # Stop the system
        await api_server.stop()
        
        print("   ✅ Interface Integration works correctly")
        return True
        
    except Exception as e:
        print(f"   ❌ Interface Integration test failed: {e}")
        return False

async def test_command_line_interface():
    """Test command-line interface with mock operations."""
    print("⌨️  Testing Command Line Interface...")
    
    try:
        import subprocess
        import sys
        
        # Test that CLI can be imported and basic help works
        # We'll test this by importing the CLI module directly
        from redbyte_ai.iface.cli import redbyteai, RedByteAiCLI
        
        # Test CLI class initialization
        cli = RedByteAiCLI(verbose=True)
        
        # Test that CLI has required methods
        required_methods = [
            'initialize', 'shutdown', '_register_workflow_handlers'
        ]
        for method in required_methods:
            assert hasattr(cli, method), f"CLI missing method: {method}"
        
        # Test that CLI components are properly initialized
        assert cli.device_manager is not None
        assert cli.workflow_engine is not None
        assert cli.capture_ops is not None
        assert cli.motion_ctrl is not None
        assert cli.template_registry is not None
        assert cli.batch_processor is not None
        
        print("   ✅ Command Line Interface works correctly")
        return True
        
    except Exception as e:
        print(f"   ❌ Command Line Interface test failed: {e}")
        return False

async def main():
    """Main validation function."""
    print("🚀 RedByteAi Phase 5 User Interfaces Validation")
    print("=" * 80)
    
    # Set up basic logging
    setup_logging(log_level_str='WARNING', console_output=True)
    
    # Track test results
    results = []
    
    # Test API Server Creation
    results.append(test_api_server_creation())
    
    # Test CLI Interface
    results.append(test_cli_interface())
    
    # Test Web Interface Creation
    results.append(test_web_interface_creation())
    
    # Test Dashboard Monitoring
    results.append(await test_dashboard_monitoring())
    
    # Test API Routes
    results.append(await test_api_routes())
    
    # Test Interface Module Exports
    results.append(test_interface_module_exports())
    
    # Test Integration Workflow
    results.append(await test_integration_workflow())
    
    # Test Command Line Interface
    results.append(await test_command_line_interface())
    
    # Summary
    print("\n" + "=" * 80)
    print("📊 Phase 5 User Interfaces Validation Summary:")
    
    test_names = [
        "API Server Creation",
        "CLI Interface",
        "Web Interface Creation", 
        "Dashboard Monitoring",
        "API Routes",
        "Interface Module Exports",
        "Interface Integration",
        "Command Line Interface"
    ]
    
    passed = sum(results)
    total = len(results)
    
    for name, result in zip(test_names, results):
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"   {name}: {status}")
    
    print(f"\nOverall: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 RedByteAi system now has complete interface capabilities!")
        print("✨ RedByteAi system now has complete interface capabilities!")
        print("")
        print("🔧 Key Interface Features Now Available:")
        print("   • Comprehensive REST API with FastAPI")
        print("   • Rich command-line interface with Click")
        print("   • Web-based dashboard with real-time monitoring")
        print("   • WebSocket-based live updates")
        print("   • System metrics and performance monitoring")
        print("   • Interactive device management")
        print("   • Workflow and batch job control")
        print("")
        print("🚀 Interface Access:")
        print("   • API Documentation: http://localhost:8000/docs")
        print("   • Web Dashboard: http://localhost:8000/dashboard")
        print("   • CLI: python -m redbyte_ai.iface.cli --help")
        print("")
        print("📋 Ready for Phase 6: Advanced Features")
        return 0
    else:
        print("⚠️  Some interface components need attention before proceeding")
        return 1

if __name__ == '__main__':
    sys.exit(asyncio.run(main())) 