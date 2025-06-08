"""
Main entry point for RedByteAi.

This module provides the main entry point for the RedByteAi application,
allowing it to be run directly with 'python -m redbyte_ai'.
"""

import os
import sys
import argparse
import logging
import asyncio
from pathlib import Path

from .ui.__main__ import main as ui_main
from .utils.config_loader import ConfigLoader


def parse_args():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(description="RedByteAi - Multi-camera control system")
    
    parser.add_argument(
        "--config", 
        type=str, 
        help="Path to configuration file"
    )
    
    parser.add_argument(
        "--demo", 
        action="store_true", 
        help="Use demo mode with simulated cameras"
    )
    
    parser.add_argument(
        "--log-level", 
        choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"],
        default="INFO",
        help="Set the logging level"
    )
    
    return parser.parse_args()


def setup_logging(level_name):
    """Configure logging."""
    numeric_level = getattr(logging, level_name.upper(), None)
    if not isinstance(numeric_level, int):
        numeric_level = logging.INFO
    
    logging.basicConfig(
        level=numeric_level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler("redbyte_ai.log", encoding="utf-8")
        ]
    )


def main():
    """Main entry point for the application."""
    # Parse command line arguments
    args = parse_args()
    
    # Setup logging
    setup_logging(args.log_level)
    
    # Determine config file path
    config_path = None
    if args.config:
        config_path = args.config
    elif args.demo:
        # Use demo config
        config_dir = Path(__file__).parent.parent / "config"
        demo_config = config_dir / "demo_config.yaml"
        if demo_config.exists():
            config_path = str(demo_config)
        else:
            print(f"Demo config not found at {demo_config}. Using default config.")
    
    # Store config path in environment variable for other components to access
    if config_path:
        os.environ["REDBYTE_CONFIG_PATH"] = config_path
    
    # Run the UI application
    ui_main()


if __name__ == "__main__":
    main() 