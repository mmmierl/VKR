import csv
import os
from datetime import datetime

def export_to_csv(session_data, sample_name, time_index_text, phase_text):
    """
    Сохраняет данные сессии в CSV файл.
    Возвращает имя файла.
    
    Требования к session_data:
      - 'time_raw'     : list[float]   исходное время (с)
      - 'time_shifted' : list[float]   время со сдвигом (отдельный массив!)
      - 'signal'       : list[float]
      - 'T'            : list[float]
      - 'OD'           : list[float]
    """
    output_dir = "Control_Runs"
    os.makedirs(output_dir, exist_ok=True)

    # Извлекаем Time Index и Phase для имени файла
    time_index_str = time_index_text.replace("Индекс Time: ", "").split()[0]
    phase_str = phase_text.replace("Фаза порчи: ", "")

    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    filename = f"{sample_name}_Time{time_index_str}_Phase{phase_str}_{timestamp}.csv"
    filepath = os.path.join(output_dir, filename)

    with open(filepath, 'w', newline='', encoding='utf-8-sig') as f:
        writer = csv.writer(f)
        # Заголовок из 5 столбцов
        writer.writerow(["Time_shifted_s", "Signal", "T_percent", "OD", "Time_raw_s"])

        # Извлекаем массивы (жёстко требуем 'time_shifted')
        time_shifted = session_data['time_shifted']   # обязательно отдельный список
        time_raw = session_data['time_raw']
        signal = session_data['signal']
        T = session_data['T']
        OD = session_data['OD']

        # Проверка одинаковой длины
        n = len(signal)
        if not (len(time_shifted) == n and len(time_raw) == n and len(T) == n and len(OD) == n):
            raise ValueError("Массивы в session_data имеют разную длину")

        # Запись данных
        for i in range(n):
            writer.writerow([
                f"{time_shifted[i]:.3f}",
                signal[i],
                f"{T[i]:.3f}",
                f"{OD[i]:.3f}",
                f"{time_raw[i]:.3f}"
            ])

    return filepath