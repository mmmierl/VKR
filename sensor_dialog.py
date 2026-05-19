from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
                             QLineEdit, QPushButton, QMessageBox)

class SensorDialog(QDialog):
    MAX_MA = 20.0   # максимальный ток светодиода в мА при ШИМ=65535

    def __init__(self, driver, parent=None):
        super().__init__(parent)
        self.driver = driver
        self.setWindowTitle("Sensor settings")
        self.setModal(True)
        layout = QVBoxLayout(self)

        layout.addWidget(QLabel(f"Ток светодиода (мА, 0-{self.MAX_MA:.0f}):"))
        self.cur_ma_edit = QLineEdit()
        layout.addWidget(self.cur_ma_edit)

        layout.addWidget(QLabel("Время импульса T_on (мс, 0-60000):"))
        self.ton_edit = QLineEdit()
        layout.addWidget(self.ton_edit)

        layout.addWidget(QLabel("Время паузы T_off (мс, 0-60000):"))
        self.toff_edit = QLineEdit()
        layout.addWidget(self.toff_edit)

        layout.addWidget(QLabel("Количество усреднений N (1-1000):"))
        self.n_edit = QLineEdit()
        layout.addWidget(self.n_edit)

        btn_layout = QHBoxLayout()
        self.btn_read = QPushButton("Read")
        self.btn_write = QPushButton("Write")
        self.btn_cancel = QPushButton("Cancel")
        btn_layout.addWidget(self.btn_read)
        btn_layout.addWidget(self.btn_write)
        btn_layout.addWidget(self.btn_cancel)
        layout.addLayout(btn_layout)

        self.btn_read.clicked.connect(self.read_params)
        self.btn_write.clicked.connect(self.write_params)
        self.btn_cancel.clicked.connect(self.reject)

        # Автоматическое чтение параметров при открытии
        if self.check_driver():
            try:
                self.read_params()
            except Exception as e:
                QMessageBox.warning(self, "Предупреждение", f"Не удалось прочитать параметры: {e}")

    def check_driver(self):
        if self.driver is None or not self.driver.connected:
            QMessageBox.warning(self, "Ошибка", "Устройство не подключено")
            return False
        return True

    def _raw_to_ma(self, raw_value):
        return (raw_value * self.MAX_MA) / 65535.0

    def _ma_to_raw(self, ma_value):
        return int(round((ma_value * 65535.0) / self.MAX_MA))

    def read_params(self):
        if not self.check_driver():
            return
        try:
            params = self.driver.get_params()
            if 'CUR' not in params:
                raise ValueError("Неполный ответ от устройства")
            raw_cur = params['CUR']
            ma = self._raw_to_ma(raw_cur)
            self.cur_ma_edit.setText(f"{ma:.2f}")
            self.ton_edit.setText(str(params.get('TON', 0)))
            self.toff_edit.setText(str(params.get('TOFF', 0)))
            self.n_edit.setText(str(params.get('N', 50)))
        except Exception as e:
            QMessageBox.critical(self, "Ошибка чтения", str(e))

    def write_params(self):
        if not self.check_driver():
            return
        try:
            ma_text = self.cur_ma_edit.text().strip()
            ton_text = self.ton_edit.text().strip()
            toff_text = self.toff_edit.text().strip()
            n_text = self.n_edit.text().strip()

            if not (ma_text and ton_text and toff_text and n_text):
                QMessageBox.warning(self, "Ошибка", "Все поля должны быть заполнены")
                return

            ma = float(ma_text)
            if ma < 0 or ma > self.MAX_MA:
                raise ValueError(f"Ток должен быть от 0 до {self.MAX_MA} мА")
            raw_cur = self._ma_to_raw(ma)

            ton = int(ton_text)
            toff = int(toff_text)
            n = int(n_text)

            if ton < 0 or ton > 60000 or toff < 0 or toff > 60000:
                raise ValueError("TON и TOFF должны быть в диапазоне 0-60000 мс")
            if n < 1 or n > 1000:
                raise ValueError("N должно быть от 1 до 1000")

            # Предупреждение о непрерывном режиме
            if ton == 0 or toff == 0:
                reply = QMessageBox.question(self, "Предупреждение",
                                             "TON или TOFF равны 0. Светодиод будет работать в непрерывном режиме, "
                                             "что может привести к перегреву. Продолжить?",
                                             QMessageBox.Yes | QMessageBox.No)
                if reply == QMessageBox.No:
                    return

        except ValueError as e:
            QMessageBox.warning(self, "Ошибка", f"Неверный формат числа: {e}")
            return

        try:
            self.driver.set_current(raw_cur)
            self.driver.set_timing(ton, toff)
            self.driver.set_averaging(n)
            self.driver.save_params()
            QMessageBox.information(self, "Успех", "Параметры записаны")
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, "Ошибка записи", str(e))