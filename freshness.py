import numpy as np
from scipy.signal import find_peaks

def shift_peak_to_zero(x_data, y_data, peak_index):
    """
    Сдвигает временную ось так, чтобы указанный пик оказался в нуле.
    Возвращает новые x и исходные y.
    """
    if len(x_data) == 0 or peak_index >= len(x_data):
        return x_data, y_data
    x0 = x_data[peak_index]
    x_new = x_data - x0
    return x_new, y_data

def find_peaks_in_chromatogram(x_data, y_data, height_ratio=0.1, distance=10):
    """
    Находит пики на хроматограмме.
    height_ratio: минимальная высота пика относительно максимального значения.
    distance: минимальное расстояние между пиками (в индексах).
    Возвращает индексы пиков и свойства.
    """
    if len(y_data) == 0:
        return np.array([]), {}
    max_val = np.max(y_data)
    height = max_val * height_ratio
    peaks, properties = find_peaks(y_data, height=height, distance=distance)
    return peaks, properties

def calculate_freshness_phase(time_diff_sec):
    """
    Определяет фазу порчи по индексу Time согласно шкале UN FAO.
    """
    if time_diff_sec <= 130:
        return 0
    elif time_diff_sec <= 180:
        return 1
    elif time_diff_sec <= 210:
        return 2
    elif time_diff_sec <= 270:
        return 3
    else:
        return 4

def compute_time_index(peaks_times):
    """
    По временам пиков вычисляет индекс Time (разница между вторым и первым).
    Если пиков меньше двух, возвращает None.
    """
    if len(peaks_times) < 2:
        return None
    return peaks_times[1] - peaks_times[0]