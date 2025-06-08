"""
Configuration Loader for RedByteAi.

This module handles loading and validation of RedByteAi configuration files,
providing access to camera, turntable, and system settings.
"""

import os
import logging
from typing import Dict, Any, List, Optional
import yaml

from .exceptions import ConfigurationError

logger = logging.getLogger(__name__)

class ConfigLoader:
    """
    Configuration loader and manager for RedByteAi.
    
    Loads configuration from YAML files and provides access to
    camera, turntable, and system settings.
    """
    
    def __init__(self, config_path: Optional[str] = None):
        """
        Initialize configuration loader.
        
        Args:
            config_path: Path to configuration file (uses default if None)
        """
        self.logger = logging.getLogger(f"{__name__}.ConfigLoader")
        
        # Default configuration path
        if config_path is None:
            config_path = os.path.join(os.path.dirname(__file__), '..', '..', 'config', 'config.yaml')
        
        self._config_path = os.path.abspath(config_path)
        self._config: Dict[str, Any] = {}
        self._loaded = False
    
    def load_config(self, force_reload: bool = False) -> None:
        """
        Load configuration from file.
        
        Args:
            force_reload: Force reload even if already loaded
        
        Raises:
            ConfigurationError: If configuration loading fails
        """
        if self._loaded and not force_reload:
            return
        
        try:
            self.logger.info(f"Loading configuration from {self._config_path}")
            
            if not os.path.exists(self._config_path):
                self.logger.warning(f"Configuration file not found: {self._config_path}")
                self.logger.info("Using default configuration")
                self._config = self._get_default_config()
            else:
                with open(self._config_path, 'r', encoding='utf-8') as f:
                    self._config = yaml.safe_load(f) or {}
                
                # Validate configuration
                self._validate_config()
            
            self._loaded = True
            self.logger.info("Configuration loaded successfully")
            
        except yaml.YAMLError as e:
            raise ConfigurationError(f"Invalid YAML in configuration file: {e}") from e
        except Exception as e:
            raise ConfigurationError(f"Failed to load configuration: {e}") from e
    
    def save_config(self, backup: bool = True) -> None:
        """
        Save current configuration to file.
        
        Args:
            backup: Create backup of existing file
        
        Raises:
            ConfigurationError: If saving fails
        """
        try:
            # Create config directory if it doesn't exist
            config_dir = os.path.dirname(self._config_path)
            os.makedirs(config_dir, exist_ok=True)
            
            # Create backup if requested
            if backup and os.path.exists(self._config_path):
                backup_path = f"{self._config_path}.backup"
                import shutil
                shutil.copy2(self._config_path, backup_path)
                self.logger.info(f"Created configuration backup: {backup_path}")
            
            # Save configuration
            with open(self._config_path, 'w', encoding='utf-8') as f:
                yaml.safe_dump(self._config, f, default_flow_style=False, indent=2)
            
            self.logger.info(f"Configuration saved to {self._config_path}")
            
        except Exception as e:
            raise ConfigurationError(f"Failed to save configuration: {e}") from e
    
    # Camera Configuration
    
    def get_camera_configs(self) -> List[Dict[str, Any]]:
        """
        Get all camera configurations.
        
        Returns:
            List of camera configuration dictionaries
        """
        if not self._loaded:
            self.load_config()
        
        cameras_config = self._config.get('cameras', {})
        camera_list = []
        
        # Handle both list format and dict format
        if isinstance(cameras_config, list):
            camera_list = cameras_config
        elif isinstance(cameras_config, dict):
            for camera_id, camera_config in cameras_config.items():
                if isinstance(camera_config, dict):
                    # Add ID if not present
                    config_copy = camera_config.copy()
                    if 'id' not in config_copy:
                        config_copy['id'] = camera_id
                    camera_list.append(config_copy)
        
        return camera_list
    
    def get_camera_config(self, camera_id: str) -> Optional[Dict[str, Any]]:
        """
        Get configuration for a specific camera.
        
        Args:
            camera_id: Camera identifier
        
        Returns:
            Camera configuration dictionary or None if not found
        """
        camera_configs = self.get_camera_configs()
        
        for config in camera_configs:
            if config.get('id') == camera_id:
                return config
        
        return None
    
    def add_camera_config(self, camera_config: Dict[str, Any]) -> None:
        """
        Add or update a camera configuration.
        
        Args:
            camera_config: Camera configuration dictionary (must include 'id')
        
        Raises:
            ConfigurationError: If camera_config is invalid
        """
        if 'id' not in camera_config:
            raise ConfigurationError("Camera configuration must include 'id' field")
        
        if not self._loaded:
            self.load_config()
        
        camera_id = camera_config['id']
        cameras_config = self._config.setdefault('cameras', {})
        
        # Convert to dict format if needed
        if isinstance(cameras_config, list):
            # Convert list to dict
            cameras_dict = {}
            for config in cameras_config:
                if 'id' in config:
                    cameras_dict[config['id']] = config
            self._config['cameras'] = cameras_dict
            cameras_config = cameras_dict
        
        cameras_config[camera_id] = camera_config
        self.logger.info(f"Added/updated camera configuration: {camera_id}")
    
    # Turntable Configuration
    
    def get_turntable_config(self) -> Optional[Dict[str, Any]]:
        """
        Get turntable configuration.
        
        Returns:
            Turntable configuration dictionary or None if not configured
        """
        if not self._loaded:
            self.load_config()
        
        return self._config.get('turntable')
    
    def set_turntable_config(self, turntable_config: Dict[str, Any]) -> None:
        """
        Set turntable configuration.
        
        Args:
            turntable_config: Turntable configuration dictionary
        """
        if not self._loaded:
            self.load_config()
        
        self._config['turntable'] = turntable_config
        self.logger.info("Updated turntable configuration")
    
    # System Configuration
    
    def get_system_config(self) -> Dict[str, Any]:
        """
        Get system configuration.
        
        Returns:
            System configuration dictionary
        """
        if not self._loaded:
            self.load_config()
        
        return self._config.get('system', {})
    
    def get_logging_config(self) -> Dict[str, Any]:
        """
        Get logging configuration.
        
        Returns:
            Logging configuration dictionary
        """
        system_config = self.get_system_config()
        return system_config.get('logging', {})
    
    def get_sync_config(self) -> Dict[str, Any]:
        """
        Get synchronization configuration.
        
        Returns:
            Synchronization configuration dictionary
        """
        if not self._loaded:
            self.load_config()
        
        return self._config.get('synchronization', {})
    
    def get_workflow_config(self) -> Dict[str, Any]:
        """
        Get workflow configuration.
        
        Returns:
            Workflow configuration dictionary
        """
        if not self._loaded:
            self.load_config()
        
        return self._config.get('workflows', {})
    
    # Configuration Validation
    
    def _validate_config(self) -> None:
        """
        Validate loaded configuration.
        
        Raises:
            ConfigurationError: If configuration is invalid
        """
        # Validate cameras configuration
        cameras_config = self._config.get('cameras', {})
        if cameras_config:
            if isinstance(cameras_config, list):
                for i, camera_config in enumerate(cameras_config):
                    if not isinstance(camera_config, dict):
                        raise ConfigurationError(f"Camera config {i} must be a dictionary")
                    if 'id' not in camera_config:
                        raise ConfigurationError(f"Camera config {i} missing required 'id' field")
                    if 'type' not in camera_config:
                        raise ConfigurationError(f"Camera config {i} missing required 'type' field")
            elif isinstance(cameras_config, dict):
                for camera_id, camera_config in cameras_config.items():
                    if not isinstance(camera_config, dict):
                        raise ConfigurationError(f"Camera config '{camera_id}' must be a dictionary")
                    if 'type' not in camera_config:
                        raise ConfigurationError(f"Camera config '{camera_id}' missing required 'type' field")
        
        # Validate turntable configuration
        turntable_config = self._config.get('turntable')
        if turntable_config:
            if not isinstance(turntable_config, dict):
                raise ConfigurationError("Turntable configuration must be a dictionary")
            if 'port' not in turntable_config:
                raise ConfigurationError("Turntable configuration missing required 'port' field")
        
        self.logger.debug("Configuration validation passed")
    
    def _get_default_config(self) -> Dict[str, Any]:
        """
        Get default configuration when no config file exists.
        
        Returns:
            Default configuration dictionary
        """
        return {
            'system': {
                'name': 'RedByteAi System',
                'logging': {
                    'level': 'INFO',
                    'console_output': True,
                    'file_output': True,
                    'log_directory': 'logs'
                }
            },
            'cameras': {},
            'turntable': None,
            'synchronization': {
                'method': 'ntp',
                'ntp_servers': ['pool.ntp.org'],
                'sync_interval': 300,
                'tolerance_ms': 10
            },
            'workflows': {
                'default_output_directory': 'outputs',
                'image_format': 'jpeg',
                'image_quality': 95
            }
        }
    
    # Utility Methods
    
    def get_config(self) -> Dict[str, Any]:
        """
        Get the entire configuration dictionary.
        
        Returns:
            Complete configuration dictionary
        """
        if not self._loaded:
            self.load_config()
        
        return self._config.copy()
    
    def update_config(self, updates: Dict[str, Any]) -> None:
        """
        Update configuration with new values.
        
        Args:
            updates: Dictionary of configuration updates
        """
        if not self._loaded:
            self.load_config()
        
        self._deep_update(self._config, updates)
        self.logger.info("Configuration updated")
    
    def _deep_update(self, original: Dict[str, Any], updates: Dict[str, Any]) -> None:
        """
        Recursively update nested dictionary.
        
        Args:
            original: Original dictionary to update
            updates: Updates to apply
        """
        for key, value in updates.items():
            if key in original and isinstance(original[key], dict) and isinstance(value, dict):
                self._deep_update(original[key], value)
            else:
                original[key] = value
    
    def reset_to_defaults(self) -> None:
        """Reset configuration to defaults."""
        self._config = self._get_default_config()
        self._loaded = True
        self.logger.info("Configuration reset to defaults")
    
    @property
    def config_path(self) -> str:
        """Get the configuration file path."""
        return self._config_path
    
    @config_path.setter
    def config_path(self, path: str) -> None:
        """Set the configuration file path."""
        self._config_path = path
        self._loaded = False  # Force reload with new path
    
    def __repr__(self) -> str:
        """String representation of the config loader."""
        status = "loaded" if self._loaded else "not loaded"
        return f"ConfigLoader(path='{self.config_path}', status='{status}')"

# Convenience module-level helper

def load_config(config_path: Optional[str] = None, *, force_reload: bool = False) -> ConfigLoader:
    """Convenience wrapper to quickly load configuration.

    Example:
        from redbyte_ai.utils.config_loader import load_config
        cfg_loader = load_config()  # Loads default config
        cameras = cfg_loader.get_camera_configs()

    Returns the ConfigLoader instance for further introspection.
    """
    loader = ConfigLoader(config_path)
    loader.load_config(force_reload=force_reload)
    return loader 