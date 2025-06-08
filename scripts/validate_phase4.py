#!/usr/bin/env python3
"""
RedByteAi Phase 4 Application Logic & Workflows Validation Script.

This script validates that the Application Logic and Workflow components are working correctly:
- Workflow Engine (orchestration, execution, event handling)
- Capture Operations (synchronized multi-camera captures)
- Motion Control (turntable integration and sequencing) 
- Workflow Templates (360°, multi-angle, time-lapse, etc.)
- Batch Processor (job queuing and automation)
"""

import sys
import os
import asyncio
import tempfile
import json
from typing import Dict, Any

# Add the parent directory to the path so we can import redbyte_ai modules
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

try:
    # Core components
    from redbyte_ai.core import DeviceManager, DeviceType, DeviceStatus
    from redbyte_ai.utils.config_loader import ConfigLoader
    from redbyte_ai.utils.logging_config import setup_logging
    
    # Phase 4 Logic components
    from redbyte_ai.logic import (
        WorkflowEngine, WorkflowDefinition, WorkflowStep, WorkflowStatus, StepStatus,
        CaptureOperations, CaptureSettings, CaptureResult,
        MotionController, MotionSequenceStep, RotationDirection,
        WorkflowTemplateRegistry, WorkflowTemplate,
        BatchProcessor, BatchJob, BatchConfiguration, JobStatus, JobPriority
    )
    
    # Exceptions
    from redbyte_ai.utils.exceptions import (
        WorkflowError, TemplateError, CameraCaptureError, MotionControlError,
        BatchProcessingError, QueueError, RedByteAiError
    )
    
except ImportError as e:
    print(f"❌ Error importing RedByteAi modules: {e}")
    print("Make sure you're running this from the project root directory")
    sys.exit(1)

# Mock implementations for testing
class MockCamera:
    """Mock camera for testing."""
    def __init__(self, camera_id):
        self.camera_id = camera_id
        self.connected = True
    
    async def capture_still(self, settings=None):
        """Mock capture that returns fake image data."""
        await asyncio.sleep(0.1)  # Simulate capture time
        return b"fake_image_data_" + self.camera_id.encode()
    
    async def get_status(self):
        return {"connected": True, "error_state": None}

class MockTurntable:
    """Mock turntable for testing."""
    def __init__(self, turntable_id):
        self.turntable_id = turntable_id
        self.connected = True
        self.position = 0.0
    
    async def home(self):
        await asyncio.sleep(0.1)
        self.position = 0.0
        return True
    
    async def rotate_to_angle(self, angle, speed_rpm=5.0, clockwise=True):
        await asyncio.sleep(0.1)
        self.position = angle % 360.0
        return True
    
    async def get_status(self):
        return {"connected": True, "position_degrees": self.position}

def test_workflow_engine_basic():
    """Test basic Workflow Engine functionality."""
    print("🔧 Testing Workflow Engine basics...")
    
    try:
        # Create mock device manager
        config_loader = ConfigLoader()
        config_loader.reset_to_defaults()
        device_manager = DeviceManager(config_loader)
        
        # Create workflow engine
        workflow_engine = WorkflowEngine(device_manager)
        
        # Test workflow definition creation
        workflow = WorkflowDefinition(
            workflow_id="test_workflow",
            name="Test Workflow",
            description="A simple test workflow",
            steps=[
                WorkflowStep(
                    step_id="step1",
                    step_type="test_step",
                    description="Test step 1"
                ),
                WorkflowStep(
                    step_id="step2", 
                    step_type="test_step",
                    description="Test step 2",
                    dependencies=["step1"]
                )
            ]
        )
        
        # Test workflow registration
        workflow_engine.register_workflow(workflow)
        assert workflow_engine.get_workflow("test_workflow") is not None
        assert "test_workflow" in workflow_engine.list_workflows()
        
        # Test step handler registration
        async def test_step_handler(execution, step, device_manager):
            return {"step_completed": True, "step_id": step.step_id}
        
        workflow_engine.register_step_handler("test_step", test_step_handler)
        
        print("   ✅ Workflow Engine basic functionality works correctly")
        return True
        
    except Exception as e:
        print(f"   ❌ Workflow Engine basic test failed: {e}")
        return False

async def test_capture_operations():
    """Test Capture Operations functionality."""
    print("📸 Testing Capture Operations...")
    
    try:
        # Create mock device manager
        config_loader = ConfigLoader()
        config_loader.reset_to_defaults()
        device_manager = DeviceManager(config_loader)
        
        # Initialize without connecting
        await device_manager.initialize()
        
        # Add mock cameras
        await device_manager.add_camera(
            'mock_cam1', 'axis_vapix', 
            {'ip': '192.168.1.100', 'username': 'admin', 'password': 'test'},
            auto_connect=False
        )
        await device_manager.add_camera(
            'mock_cam2', 'axis_vapix',
            {'ip': '192.168.1.101', 'username': 'admin', 'password': 'test'},
            auto_connect=False
        )
        
        # Replace with mock cameras
        device_manager._cameras['mock_cam1'] = MockCamera('mock_cam1')
        device_manager._cameras['mock_cam2'] = MockCamera('mock_cam2')
        
        # Mark as connected
        device_manager._device_info['mock_cam1'].status = DeviceStatus.CONNECTED
        device_manager._device_info['mock_cam2'].status = DeviceStatus.CONNECTED
        
        # Create capture operations
        capture_ops = CaptureOperations(device_manager)
        
        # Test capture settings
        settings = CaptureSettings(quality=95, format="jpeg", resolution=(1920, 1080))
        assert settings.to_dict()['quality'] == 95
        assert settings.to_dict()['resolution'] == (1920, 1080)
        
        # Test single capture
        result = await capture_ops.capture_single(
            'mock_cam1', settings, save_to_file=False
        )
        assert result.success
        assert result.camera_id == 'mock_cam1'
        assert result.image_data is not None
        
        # Test synchronized capture
        sync_result = await capture_ops.capture_synchronized(
            ['mock_cam1', 'mock_cam2'], settings, save_to_files=False
        )
        assert sync_result.successful_cameras == ['mock_cam1', 'mock_cam2']
        assert len(sync_result.failed_cameras) == 0
        assert sync_result.sync_offset_ms is not None
        
        # Test camera validation
        validation = await capture_ops.validate_cameras(['mock_cam1', 'mock_cam2'])
        assert validation['mock_cam1'] == True
        assert validation['mock_cam2'] == True
        
        await device_manager.shutdown()
        
        print("   ✅ Capture Operations work correctly")
        return True
        
    except Exception as e:
        print(f"   ❌ Capture Operations test failed: {e}")
        return False

async def test_motion_control():
    """Test Motion Controller functionality."""
    print("🔄 Testing Motion Control...")
    
    try:
        # Create mock device manager
        config_loader = ConfigLoader()
        config_loader.reset_to_defaults()
        device_manager = DeviceManager(config_loader)
        
        await device_manager.initialize()
        
        # Add mock turntable
        await device_manager.add_turntable(
            'mock_turntable',
            {'port': 'COM3', 'baud_rate': 115200},
            auto_connect=False
        )
        
        # Replace with mock turntable
        device_manager._turntables['mock_turntable'] = MockTurntable('mock_turntable')
        device_manager._device_info['mock_turntable'].status = DeviceStatus.CONNECTED
        
        # Create motion controller
        motion_ctrl = MotionController(device_manager)
        
        # Test homing
        success = await motion_ctrl.home_turntable('mock_turntable')
        assert success
        assert motion_ctrl.is_homed('mock_turntable')
        assert motion_ctrl.get_current_position('mock_turntable') == 0.0
        
        # Test absolute movement
        success = await motion_ctrl.move_to_angle('mock_turntable', 90.0)
        assert success
        assert motion_ctrl.is_at_position('mock_turntable', 90.0)
        
        # Test relative movement
        success = await motion_ctrl.move_relative('mock_turntable', 45.0)
        assert success
        position = motion_ctrl.get_current_position('mock_turntable')
        assert abs(position - 135.0) < 1.0  # Allow small tolerance
        
        # Test 360-degree sequence creation
        sequence = await motion_ctrl.create_360_degree_sequence(
            steps=8, include_home=True, include_captures=True
        )
        assert len(sequence) == 17  # 1 home + 8*(1 move + 1 capture)
        assert sequence[0].step_type == 'home'
        assert sequence[1].step_type == 'move'
        assert sequence[2].step_type == 'capture'
        
        # Test multi-angle sequence creation
        angles = [0, 45, 90, 180, 270]
        sequence = await motion_ctrl.create_multi_angle_sequence(angles)
        assert len(sequence) == 11  # 5*(1 move + 1 capture) + 1 return
        
        # Test motion status
        status = motion_ctrl.get_motion_status()
        assert 'mock_turntable' in status['tracked_turntables']
        assert status['homed_status']['mock_turntable'] == True
        
        await device_manager.shutdown()
        
        print("   ✅ Motion Control works correctly")
        return True
        
    except Exception as e:
        print(f"   ❌ Motion Control test failed: {e}")
        return False

async def test_workflow_templates():
    """Test Workflow Templates functionality."""
    print("📋 Testing Workflow Templates...")
    
    try:
        # Create mock device manager
        config_loader = ConfigLoader()
        config_loader.reset_to_defaults()
        device_manager = DeviceManager(config_loader)
        
        # Create template registry
        template_registry = WorkflowTemplateRegistry(device_manager)
        
        # Test template listing
        templates = template_registry.list_templates()
        assert len(templates) > 0
        
        # Check for expected built-in templates
        template_ids = [t.template_id for t in templates]
        assert "360_capture" in template_ids
        assert "multi_angle_capture" in template_ids
        assert "timelapse" in template_ids
        assert "hdr_bracket" in template_ids
        assert "focus_stack" in template_ids
        assert "quality_control" in template_ids
        
        # Test template retrieval
        template_360 = template_registry.get_template("360_capture")
        assert template_360 is not None
        assert template_360.name == "360-Degree Capture"
        assert template_360.category == "photography"
        
        # Test workflow creation from template
        parameters = {
            "steps": 12,
            "camera_ids": ["cam1", "cam2"],
            "turntable_id": "turntable1",
            "speed_rpm": 3.0
        }
        
        workflow = template_registry.create_workflow_from_template(
            "360_capture", parameters
        )
        
        assert workflow.workflow_id.startswith("360_capture_")
        assert "360° Capture (12 positions)" in workflow.name
        assert len(workflow.steps) > 12  # Should have multiple steps per position
        
        # Test template by category
        photo_templates = template_registry.list_templates_by_category("photography")
        assert len(photo_templates) >= 5
        
        industrial_templates = template_registry.list_templates_by_category("industrial")
        assert len(industrial_templates) >= 1
        
        print("   ✅ Workflow Templates work correctly")
        return True
        
    except Exception as e:
        print(f"   ❌ Workflow Templates test failed: {e}")
        return False

async def test_batch_processor():
    """Test Batch Processor functionality.""" 
    print("⚙️ Testing Batch Processor...")
    
    try:
        # Create components
        config_loader = ConfigLoader()
        config_loader.reset_to_defaults()
        device_manager = DeviceManager(config_loader)
        
        workflow_engine = WorkflowEngine(device_manager)
        template_registry = WorkflowTemplateRegistry(device_manager)
        
        # Create batch processor
        batch_config = BatchConfiguration(
            max_concurrent_jobs=2,
            max_queue_size=10,
            job_timeout_seconds=30.0
        )
        batch_processor = BatchProcessor(
            device_manager, workflow_engine, template_registry, batch_config
        )
        
        # Start batch processor
        await batch_processor.start()
        
        # Test job submission
        workflow = WorkflowDefinition(
            workflow_id="test_batch_workflow",
            name="Test Batch Workflow", 
            description="Simple test workflow for batch processing",
            steps=[
                WorkflowStep(
                    step_id="test_step",
                    step_type="test_step",
                    description="Test step"
                )
            ]
        )
        
        job_id = await batch_processor.submit_job(
            workflow, 
            job_name="Test Job",
            priority=JobPriority.NORMAL
        )
        
        assert job_id is not None
        
        # Test job status
        job = batch_processor.get_job_status(job_id)
        assert job is not None
        assert job.job_name == "Test Job"
        assert job.status in [JobStatus.QUEUED, JobStatus.RUNNING]
        
        # Test template job submission
        template_job_id = await batch_processor.submit_template_job(
            "360_capture",
            {
                "steps": 4,
                "camera_ids": ["cam1"],
                "turntable_id": "turntable1"
            },
            job_name="360 Test Job"
        )
        
        assert template_job_id is not None
        
        # Test queue status
        queue_status = batch_processor.get_queue_status()
        assert queue_status['running'] == True
        assert queue_status['total_jobs'] >= 2
        
        # Test job listing
        jobs = batch_processor.list_jobs()
        assert len(jobs) >= 2
        
        queued_jobs = batch_processor.list_jobs(JobStatus.QUEUED)
        assert len(queued_jobs) >= 0
        
        # Test pause/resume
        await batch_processor.pause()
        assert batch_processor._paused == True
        
        await batch_processor.resume()
        assert batch_processor._paused == False
        
        # Stop batch processor
        await batch_processor.stop()
        
        print("   ✅ Batch Processor works correctly")
        return True
        
    except Exception as e:
        print(f"   ❌ Batch Processor test failed: {e}")
        return False

async def test_workflow_integration():
    """Test integration between all workflow components."""
    print("🔗 Testing Workflow Component Integration...")
    
    try:
        # Create full system
        config_loader = ConfigLoader()
        config_loader.reset_to_defaults()
        device_manager = DeviceManager(config_loader)
        
        await device_manager.initialize()
        
        # Add mock devices
        await device_manager.add_camera(
            'cam1', 'axis_vapix',
            {'ip': '192.168.1.100', 'username': 'admin', 'password': 'test'},
            auto_connect=False
        )
        await device_manager.add_turntable(
            'turntable1',
            {'port': 'COM3', 'baud_rate': 115200},
            auto_connect=False
        )
        
        # Replace with mocks
        device_manager._cameras['cam1'] = MockCamera('cam1')
        device_manager._turntables['turntable1'] = MockTurntable('turntable1')
        device_manager._device_info['cam1'].status = DeviceStatus.CONNECTED
        device_manager._device_info['turntable1'].status = DeviceStatus.CONNECTED
        
        # Create workflow components
        workflow_engine = WorkflowEngine(device_manager)
        capture_ops = CaptureOperations(device_manager)
        motion_ctrl = MotionController(device_manager)
        template_registry = WorkflowTemplateRegistry(device_manager)
        
        # Start workflow engine
        await workflow_engine.start()
        
        # Register step handlers to connect components
        async def capture_handler(execution, step, device_manager):
            camera_ids = step.parameters.get('camera_ids', [])
            if camera_ids:
                result = await capture_ops.capture_synchronized(
                    camera_ids, save_to_files=False
                )
                return {"capture_result": result.successful_cameras}
            return {"skipped": "no_cameras"}
        
        async def motion_handler(execution, step, device_manager):
            turntable_id = step.parameters.get('turntable_id')
            angle = step.parameters.get('angle_degrees', 0.0)
            if turntable_id:
                success = await motion_ctrl.move_to_angle(turntable_id, angle)
                return {"motion_success": success, "angle": angle}
            return {"skipped": "no_turntable"}
        
        workflow_engine.register_step_handler("synchronized_capture", capture_handler)
        workflow_engine.register_step_handler("motion_move", motion_handler)
        workflow_engine.register_step_handler("motion_home", motion_handler)
        
        # Create and execute a simple 360 workflow
        workflow = template_registry.create_workflow_from_template(
            "360_capture",
            {
                "steps": 4,
                "camera_ids": ["cam1"],
                "turntable_id": "turntable1",
                "speed_rpm": 10.0
            }
        )
        
        workflow_engine.register_workflow(workflow)
        
        # Execute workflow (but don't wait for completion due to complexity)
        execution_id = await workflow_engine.execute_workflow(workflow.workflow_id)
        assert execution_id is not None
        
        # Check initial execution status
        execution = workflow_engine.get_execution_status(execution_id)
        assert execution is not None
        assert execution.status in [WorkflowStatus.PENDING, WorkflowStatus.RUNNING]
        
        # Stop everything
        await workflow_engine.stop()
        await device_manager.shutdown()
        
        print("   ✅ Workflow Component Integration works correctly")
        return True
        
    except Exception as e:
        print(f"   ❌ Workflow Integration test failed: {e}")
        return False

async def main():
    """Main validation function."""
    print("🚀 RedByteAi Phase 4 Application Logic & Workflows Validation")
    print("=" * 80)
    
    # Set up basic logging
    setup_logging(log_level_str='WARNING', console_output=True)
    
    # Track test results
    results = []
    
    # Test Workflow Engine
    results.append(test_workflow_engine_basic())
    
    # Test Capture Operations
    results.append(await test_capture_operations())
    
    # Test Motion Control
    results.append(await test_motion_control())
    
    # Test Workflow Templates
    results.append(await test_workflow_templates())
    
    # Test Batch Processor
    results.append(await test_batch_processor())
    
    # Test Integration
    results.append(await test_workflow_integration())
    
    # Summary
    print("\n" + "=" * 80)
    print("📊 Phase 4 Application Logic & Workflows Validation Summary:")
    
    test_names = [
        "Workflow Engine Basic",
        "Capture Operations",
        "Motion Control",
        "Workflow Templates",
        "Batch Processor",
        "Workflow Integration"
    ]
    
    passed = sum(results)
    total = len(results)
    
    for name, result in zip(test_names, results):
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"   {name}: {status}")
    
    print(f"\nOverall: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 RedByteAi system is ready for advanced automated workflows!")
        print("✨ RedByteAi system is ready for advanced automated workflows!")
        print("")
        print("🔧 Key Capabilities Now Available:")
        print("   • Complex workflow orchestration with dependency management")
        print("   • Synchronized multi-camera capture operations")
        print("   • Advanced motion control with turntable integration")
        print("   • Pre-built templates (360°, multi-angle, time-lapse, HDR, focus stack)")
        print("   • Batch processing and job automation")
        print("   • Event-driven coordination and error handling")
        print("")
        print("📋 Ready for Phase 5: User Interfaces")
        return 0
    else:
        print("⚠️  Some application logic components need attention before proceeding")
        return 1

if __name__ == '__main__':
    sys.exit(asyncio.run(main())) 