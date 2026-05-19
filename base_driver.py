from abc import ABC, abstractmethod

class BaseDriver(ABC):
    @abstractmethod
    def connect(self, port=None):
        pass

    @abstractmethod
    def disconnect(self):
        pass

    @abstractmethod
    def send_command(self, cmd):
        """Отправить команду, вернуть ответ (строку)"""
        pass

    @abstractmethod
    def set_led(self, state):
        """state: True/False"""
        pass

    @abstractmethod
    def set_current(self, value):
        """Установить ток светодиода (0-65535)"""
        pass

    @abstractmethod
    def set_timing(self, ton_ms, toff_ms):
        pass

    @abstractmethod
    def set_averaging(self, n):
        pass

    @abstractmethod
    def measure_dark(self):
        """Вернуть значение темнового сигнала (int)"""
        pass

    @abstractmethod
    def measure_ref(self):
        """Вернуть опорный сигнал (int) - светодиод вкл, чистый буфер"""
        pass

    @abstractmethod
    def measure(self):
        """Вернуть текущий сигнал (int)"""
        pass

    @abstractmethod
    def get_params(self):
        """Вернуть словарь с текущими параметрами сенсора"""
        pass

    @abstractmethod
    def save_params(self):
        """Сохранить параметры в EEPROM сенсора"""
        pass