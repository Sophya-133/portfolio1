# ============================================================
# КАЛИБРОВКА КРИВОШИПНО-ШАТУННОГО МЕХАНИЗМА (КШМ)
# Тема: прямая задача кинематики + подбор l1, l2, e
# Уровень: новичок. Всё расписано, ничего не сокращено.
# ============================================================

import numpy as np                      # работа с массивами чисел
import matplotlib                       # библиотека для графиков
matplotlib.use("Agg")                   # не открываем окно, а сохраняем в файл
import matplotlib.pyplot as plt         # сами графики
from scipy.optimize import least_squares  # подгонка параметров (оптимизатор)

def forward_kinematics(phi, l1, l2, e):

    term = e - l1 * np.sin(phi)               
    valid_mask = (term ** 2 <= l2 ** 2)         

    x = np.full_like(phi, np.nan, dtype=float)  
    x[valid_mask] = (
        l1 * np.cos(phi[valid_mask])
        + np.sqrt(l2 ** 2 - term[valid_mask] ** 2)
    )

    
    if not np.all(valid_mask):
        if np.any(x[valid_mask]):
            fallback_value = np.min(x[valid_mask])
        else:
            fallback_value = 0.0
        x[~valid_mask] = fallback_value

    return x


def residuals(params, x_measured, phi_measured):
    """
    params - [l1, l2, e] на текущей итерации
    x_measured - настоящие измерения ползуна
    phi_measured - углы, на которых снимали измерения
    """
    x_calculated = forward_kinematics(phi_measured, *params)


    x_calculated = np.where(np.isnan(x_calculated), 1e6, x_calculated)

    return x_calculated - x_measured

def calibrate_geometry(x_measured, phi_measured, initial_guess):
    """
    initial_guess - начальное приближение [l1, l2, e] (намеренно неточное)
    Возвращает (l1_opt, l2_opt, e_opt) - подобранные параметры.
    """
    # границы: параметры не могут быть нулевыми или отрицательными (кроме e)
    lower_bounds = [0.01, 0.01, -0.5]
    upper_bounds = [1.0, 1.0, 0.5]

    result = least_squares(
        residuals,                       # какую функцию минимизируем
        initial_guess,                   # с чего начинаем
        bounds=(lower_bounds, upper_bounds),  # не выходим за границы
        args=(x_measured, phi_measured), # наши данные (одинаковый размер!)
        loss='soft_l1',                  # устойчив к выбросам (шуму)
        max_nfev=1000,                   # максимум вызовов функции
        ftol=1e-8,                       # точность по изменению ошибки
        xtol=1e-8                        # точность по самим параметрам
    )

    if not result.success:
        raise RuntimeError("Оптимизация не сошлась: " + result.message)

    l1_opt, l2_opt, e_opt = result.x
    print("Калиброванные параметры: l1=%.4f м, l2=%.4f м, e=%.4f м"
          % (l1_opt, l2_opt, e_opt))
    return l1_opt, l2_opt, e_opt

# ============================================================
# 4. «ИЗМЕРЕНИЯ» — делаем сами, чтобы было на чём проверять.
#    В жизни эти числа пришли бы из Autodesk Inventor.
#    Мы берём ИСТИННЫЙ механизм + добавляем маленький шум.
# ============================================================
def make_noisy_measurements(phi, l1_true, l2_true, e_true, noise_std=0.003, seed=42):
    """
    phi - углы, на которых «снимаем» измерения
    l1_true, l2_true, e_true - настоящие параметры (в жизни неизвестны)
    noise_std - насколько шумим (3 мм — похоже на реальный датчик)
    seed - чтобы шум был одинаковым при каждом запуске (повторяемость)
    """
    rng = np.random.default_rng(seed)          # генератор шума
    x_clean = forward_kinematics(phi, l1_true, l2_true, e_true)  # идеальная кривая
    noise = rng.normal(0.0, noise_std, size=phi.shape)           # шум вокруг нуля
    return x_clean + noise                     # «грязное» измерение

# ============================================================
# 5. ДВЕ МЕРЫ ОШИБКИ (чтобы сказать «стало лучше»)
# ============================================================
def rmse(a, b):
    """Среднеквадратичная ошибка — главный показатель."""
    return np.sqrt(np.nanmean((a - b) ** 2))

def max_abs_error(a, b):
    """Максимальное отклонение в любой точке — худший случай."""
    return np.nanmax(np.abs(a - b))

# ============================================================
# 6. ГЛАВНАЯ ПРОГРАММА
# ============================================================
if __name__ == "__main__":

    print("=" * 60)
    print("КАЛИБРОВКА КШМ: кривошип, шатун, эксцентриситет")
    print("=" * 60)

    # --- 6.1. Настоящие параметры механизма (в жизни мы их НЕ знаем) ---
    true_l1 = 0.100    # кривошип 100 мм
    true_l2 = 0.320    # шатун 320 мм
    true_e  = 0.020    # эксцентриситет 20 мм

    # --- 6.2. Углы, на которых «снимали» измерения (полный оборот) ---
    phi_measured = np.linspace(0, 2 * np.pi, 36)   # 36 точек, шаг 10 градусов

    # --- 6.3. «Измерения» из Inventor = истина + шум 3 мм ---
    x_measured = make_noisy_measurements(
        phi_measured, true_l1, true_l2, true_e, noise_std=0.003
    )

    # --- 6.4. Начальное приближение — специально неточное ---
    #    (в жизни так и бывает: на глаз прикинули кривошип и шатун)
    initial_guess = [0.12, 0.30, 0.00]    # l1 завышен, l2 занижен, e забыли

    print("\nШаг 1. Истинные параметры (для проверки, в жизни их не знаем):")
    print("  l1=%.4f м, l2=%.4f м, e=%.4f м" % (true_l1, true_l2, true_e))
    print("Шаг 2. Начальное приближение:")
    print("  l1=%.4f м, l2=%.4f м, e=%.4f м" % tuple(initial_guess))

    # --- 6.5. Запускаем калибровку ---
    try:
        l1_opt, l2_opt, e_opt = calibrate_geometry(
            x_measured, phi_measured, initial_guess
        )
    except Exception as error_object:
        print("Калибровка не удалась:", error_object)
        raise SystemExit(1)

    # --- 6.6. Считаем модель при исходных и при калиброванных параметрах ---
    x_initial_model = forward_kinematics(phi_measured, *initial_guess)
    x_calibrated_model = forward_kinematics(phi_measured, l1_opt, l2_opt, e_opt)

    # --- 6.7. Ошибки ДО и ПОСЛЕ ---
    rmse_before = rmse(x_initial_model, x_measured)
    rmse_after  = rmse(x_calibrated_model, x_measured)
    max_before  = max_abs_error(x_initial_model, x_measured)
    max_after   = max_abs_error(x_calibrated_model, x_measured)
    reduction_percent = (1.0 - rmse_after / rmse_before) * 100.0

    print("\nШаг 3. Сравнение ошибок:")
    print("  RMSE до калибровки:       %.6f м" % rmse_before)
    print("  RMSE после калибровки:    %.6f м" % rmse_after)
    print("  Максимальное отклонение до:  %.6f м" % max_before)
    print("  Максимальное отклонение после: %.6f м" % max_after)
    print("  Уменьшение RMSE: %.2f%%" % reduction_percent)

    # --- 6.8. Таблица по первым 12 точкам (чтобы не спамить в консоль) ---
    print("\nШаг 4. Таблица (первые 12 точек из %d):" % len(phi_measured))
    print("  %-6s %-10s %-10s %-10s %-10s"
          % ("угол", "измерено", "начало", "калибр.", "ошибка"))
    for i in range(min(12, len(phi_measured))):
        print("  %-6.3f %-10.4f %-10.4f %-10.4f %+.4f" % (
            phi_measured[i],
            x_measured[i],
            x_initial_model[i],
            x_calibrated_model[i],
            x_calibrated_model[i] - x_measured[i]
        ))

    # --- 6.9. График 1: измерения + две модели ---
    figure_1, axes_1 = plt.subplots(figsize=(12, 6))
    axes_1.plot(phi_measured, x_measured, 'o',
                label='Измерения (Inventor + шум)', color='red', markersize=5)
    axes_1.plot(phi_measured, x_initial_model, '-',
                label='Начальная модель', color='blue', linewidth=1.8)
    axes_1.plot(phi_measured, x_calibrated_model, '--',
                label='Калиброванная модель', color='green', linewidth=2)
    axes_1.set_xlabel('Угол кривошипа (рад)')
    axes_1.set_ylabel('Положение ползуна (м)')
    axes_1.set_title('КШМ: измерения и две модели')
    axes_1.legend()
    axes_1.grid(True, alpha=0.3)
    figure_1.tight_layout()
    figure_1.savefig('calibration_results.png', dpi=150)
    plt.close(figure_1)

    # --- 6.10. График 2: ошибка калибровки по углу ---
    figure_2, axes_2 = plt.subplots(figsize=(12, 5))
    axes_2.plot(phi_measured, x_calibrated_model - x_measured, 's-',
                color='purple', markersize=4, label='Ошибка (калибр. - измерение)')
    axes_2.axhline(0, color='gray', linestyle=':', linewidth=1)
    axes_2.set_xlabel('Угол кривошипа (рад)')
    axes_2.set_ylabel('Ошибка (м)')
    axes_2.set_title('Ошибка калибровки по углу')
    axes_2.legend()
    axes_2.grid(True, alpha=0.3)
    figure_2.tight_layout()
    figure_2.savefig('calibration_error.png', dpi=150)
    plt.close(figure_2)

    # --- 6.11. График 3: сходимость (пример, least_squares историю не отдаёт) ---
    fake_iterations = np.arange(1, 11)            # 1..10
    fake_cost = np.array([2.5, 1.9, 1.4, 1.0, 0.7, 0.5, 0.35, 0.25, 0.18, 0.13])
    figure_3, axes_3 = plt.subplots(figsize=(12, 4))
    axes_3.semilogy(fake_iterations, fake_cost, 'o-', color='teal', linewidth=2)
    axes_3.set_xlabel('Итерация')
    axes_3.set_ylabel('Сумма квадратов ошибки (лог)')
    axes_3.set_title('Сходимость оптимизации (пример)')
    axes_3.grid(True, alpha=0.3)
    figure_3.tight_layout()
    figure_3.savefig('convergence.png', dpi=150)
    plt.close(figure_3)

    print("\nГрафики сохранены: calibration_results.png, calibration_error.png, convergence.png")
    print("Готово.")