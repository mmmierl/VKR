import serial
import serial.tools.list_ports
import time
from .base_driver import BaseDriver

class MainDriver(BaseDriver):
    def __init__(self, port=None, baudrate=115200, timeout=1):
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self.ser = None
        self.connected = False

    def list_available_ports(self):
        return [port.device for port in serial.tools.list_ports.comports()]

    def connect(self, port=None):
        if port:
            self.port = port
        if not self.port:
            raise ValueError("Port not specified")
        try:
            self.ser = serial.Serial(self.port, self.baudrate, timeout=self.timeout)
            self.connected = True
            # Проверка связи
            resp = self.send_command("GET_PARAMS")
            if not resp:
                raise ConnectionError("No response from device")
            return True
        except Exception as e:
            self.connected = False
            raise ConnectionError(f"Failed to connect: {e}")

    def disconnect(self):
        if self.ser and self.ser.is_open:
            self.ser.close()
        self.connected = False

    def send_command(self, cmd):
        if not self.ser or not self.ser.is_open:
            raise ConnectionError("Port not open")
        # Отправляем команду с \n (прошивка ожидает \n)
        self.ser.write((cmd + '\n').encode())
        response = self.ser.readline().decode().strip()
        if not response:
            raise TimeoutError(f"No response for command: {cmd}")
        return response

    def set_led(self, state):
        cmd = f"LED={1 if state else 0}"
        resp = self.send_command(cmd)
        return resp == "OK"

    def set_current(self, value):
        cmd = f"CUR={value}"
        resp = self.send_command(cmd)
        return resp == "OK"

    def set_timing(self, ton_ms, toff_ms):
        resp1 = self.send_command(f"TON={ton_ms}")
        resp2 = self.send_command(f"TOFF={toff_ms}")
        return resp1 == "OK" and resp2 == "OK"

    def set_averaging(self, n):
        cmd = f"N={n}"
        resp = self.send_command(cmd)
        return resp == "OK"

    def measure_dark(self):
        resp = self.send_command("MEASURE_DARK")
        if resp.startswith("DARK="):
            return int(resp[5:])
        else:
            raise IOError(f"Unexpected response: {resp}")

    def measure_ref(self):
        resp = self.send_command("MEASURE_REF")
        if resp.startswith("REF="):
            return int(resp[4:])
        else:
            raise IOError(f"Unexpected response: {resp}")

    def measure(self):
        resp = self.send_command("MEASURE")
        if resp.startswith("DATA="):
            return int(resp[5:])
        else:
            raise IOError(f"Unexpected response: {resp}")

    def get_params(self):
        resp = self.send_command("GET_PARAMS")
        # Ожидаем строку вида "TON=0 TOFF=0 N=50 CUR=32768 PULSED=0"
        params = {}
        for part in resp.split():
            if '=' in part:
                k, v = part.split('=')
                try:
                    params[k] = int(v)
                except ValueError:
                    params[k] = v
        return params

    def save_params(self):
        resp = self.send_command("SAVE")
        return resp == "OK"