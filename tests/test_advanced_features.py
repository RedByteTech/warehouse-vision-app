import pytest
import asyncio

from redbyte_ai.contrib.image_processing import ImageProcessor, ProcessingSettings
from redbyte_ai.contrib.security import create_security_manager, UserRole


def test_image_processor_basic():
    """Ensure ImageProcessor can process a simple image and return a result structure."""
    processor = ImageProcessor()

    # Minimal PNG header bytes – should fail gracefully but not crash
    test_image = b'\x89PNG\r\n\x1a\n...'
    settings = ProcessingSettings(quality_check=True)

    result = asyncio.run(processor.process_image(test_image, settings))

    # The call should return a ProcessingResult regardless of success
    assert hasattr(result, 'success')
    assert hasattr(result, 'processing_time_ms')


def test_security_manager_user_creation(tmp_path):
    """Ensure a user can be created and authenticated via SecurityManager."""
    security_manager = create_security_manager(storage_path=tmp_path)

    # Create a new user
    user = security_manager.create_user(
        username='pytest_user',
        email='pytest@example.com',
        password='StrongPass123!',
        role=UserRole.OPERATOR,
        permissions={'read'}
    )

    assert user.username == 'pytest_user'

    # Authenticate the new user
    auth_user = asyncio.run(security_manager.authenticate_user('pytest_user', 'StrongPass123!'))
    assert auth_user is not None
    assert auth_user.user_id == user.user_id 