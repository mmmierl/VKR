import sys
import time
import numpy as np
import pyqtgraph as pg
from PyQt5.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
                             QPushButton, QLabel, QComboBox, QTableWidget,
                             QTableWidgetItem, QMessageBox, QSplitter)
from PyQt5.QtCore import Qt, QTimer

from drivers.main_driver import MainDriver
from processing.freshness import find_peaks_in_chromatogram, calculate_freshness_phase
from processing.peak_fitter import fit_peaks, peak_area_right
from processing.data_exporter import export_to_csv


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("MFMonitor - Оптико-электронный сенсор свежести")
        self.setGeometry(100, 100, 1200, 800)

        self.driver = None
        self.available_ports = []

        # Данные сессии
        self.session_active = False
        self.session_paused = False
        self.session_data = {
            'time_raw': [],
            'time_shifted': [],
            'signal': [],
            'T': [],
            'OD': []
        }
        self.session_start_time = None
        self.session_interval = 1.0       # сек
        self.session_duration = 600       # сек
        self.sample_name = "Sample"
        self.ton_ms = 0
        self.toff_ms = 0

        self.timer = QTimer()
        self.timer.timeout.connect(self.measure_step)

        # Опорные сигналы
        self.I0 = None
        self.Id = None

        # Счётчик для периодического обновления Id (каждые 10 измерений)
        self.dark_update_counter = 0
        self.dark_update_interval = 10

        self.setup_ui()

    def setup_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)

        # Верхняя панель управления
        top_panel = QHBoxLayout()
        self.btn_100 = QPushButton("100% signal")
        self.btn_settings = QPushButton("Sensor settings")
        self.btn_new_session = QPushButton("New session")
        self.btn_single = QPushButton("Single measurement")
        self.btn_exit = QPushButton("Exit")

        self.combo_port = QComboBox()
        self.scan_ports()
        self.label_status = QLabel("Статус: готов")

        self.btn_connect = QPushButton("Connect")
        self.btn_connect.clicked.connect(self.connect_to_device)

        # Кнопки управления сессией (изначально скрыты/неактивны)
        self.btn_pause = QPushButton("Pause")
        self.btn_stop = QPushButton("Stop")
        self.btn_pause.setEnabled(False)
        self.btn_stop.setEnabled(False)
        self.btn_pause.clicked.connect(self.toggle_pause)
        self.btn_stop.clicked.connect(self.stop_session)

        top_panel.addWidget(self.btn_connect)
        top_panel.addWidget(self.btn_100)
        top_panel.addWidget(self.btn_settings)
        top_panel.addWidget(self.btn_new_session)
        top_panel.addWidget(self.btn_single)
        top_panel.addWidget(self.btn_pause)
        top_panel.addWidget(self.btn_stop)
        top_panel.addStretch()
        top_panel.addWidget(self.combo_port)
        top_panel.addWidget(self.btn_exit)
        top_panel.addWidget(self.label_status)

        main_layout.addLayout(top_panel)

        # Центральная область: график и таблица
        splitter = QSplitter(Qt.Vertical)

        self.graph = pg.PlotWidget()
        # ИЗМЕНЕНО: начальная подпись оси Y соответствует первому режиму ("Сигнал")
        self.graph.setLabel('left', 'Сигнал')
        self.graph.setLabel('bottom', 'Время, с')
        self.graph.showGrid(x=True, y=True)
        self.curve = self.graph.plot(pen='y')
        splitter.addWidget(self.graph)

        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["Time (raw)", "Time (shifted)", "Signal", "T%", "OD"])
        splitter.addWidget(self.table)

        main_layout.addWidget(splitter)

        # Нижняя панель
        bottom_panel = QHBoxLayout()
        bottom_panel.addWidget(QLabel("Diagram mode:"))
        self.combo_mode = QComboBox()
        self.combo_mode.addItems(["Сигнал", "Пропускание T%", "Оптическая плотность OD"])
        self.combo_mode.currentIndexChanged.connect(self.update_graph_mode)
        bottom_panel.addWidget(self.combo_mode)
        bottom_panel.addStretch()
        self.label_time_index = QLabel("Индекс Time: ---")
        self.label_phase = QLabel("Фаза порчи: ---")
        bottom_panel.addWidget(self.label_time_index)
        bottom_panel.addWidget(self.label_phase)
        main_layout.addLayout(bottom_panel)

        # Подключение сигналов
        self.btn_100.clicked.connect(self.measure_100)
        self.btn_settings.clicked.connect(self.open_sensor_settings)
        self.btn_new_session.clicked.connect(self.open_session_dialog)
        self.btn_single.clicked.connect(self.single_measurement)
        self.btn_exit.clicked.connect(self.close)

    def scan_ports(self):
        try:
            tmp_driver = MainDriver()
            self.available_ports = tmp_driver.list_available_ports()
        except Exception:
            self.available_ports = []
        self.combo_port.clear()
        self.combo_port.addItems(self.available_ports)
        if self.available_ports:
            self.combo_port.setCurrentIndex(0)

    def connect_to_device(self):
        port = self.combo_port.currentText()
        if not port:
            QMessageBox.warning(self, "Ошибка", "Выберите порт")
            return
        try:
            self.driver = MainDriver(port=port)
            self.driver.connect()
            self.label_status.setText(f"Подключено к {port}")
            # Читаем текущие параметры TON/TOFF
            params = self.driver.get_params()
            self.ton_ms = params.get('TON', 0)
            self.toff_ms = params.get('TOFF', 0)
        except Exception as e:
            QMessageBox.critical(self, "Ошибка подключения", str(e))
            self.driver = None

    def open_sensor_settings(self):
        if not self.check_connection():
            return
        from sensor_dialog import SensorDialog
        dlg = SensorDialog(self.driver, self)
        if dlg.exec_():
            # Обновить локальные значения TON/TOFF после изменения
            params = self.driver.get_params()
            self.ton_ms = params.get('TON', 0)
            self.toff_ms = params.get('TOFF', 0)

    def measure_100(self):
        if not self.check_connection():
            return
        try:
            self.Id = self.driver.measure_dark()
            # Включаем светодиод для опорного измерения
            self.driver.set_led(True)
            time.sleep(0.1)
            self.I0 = self.driver.measure_ref()
            self.driver.set_led(False)
            self.label_status.setText(f"100% signal: I0={self.I0}, Id={self.Id}")
            QMessageBox.information(self, "Калибровка", "Опорные сигналы сохранены.")
        except Exception as e:
            QMessageBox.critical(self, "Ошибка измерения", str(e))

    def open_session_dialog(self):
        if not self.check_connection():
            return
        from session_dialog import SessionDialog
        dlg = SessionDialog(self.driver, self)
        if dlg.exec_():
            params = dlg.get_params()
            self.session_interval = params['interval']
            self.session_duration = params['duration']
            self.sample_name = params['sample_name']
            self.start_session()

    def start_session(self):
        if self.I0 is None or self.Id is None:
            QMessageBox.warning(self, "Предупреждение", "Сначала выполните 100% signal.")
            return

        # Активируем импульсный режим, если TON и TOFF заданы (>0)
        if self.ton_ms > 0 and self.toff_ms > 0:
            self.driver.set_timing(self.ton_ms, self.toff_ms)
            # Импульсный режим активируется автоматически в прошивке
        else:
            # Ручной режим: просто включаем светодиод
            self.driver.set_led(True)

        self.session_active = True
        self.session_paused = False
        self.btn_pause.setEnabled(True)
        self.btn_stop.setEnabled(True)
        self.btn_new_session.setEnabled(False)

        # Очистка данных
        self.session_data = {
            'time_raw': [],
            'time_shifted': [],
            'signal': [],
            'T': [],
            'OD': []
        }
        self.table.setRowCount(0)
        self.session_start_time = time.time()
        self.dark_update_counter = 0

        self.timer.start(int(self.session_interval * 1000))

    def toggle_pause(self):
        if not self.session_active:
            return
        self.session_paused = not self.session_paused
        if self.session_paused:
            self.timer.stop()
            self.btn_pause.setText("Resume")
            self.label_status.setText("Сессия на паузе")
        else:
            self.timer.start(int(self.session_interval * 1000))
            self.btn_pause.setText("Pause")
            self.label_status.setText("Сессия активна")

    def stop_session(self):
        self.timer.stop()
        self.session_active = False
        self.session_paused = False
        self.btn_pause.setEnabled(False)
        self.btn_stop.setEnabled(False)
        self.btn_new_session.setEnabled(True)
        self.btn_pause.setText("Pause")
        # Выключаем светодиод (импульсный режим отключается командой LED=0)
        self.driver.set_led(False)
        self.label_status.setText("Сессия завершена")
        self.process_chromatogram()

    def measure_step(self):
        if self.session_paused or not self.session_active:
            return

        try:
            # Периодическое обновление темнового сигнала
            self.dark_update_counter += 1
            if self.dark_update_counter >= self.dark_update_interval:
                self.Id = self.driver.measure_dark()
                self.dark_update_counter = 0

            # Измеряем рабочий сигнал
            signal = self.driver.measure()
            current_time = time.time() - self.session_start_time

            # Вычисляем T% и OD
            T = ((signal - self.Id) / (self.I0 - self.Id)) * 100.0 if self.I0 != self.Id else 0.0
            if T <= 0:
                OD = 0.0
            else:
                OD = np.log10(100.0 / T)

            # Сохраняем
            self.session_data['time_raw'].append(current_time)
            self.session_data['signal'].append(signal)
            self.session_data['T'].append(T)
            self.session_data['OD'].append(OD)

            # Обновляем таблицу (пока без сдвига)
            row = self.table.rowCount()
            self.table.insertRow(row)
            self.table.setItem(row, 0, QTableWidgetItem(f"{current_time:.1f}"))
            self.table.setItem(row, 1, QTableWidgetItem(""))  # заполнится после сдвига
            self.table.setItem(row, 2, QTableWidgetItem(str(signal)))
            self.table.setItem(row, 3, QTableWidgetItem(f"{T:.2f}"))
            self.table.setItem(row, 4, QTableWidgetItem(f"{OD:.3f}"))

            self.update_graph()

            # Проверка окончания сессии
            if current_time >= self.session_duration:
                self.stop_session()
        except Exception as e:
            QMessageBox.critical(self, "Ошибка измерения", str(e))
            self.stop_session()

    def update_graph(self):
        # Определяем режим и соответствующие данные, а также подпись оси Y
        mode = self.combo_mode.currentIndex()
        if mode == 0:
            y = self.session_data['signal']
            ylabel = "Сигнал"
            # self.graph.setTitle("График сигнала")   # при желании можно менять заголовок
        elif mode == 1:
            y = self.session_data['T']
            ylabel = "Пропускание T%"
        else:
            y = self.session_data['OD']
            ylabel = "Оптическая плотность OD"

        self.graph.setLabel('left', ylabel)   # <-- ИЗМЕНЕНО: динамическая подпись оси

        x = self.session_data.get('time_shifted') if self.session_data['time_shifted'] else self.session_data['time_raw']
        if x:
            self.curve.setData(x, y)

    def update_graph_mode(self):
        # Этот слот вызывается при смене режима, обновляем график (и метку оси)
        self.update_graph()

    def process_chromatogram(self):
        if len(self.session_data['signal']) < 2:
            self.label_time_index.setText("Индекс Time: недостаточно данных")
            return

        x_raw = np.array(self.session_data['time_raw'])
        y = np.array(self.session_data['OD'])

        # Находим пики
        peaks, _ = find_peaks_in_chromatogram(x_raw, y)
        if len(peaks) < 2:
            self.label_time_index.setText("Индекс Time: не найдено двух пиков")
            self.session_data['time_shifted'] = x_raw  # без сдвига
            self.export_results()
            return

        # Берём два самых высоких пика
        peak_heights = y[peaks]
        sorted_idx = np.argsort(peak_heights)[-2:]
        main_peaks = peaks[sorted_idx]
        main_peaks.sort()
        t0_first = x_raw[main_peaks[0]]
        time_shifted = x_raw - t0_first
        time_index = x_raw[main_peaks[1]] - t0_first

        # Сохраняем сдвинутое время
        self.session_data['time_shifted'] = time_shifted.tolist()

        # Обновляем таблицу
        for row, t_shift in enumerate(time_shifted):
            self.table.setItem(row, 1, QTableWidgetItem(f"{t_shift:.1f}"))

        phase = calculate_freshness_phase(time_index)
        self.label_time_index.setText(f"Индекс Time: {time_index:.1f} с")
        self.label_phase.setText(f"Фаза порчи: {phase}")

        # Обновляем график со сдвинутым временем
        self.update_graph()

        self.export_results()

    def export_results(self):
        filename = export_to_csv(
            self.session_data,
            self.sample_name,
            self.label_time_index.text(),
            self.label_phase.text()
        )
        self.label_status.setText(f"Результаты сохранены: {filename}")

    def single_measurement(self):
        if not self.check_connection():
            return
        if self.I0 is None or self.Id is None:
            QMessageBox.warning(self, "Предупреждение", "Сначала выполните 100% signal.")
            return
        try:
            self.driver.set_led(True)
            time.sleep(0.05)
            signal = self.driver.measure()
            self.driver.set_led(False)
            T = ((signal - self.Id) / (self.I0 - self.Id)) * 100.0 if self.I0 != self.Id else 0.0
            OD = np.log10(100.0 / T) if T > 0 else 0.0
            msg = f"I-I0: {signal - self.Id}\nT%: {T:.2f}\nOD: {OD:.3f}"
            QMessageBox.information(self, "Однократное измерение", msg)
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", str(e))

    def check_connection(self):
        if self.driver is None or not self.driver.connected:
            QMessageBox.warning(self, "Ошибка", "Сначала подключитесь к устройству")
            return False
        return True

    def closeEvent(self, event):
        if self.driver and self.driver.connected:
            self.driver.disconnect()
        event.accept()