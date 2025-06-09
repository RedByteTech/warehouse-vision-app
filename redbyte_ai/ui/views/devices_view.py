from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from redbyte_ai.core import DeviceManager


class DevicesView(QWidget):
    """UI for managing devices."""

    def __init__(self, device_manager: DeviceManager):
        super().__init__()
        self.device_manager = device_manager
        self._init_ui()
        self._init_timer()

    def _init_ui(self):
        layout = QVBoxLayout(self)

        # Title
        title = QLabel("Device Management")
        title.setStyleSheet("font-size: 18pt; font-weight: bold;")
        layout.addWidget(title)

        # Action buttons
        button_layout = QHBoxLayout()
        self.scan_button = QPushButton("Scan for New Devices")
        self.connect_button = QPushButton("Connect Selected")
        self.disconnect_button = QPushButton("Disconnect Selected")
        button_layout.addWidget(self.scan_button)
        button_layout.addWidget(self.connect_button)
        button_layout.addWidget(self.disconnect_button)
        button_layout.addStretch()
        layout.addLayout(button_layout)

        # Device table
        self.device_table = QTableWidget()
        self.device_table.setColumnCount(5)
        self.device_table.setHorizontalHeaderLabels(
            ["ID", "Type", "Status", "IP Address", "Details"]
        )
        self.device_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.device_table.setSelectionBehavior(QTableWidget.SelectRows)
        layout.addWidget(self.device_table)

        # Connect signals
        self.scan_button.clicked.connect(self.scan_for_devices)
        self.connect_button.clicked.connect(self.connect_selected)
        self.disconnect_button.clicked.connect(self.disconnect_selected)

    def _init_timer(self):
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh_view)
        self.timer.start(2000)  # Refresh every 2 seconds

    async def refresh_view(self):
        """Asynchronously refresh the device list."""
        status = await self.device_manager.get_system_status()
        devices = status.get("devices", {})

        self.device_table.setRowCount(len(devices))
        for row, (device_id, info) in enumerate(devices.items()):
            ip = info.get("metadata", {}).get("ip_address", "N/A")
            details = info.get("error_message", "OK")

            self.device_table.setItem(row, 0, QTableWidgetItem(device_id))
            self.device_table.setItem(
                row, 1, QTableWidgetItem(info["device_type"].value)
            )
            self.device_table.setItem(row, 2, QTableWidgetItem(info["status"].value))
            self.device_table.setItem(row, 3, QTableWidgetItem(ip))
            self.device_table.setItem(row, 4, QTableWidgetItem(details))

            # Color code status
            status_item = self.device_table.item(row, 2)
            if info["status"] == "connected":
                status_item.setForeground(Qt.green)
            elif info["status"] == "error":
                status_item.setForeground(Qt.red)
            else:
                status_item.setForeground(Qt.yellow)

    async def scan_for_devices(self):
        self.scan_button.setText("Scanning...")
        self.scan_button.setEnabled(False)
        try:
            # This is a placeholder for actual discovery logic in DeviceManager
            # await self.device_manager.discover_and_add_devices()
            print("Device scan initiated (placeholder).")
            await self.refresh_view()
        finally:
            self.scan_button.setText("Scan for New Devices")
            self.scan_button.setEnabled(True)

    async def connect_selected(self):
        selected_rows = self.device_table.selectionModel().selectedRows()
        if not selected_rows:
            return
        for row in selected_rows:
            device_id = self.device_table.item(row.row(), 0).text()
            print(f"Connecting to {device_id}...")
            await self.device_manager.connect_device(device_id)
        await self.refresh_view()

    async def disconnect_selected(self):
        selected_rows = self.device_table.selectionModel().selectedRows()
        if not selected_rows:
            return
        for row in selected_rows:
            device_id = self.device_table.item(row.row(), 0).text()
            print(f"Disconnecting from {device_id}...")
            await self.device_manager.disconnect_device(device_id)
        await self.refresh_view()
