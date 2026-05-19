import numpy as np
from scipy.optimize import curve_fit
from scipy.integrate import quad
from scipy.signal import find_peaks

def bi_gaussian(x, A, x0, sigma1, sigma2):
    """
    Би-гауссова функция с разной шириной слева и справа от x0.
    """
    sigma = np.where(x < x0, sigma1, sigma2)
    return A * np.exp(-(x - x0)**2 / (2 * sigma**2))

def multi_bi_gaussian(x, *params):
    """
    Сумма нескольких би-гауссовых пиков.
    params: для каждого пика [A, x0, sigma1, sigma2] подряд.
    """
    n_peaks = len(params) // 4
    y = np.zeros_like(x, dtype=float)
    for i in range(n_peaks):
        A = params[4*i]
        x0 = params[4*i+1]
        sigma1 = params[4*i+2]
        sigma2 = params[4*i+3]
        y += bi_gaussian(x, A, x0, sigma1, sigma2)
    return y

def fit_peaks(x_data, y_data, n_peaks=2, initial_guesses=None):
    """
    Аппроксимирует кривую суммой би-гауссовых пиков.
    Возвращает оптимальные параметры и ковариационную матрицу.
    """
    if len(x_data) < 10:
        raise ValueError("Недостаточно данных для аппроксимации")

    if initial_guesses is None:
        peaks, _ = find_peaks(y_data, distance=len(x_data)//(n_peaks*2))
        if len(peaks) < n_peaks:
            indices = np.argsort(y_data)[-n_peaks:]
            peaks = np.sort(indices)
        peaks = np.sort(peaks[:n_peaks])
        initial = []
        for idx in peaks:
            A0 = y_data[idx]
            x0 = x_data[idx]
            half_max = A0 / 2
            # Оценка ширины
            left_idx = np.where(y_data[:idx] <= half_max)[0]
            left = x_data[left_idx[-1]] if len(left_idx) > 0 else x_data[0]
            right_idx = np.where(y_data[idx:] <= half_max)[0]
            right = x_data[idx + right_idx[0]] if len(right_idx) > 0 else x_data[-1]
            sigma1 = max((x0 - left) / 2, 0.01)
            sigma2 = max((right - x0) / 2, 0.01)
            initial.extend([A0, x0, sigma1, sigma2])
    else:
        initial = initial_guesses

    bounds_low = []
    bounds_high = []
    for _ in range(n_peaks):
        bounds_low.extend([0, x_data[0], 0.001, 0.001])
        bounds_high.extend([np.inf, x_data[-1], np.inf, np.inf])

    try:
        popt, pcov = curve_fit(multi_bi_gaussian, x_data, y_data,
                               p0=initial, bounds=(bounds_low, bounds_high),
                               maxfev=5000)
        return popt, pcov
    except Exception as e:
        print(f"Fit failed: {e}")
        return initial, None

def peak_area_right(params, peak_index, x_max):
    """
    Площадь правой половины указанного пика (от x0 до x_max).
    """
    A = params[4*peak_index]
    x0 = params[4*peak_index+1]
    sigma2 = params[4*peak_index+3]

    def f(x):
        return A * np.exp(-(x - x0)**2 / (2 * sigma2**2))

    area, _ = quad(f, x0, x_max, limit=100)
    return area