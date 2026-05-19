from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
                             QLineEdit, QPushButton, QDoubleSpinBox,
                             QSpinBox, QMessageBox)
from PyQt5.QtCore import pyqtSignal

class SessionDialog(QDialog):
    # Сигналы для управления сессией (будут соединены в MainWindow)
    pause_clicked = pyqtSignal()
    stop_clicked = pyqtSignal()

    def __init__(self, driver, parent=None):
        super().__init__(parent)
        self.driver = driver
        self.setWindowTitle("Session monitoring")
        self.setModal(True)
        layout = QVBoxLayout(self)

        # Статус подключения
        self.label_conn_status = QLabel()
        self.update_connection_status()
        layout.addWidget(self.label_conn_status)

        layout.addWidget(QLabel("Название образца:"))
        self.sample_edit = QLineEdit("Sample1")
        layout.addWidget(self.sample_edit)

        layout.addWidget(QLabel("Интервал измерений (сек):"))
        self.interval_spin = QDoubleSpinBox()
        self.interval_spin.setRange(0.1, 60)
        self.interval_spin.setValue(1.0)
        layout.addWidget(self.interval_spin)

        layout.addWidget(QLabel("Длительность сессии (сек):"))
        self.duration_spin = QSpinBox()
        self.duration_spin.setRange(10, 3600)
        self.duration_spin.setValue(600)
        layout.addWidget(self.duration_spin)

        # Кнопки
        btn_layout = QHBoxLayout()
        self.btn_start = QPushButton("Start session")
        self.btn_pause = QPushButton("Pause")
        self.btn_stop = QPushButton("Stop")
        self.btn_cancel = QPushButton("Cancel")

        self.btn_pause.setEnabled(False)
        self.btn_stop.setEnabled(False)

        btn_layout.addWidget(self.btn_start)
        btn_layout.addWidget(self.btn_pause)
        btn_layout.addWidget(self.btn_stop)
        btn_layout.addWidget(self.btn_cancel)
        layout.addLayout(btn_layout)

        # Сигналы
        self.btn_start.clicked.connect(self.validate_and_accept)
        self.btn_pause.clicked.connect(self.pause_clicked)
        self.btn_stop.clicked.connect(self.stop_clicked)
        self.btn_cancel.clicked.connect(self.reject)

    def update_connection_status(self):
        if self.driver and self.driver.connected:
            self.label_conn_status.setText("Статус: подключено")
            self.label_conn_status.setStyleSheet("color: green")
        else:
            self.label_conn_status.setText("Статус: не подключено")
            self.label_conn_status.setStyleSheet("color: red")

    def validate_and_accept(self):
        if not self.driver or not self.driver.connected:
            QMessageBox.warning(self, "Ошибка", "Устройство не подключено")
            return
        if not self.sample_edit.text().strip():
            QMessageBox.warning(self, "Ошибка", "Введите название образца")
            return
        self.accept()

    def get_params(self):
        return {
            'sample_name': self.sample_edit.text().strip(),
            'interval': self.interval_spin.value(),
            'duration': self.duration_spin.value()
        }

    def enable_session_controls(self, enabled):
        self.btn_pause.setEnabled(enabled)
        self.btn_stop.setEnabled(enabled)
        self.btn_start.setEnabled(not enabled)