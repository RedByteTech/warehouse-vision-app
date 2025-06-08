import sys
import asyncio
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QListWidget, QStackedWidget, QLabel, QStatusBar
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QPalette, QColor

from redbyte_ai.core import DeviceManager
from redbyte_ai.utils.config_loader import ConfigLoader
from .views.devices_view import DevicesView

class MainWindow(QMainWindow):
    def __init__(self, config_loader=None):
        """
        Initialize the main window.
        
        Args:
            config_loader: Optional ConfigLoader instance for configuration
        """
        super().__init__()
        
        # Initialize UI components
        self.setWindowTitle("RedByteAi - Camera Control System")
        self.resize(1200, 800)
        
        # Set up configuration
        self._config_loader = config_loader
        if self._config_loader is None:
            from ..utils.config_loader import ConfigLoader
            self._config_loader = ConfigLoader()
        
        # Load configuration if not already loaded
        self._config_loader.load_config()
        
        # Set up device manager and other components
        self._setup_device_manager()
        self._setup_ui()
        
        # Initialize devices
        self._initialize_devices_async()

    def _setup_device_manager(self):
        self.device_manager = DeviceManager(self._config_loader)

    async def _initialize_devices_async(self):
        self.status.showMessage("Initializing system...")
        await self.device_manager.initialize()
        self.status.showMessage("System initialized. Ready.")

    def _setup_ui(self):
        # Set Fusion style and dark theme
        QApplication.setStyle("Fusion")
        palette = QPalette()
        palette.setColor(QPalette.Window, QColor(53, 53, 53))
        palette.setColor(QPalette.WindowText, Qt.white)
        palette.setColor(QPalette.Base, QColor(25, 25, 25))
        palette.setColor(QPalette.AlternateBase, QColor(53, 53, 53))
        palette.setColor(QPalette.ToolTipBase, Qt.white)
        palette.setColor(QPalette.ToolTipText, Qt.white)
        palette.setColor(QPalette.Text, Qt.white)
        palette.setColor(QPalette.Button, QColor(53, 53, 53))
        palette.setColor(QPalette.ButtonText, Qt.white)
        palette.setColor(QPalette.BrightText, Qt.red)
        palette.setColor(QPalette.Link, QColor(42, 130, 218))
        palette.setColor(QPalette.Highlight, QColor(42, 130, 218))
        palette.setColor(QPalette.HighlightedText, Qt.black)
        QApplication.setPalette(palette)

        # Main layout
        main_widget = QWidget()
        main_layout = QHBoxLayout()
        main_widget.setLayout(main_layout)
        self.setCentralWidget(main_widget)

        # Sidebar navigation
        self.sidebar = QListWidget()
        self.sidebar.addItems(["Dashboard", "Devices", "Workflows", "Batch", "Settings"])
        self.sidebar.setFixedWidth(180)
        self.sidebar.setCurrentRow(0)
        main_layout.addWidget(self.sidebar)

        # Central stacked widget
        self.stack = QStackedWidget()
        self.pages = {}

        # Dashboard Page (placeholder)
        dashboard_page = QWidget()
        dashboard_layout = QVBoxLayout()
        dashboard_label = QLabel("Dashboard - Coming Soon")
        dashboard_label.setAlignment(Qt.AlignCenter)
        dashboard_layout.addWidget(dashboard_label)
        dashboard_page.setLayout(dashboard_layout)
        self.pages["Dashboard"] = dashboard_page
        self.stack.addWidget(dashboard_page)

        # Devices Page
        devices_page = DevicesView(self.device_manager)
        self.pages["Devices"] = devices_page
        self.stack.addWidget(devices_page)

        # Other placeholder pages
        for name in ["Workflows", "Batch", "Settings"]:
            page = QWidget()
            layout = QVBoxLayout()
            label = QLabel(f"{name} - Coming Soon")
            label.setAlignment(Qt.AlignCenter)
            layout.addWidget(label)
            page.setLayout(layout)
            self.stack.addWidget(page)
            self.pages[name] = page

        main_layout.addWidget(self.stack)

        # Status bar
        self.status = QStatusBar()
        self.setStatusBar(self.status)
        self.status.showMessage("Ready.")

        # Sidebar navigation logic
        self.sidebar.currentRowChanged.connect(self.stack.setCurrentIndex)

        # TODO: Connect backend logic for each page
        # Example: self._init_dashboard(), self._init_devices(), etc.

if __name__ == "__main__":
    from asyncqt import QEventLoop
    app = QApplication(sys.argv)
    loop = QEventLoop(app)
    asyncio.set_event_loop(loop)
    
    window = MainWindow()
    window.show()
    
    with loop:
        loop.run_forever() 