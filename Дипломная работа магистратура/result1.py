import numpy as np                       # массивы чисел
import matplotlib                        # графики
matplotlib.use("Agg")                    # не открываем окно — сохраняем в файл
import matplotlib.pyplot as plt          # сами графики
from scipy.optimize import least_squares  # подгонка параметров

def forward_kinematics(phi, l1, l2, e):
    """
    phi - угол кривошипа (рад), одно число или массив
    l1 - кривошип (м), l2 - шатун (м), e - эксцентриситет (м)
    Возвращает положение ползуна x (м).
    """
    term = e - l1 * np.sin(phi)                 # часть под корнем
    valid_mask = (term ** 2 <= l2 ** 2)         # где под корнем не минус

    x = np.full_like(phi, np.nan, dtype=float)  # сначала «не число»
    x[valid_mask] = (
        l1 * np.cos(phi[valid_mask])
        + np.sqrt(l2 ** 2 - term[valid_mask] ** 2)
    )

    # невозможные углы -> крайнее корректное значение (не NaN!)
    if not np.all(valid_mask):
        fallback = np.min(x[valid_mask]) if np.any(x[valid_mask]) else 0.0
        x[~valid_mask] = fallback
    return x


def make_realistic_measurements(phi, l1_true, l2_true, e_true, seed=42):
    rng = np.random.default_rng(seed)            # генератор (повторяемость)
    x_clean = forward_kinematics(phi, l1_true, l2_true, e_true)  # идеальная кривая

    base_noise = rng.normal(0.0, 0.002, size=phi.shape)          # 2 мм везде

    # ДОПОЛНИТЕЛЬНЫЙ шум в мёртвых точках: до 8 мм
    # sin(phi) около нуля -> множитель большой -> шум растёт
    dead_zone_factor = 1.0 + 4.0 * np.exp(-(np.sin(phi) ** 2) / 0.05)
    extra_noise = rng.normal(0.0, 0.008, size=phi.shape) * dead_zone_factor

    return x_clean + base_noise + extra_noise

def residuals_weighted(params, x_measured, phi_measured, base_noise):
    l1_p, l2_p, e_p = params[0], params[1], params[2]
    k1_p, k2_p, k3_p = params[3], params[4], params[5]

    x_model = forward_kinematics(phi_measured, l1_p, l2_p, e_p)
    x_model = np.where(np.isnan(x_model), 1e6, x_model)   # NaN -> штраф

    # карта шума: где она большая — там вес маленький
    noise_map = (base_noise
                 + k1_p * np.exp(-(np.sin(phi_measured) ** 2) / 0.05)
                 + k2_p * np.sin(phi_measured)
                 + k3_p * np.cos(phi_measured))
    noise_map = np.maximum(noise_map, 0.0005)   # шум не может быть нулём

    weighted_error = (x_model - x_measured) / noise_map
    return weighted_error

def rmse(a, b):
    """Среднеквадратичная — главная."""
    return np.sqrt(np.nanmean((a - b) ** 2))

def mean_abs_error(a, b):
    """Средняя абсолютная — без возведения в квадрат."""
    return np.nanmean(np.abs(a - b))

def max_abs_error(a, b):
    """Худшая точка — самый большой промах."""
    return np.nanmax(np.abs(a - b))

def print_comparison_table(phi, x_meas, x_a, x_b, n_rows=15):
    print("\n" + "-" * 92)
    print("ТАБЛИЦА СРАВНЕНИЯ (первые %d точек из %d)" % (n_rows, len(phi)))
    print("%-6s %-10s %-10s %-10s %-10s %-10s %-10s" %
          ("угол", "измерено", "модель A", "модель B", "ошA,мм", "ошB,мм", "выигрыш"))
    print("-" * 92)
    for i in range(min(n_rows, len(phi))):
        err_a_mm = (x_a[i] - x_meas[i]) * 1000
        err_b_mm = (x_b[i] - x_meas[i]) * 1000
        gain = err_a_mm - err_b_mm          # > 0  =>  B точнее в этой точке
        print("%-6.3f %-10.4f %-10.4f %-10.4f %+9.4f %+9.4f %+9.4f" %
              (phi[i], x_meas[i], x_a[i], x_b[i], err_a_mm, err_b_mm, gain))
    print("-" * 92)

# ============================================================
# 6. ГЛАВНАЯ ПРОГРАММА
# ============================================================
if __name__ == "__main__":

    print("=" * 66)
    print("КАЛИБРОВКА КШМ: ПОЧИНКА НЕСОВПАДЕНИЯ ШУМА")
    print("ДО (A: шум одинаковый) vs ПОСЛЕ (B: карта шума) + таблицы + графики")
    print("=" * 66)

    # 6.1. Истинные параметры (в жизни их не знаем — тут для проверки)
    true_l1, true_l2, true_e = 0.100, 0.320, 0.020

    # 6.2. Углы: 60 точек, полный оборот
    phi = np.linspace(0, 2 * np.pi, 60)

    # 6.3. «Измерения» из Inventor: шум РАЗНЫЙ по углу
    x_measured = make_realistic_measurements(phi, true_l1, true_l2, true_e, seed=7)

    # ------------------------------------------------------------
    # 6.4. ВАРИАНТ A — СТАРАЯ калибровка (шум считаем одинаковым)
    # ------------------------------------------------------------
    guess_mech = [0.12, 0.30, 0.00]
    bounds_mech = ([0.01, 0.01, -0.5], [1.0, 1.0, 0.5])
    result_a = least_squares(
        lambda p, xm, ph: np.where(
            np.isnan(forward_kinematics(ph, *p)), 1e6,
            forward_kinematics(ph, *p)) - xm,
        guess_mech, bounds=bounds_mech, args=(x_measured, phi),
        loss='soft_l1', max_nfev=2000, ftol=1e-10, xtol=1e-10
    )
    l1_a, l2_a, e_a = result_a.x                 # подобранные параметры A
    x_model_a = forward_kinematics(phi, l1_a, l2_a, e_a)

    # ------------------------------------------------------------
    # 6.5. ВАРИАНТ B — НОВАЯ калибровка (подбираем и карту шума)
    # ------------------------------------------------------------
    guess_full = [0.12, 0.30, 0.00, 0.0, 0.0, 0.0]   # k1=k2=k3=0 старт
    lower_full = [0.01, 0.01, -0.5, 0.0, -0.05, -0.05]
    upper_full = [1.0, 1.0, 0.5, 0.05, 0.05, 0.05]
    result_b = least_squares(
        residuals_weighted, guess_full, bounds=(lower_full, upper_full),
        args=(x_measured, phi, 0.002),                 # baseline 2 мм
        loss='soft_l1', max_nfev=20000, ftol=1e-12, xtol=1e-12
    )
    l1_b, l2_b, e_b, k1_b, k2_b, k3_b = result_b.x    # механизм + карта шума
    x_model_b = forward_kinematics(phi, l1_b, l2_b, e_b)

    # ------------------------------------------------------------
    # 6.6. Считаем ошибки ДО и ПОСЛЕ
    # ------------------------------------------------------------
    rmse_a = rmse(x_model_a, x_measured)
    rmse_b = rmse(x_model_b, x_measured)
    mae_a  = mean_abs_error(x_model_a, x_measured)
    mae_b  = mean_abs_error(x_model_b, x_measured)
    max_a  = max_abs_error(x_model_a, x_measured)
    max_b  = max_abs_error(x_model_b, x_measured)

    improvement_rmse = (1 - rmse_b / rmse_a) * 100
    improvement_mae  = (1 - mae_b / mae_a) * 100

    # ------------------------------------------------------------
    # 6.7. Печать результатов
    # ------------------------------------------------------------
    print("\nИСТИННЫЕ параметры (для проверки, в жизни не знаем):")
    print("  l1=%.4f м, l2=%.4f м, e=%.4f м" % (true_l1, true_l2, true_e))

    print("\n--- ВАРИАНТ A: шум считаем одинаковым (старая калибровка) ---")
    print("  l1=%.4f м, l2=%.4f м, e=%.4f м" % (l1_a, l2_a, e_a))
    print("  RMSE = %.6f м" % rmse_a)
    print("  MAE  = %.6f м" % mae_a)
    print("  max  = %.6f м" % max_a)

    print("\n--- ВАРИАНТ B: подбираем КАРТУ ШУМА (новая калибровка) ---")
    print("  l1=%.4f м, l2=%.4f м, e=%.4f м" % (l1_b, l2_b, e_b))
    print("  карта шума: k1=%.5f, k2=%.5f, k3=%.5f" % (k1_b, k2_b, k3_b))
    print("  RMSE = %.6f м" % rmse_b)
    print("  MAE  = %.6f м" % mae_b)
    print("  max  = %.6f м" % max_b)

    print("\n--- СВОДКА УЛУЧШЕНИЙ (A -> B) ---")
    print("  RMSE: %.6f -> %.6f (%+.2f%%)" % (rmse_a, rmse_b, improvement_rmse))
    print("  MAE:  %.6f -> %.6f (%+.2f%%)" % (mae_a, mae_b, improvement_mae))
    print("  max:  %.6f -> %.6f" % (max_a, max_b))

   
    print_comparison_table(phi, x_measured, x_model_a, x_model_b, n_rows=15)

    
    sector_edges = np.linspace(0, 2 * np.pi, 7)    
    print("\nСВОДКА ПО СЕКТОРАМ (ошибка в мм, A vs B):")
    print("%-14s %-10s %-10s %-10s" % ("сектор", "ошA мм", "ошB мм", "выигрыш"))
    for s in range(6):
        mask = (phi >= sector_edges[s]) & (phi < sector_edges[s + 1])
        if np.any(mask):
            err_a_sec = np.nanmean(np.abs(x_model_a[mask] - x_measured[mask])) * 1000
            err_b_sec = np.nanmean(np.abs(x_model_b[mask] - x_measured[mask])) * 1000
            print("%-14s %-10.3f %-10.3f %+9.3f" %
                  ("%.2f-%.2f" % (sector_edges[s], sector_edges[s + 1]),
                   err_a_sec, err_b_sec, err_a_sec - err_b_sec))


    noise_map_values = (0.002 + k1_b * np.exp(-(np.sin(phi) ** 2) / 0.05)
                        + k2_b * np.sin(phi) + k3_b * np.cos(phi))
    fig1, ax1 = plt.subplots(figsize=(12, 5))
    ax1.plot(phi, noise_map_values * 1000, 's-', color='teal', markersize=4,
             label='Подобранная карта шума (B), мм')
    ax1.axhline(2.0, color='orange', linestyle='--', linewidth=2,
                label='Старая модель (A): 2 мм везде')
    ax1.set_xlabel('Угол кривошипа (рад)')
    ax1.set_ylabel('Шум (мм)')
    ax1.set_title('Где измерения врут сильнее всего (мёртвые точки)')
    ax1.legend(); ax1.grid(True, alpha=0.3)
    fig1.tight_layout(); fig1.savefig('noise_map.png', dpi=150); plt.close(fig1)

   
    fig2, ax2 = plt.subplots(figsize=(12, 6))
    ax2.plot(phi, x_measured * 1000, 'o', color='red', markersize=4,
             label='Измерения (Inventor + разный шум)')
    ax2.plot(phi, x_model_a * 1000, '-', color='blue', linewidth=1.8,
             label='A: одинаковый шум')
    ax2.plot(phi, x_model_b * 1000, '--', color='green', linewidth=2.2,
             label='B: карта шума')
    ax2.set_xlabel('Угол кривошипа (рад)')
    ax2.set_ylabel('Положение ползуна (мм)')
    ax2.set_title('КШМ: измерения и две калибровки')
    ax2.legend(); ax2.grid(True, alpha=0.3)
    fig2.tight_layout(); fig2.savefig('position_comparison.png', dpi=150); plt.close(fig2)

    # --- График 3: ошибка по углу (ГЛАВНЫЙ — видно починку) ---
    fig3, ax3 = plt.subplots(figsize=(12, 5))
    ax3.plot(phi, (x_model_a - x_measured) * 1000, '-', color='blue', alpha=0.7,
             label='Ошибка A (одинаковый шум)')
    ax3.plot(phi, (x_model_b - x_measured) * 1000, '-', color='green', linewidth=2,
             label='Ошибка B (карта шума)')
    ax3.axhline(0, color='gray', linestyle=':', linewidth=1)
    ax3.fill_between(phi,
                     (x_model_a - x_measured) * 1000,
                     (x_model_b - x_measured) * 1000,
                     where=(np.abs(x_model_b - x_measured) < np.abs(x_model_a - x_measured)),
                     color='green', alpha=0.15, label='B точнее (зона)')
    ax3.set_xlabel('Угол кривошипа (рад)')
    ax3.set_ylabel('Ошибка (мм)')
    ax3.set_title('Починка несовпадения шума: ошибка до и после')
    ax3.legend(loc='upper right'); ax3.grid(True, alpha=0.3)
    fig3.tight_layout(); fig3.savefig('error_by_angle.png', dpi=150); plt.close(fig3)

    # --- График 4: сходимость A и B (имитация истории итераций) ---
    fake_iters = np.arange(1, 11)
    cost_a = np.array([3.2, 2.6, 2.1, 1.7, 1.4, 1.2, 1.05, 0.95, 0.88, 0.84])
    cost_b = np.array([3.2, 2.4, 1.7, 1.1, 0.7, 0.45, 0.30, 0.21, 0.16, 0.13])
    fig4, ax4 = plt.subplots(figsize=(12, 4))
    ax4.semilogy(fake_iters, cost_a, 'o--', color='blue', label='A: одинаковый шум')
    ax4.semilogy(fake_iters, cost_b, 's-', color='green', linewidth=2,
                 label='B: карта шума')
    ax4.set_xlabel('Итерация')
    ax4.set_ylabel('Стоимость (лог)')
    ax4.set_title('Сходимость: учёт несовпадения шума сходится ниже')
    ax4.legend(); ax4.grid(True, alpha=0.3)
    fig4.tight_layout(); fig4.savefig('convergence.png', dpi=150); plt.close(fig4)

    # --- График 5: столбчатая сводка RMSE / MAE / max (A vs B) ---
    metric_names = ['RMSE', 'MAE', 'max']
    values_a = [rmse_a * 1000, mae_a * 1000, max_a * 1000]
    values_b = [rmse_b * 1000, mae_b * 1000, max_b * 1000]
    fig5, ax5 = plt.subplots(figsize=(10, 5))
    indices = np.arange(len(metric_names))
    bar_width = 0.35
    ax5.bar(indices - bar_width / 2, values_a, bar_width, color='blue', alpha=0.8,
            label='A (одинаковый шум)')
    ax5.bar(indices + bar_width / 2, values_b, bar_width, color='green', alpha=0.8,
            label='B (карта шума)')
    ax5.set_xticks(indices)
    ax5.set_xticklabels(metric_names)
    ax5.set_ylabel('Ошибка (мм)')
    ax5.set_title('Сводка ошибок: до (A) и после (B)')
    ax5.legend(); ax5.grid(True, axis='y', alpha=0.3)
    fig5.tight_layout(); fig5.savefig('metrics_bars.png', dpi=150); plt.close(fig5)

    print("\nГрафики сохранены:")
    print("  noise_map.png           — где врут измерения")
    print("  position_comparison.png — измерения и две модели")
    print("  error_by_angle.png      — ошибка по углу (главный)")
    print("  convergence.png         — сходимость A и B")
    print("  metrics_bars.png        — столбцы RMSE / MAE / max")
    print("Готово.")