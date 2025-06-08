import os
import sys
import asyncio
from asyncqt import QEventLoop
from PySide6.QtWidgets import QApplication

from .main_window import MainWindow
from ..utils.config_loader import ConfigLoader

def main():
    """
    Main entry point for the UI application.
    
    This function initializes the Qt application, sets up the asyncio event loop,
    creates the main window, and starts the application.
    """
    # Parse command line arguments
    app = QApplication(sys.argv)
    app.setApplicationName("RedByteAi")
    app.setApplicationDisplayName("RedByteAi - Camera Control System")
    
    # Set up asyncio event loop
    loop = QEventLoop(app)
    asyncio.set_event_loop(loop)
    
    # Check for config path in environment variable
    config_path = os.environ.get("REDBYTE_CONFIG_PATH")
    
    # Create main window with config if available
    if config_path:
        config_loader = ConfigLoader(config_path)
        window = MainWindow(config_loader)
    else:
        window = MainWindow()
    
    window.show()
    
    # Run the event loop
    with loop:
        loop.run_forever()

if __name__ == "__main__":
    main() 