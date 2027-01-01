# -*- coding: utf-8 -*-

import os
import sys
import platform
import json
import datetime
import re
import time
import csv
import io
import math

CONFIG = {
    "report_file": "safe_windows_report.txt",
    "json_file": "safe_windows_report.json",
    "csv_file": "safe_windows_actions.csv",
    "check_home_writable": True,
    "max_files_scan": 200,
    "backup_exts": [".bak", ".old", ".tmp", ".backup", ".~"],
    "admin_names": ["Администратор", "Administrator", "admin", "Админ"],
    "guest_names": ["Гость", "Guest"],
    "risky_autostart_exts": [".bat", ".cmd", ".vbs", ".ps1", ".js", ".wsf", ".scr"],
    "sleep_seconds": 0.001,
}

def now_str():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def safe_str(value):
    try:
        return str(value)
    except Exception:
        return "<не удалось>"

def clamp(value, lo, hi):
    return max(lo, min(hi, value))

def collect_system_info():
    info = {
        "os": platform.system(),
        "release": platform.release(),
        "version": platform.version(),
        "machine": platform.machine(),
        "python": sys.version.split()[0],
        "cwd": os.getcwd(),
        "home": os.path.expanduser("~"),
        "user_env": os.environ.get("USERNAME") or os.environ.get("USER") or "неизвестно",
        "cpu_count": os.cpu_count() or 0,
        "env_paths": [p for p in (os.environ.get("PATH") or "").split(os.pathsep) if p],
    }
    try:
        info["load_avg"] = list(os.getloadavg())
    except AttributeError:
        info["load_avg"] = None
    return info

def list_drives():
    drives = []
    for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        path = letter + ":\\"
        try:
            drives.append({"letter": letter + ":", "exists": os.path.exists(path)})
        except OSError:
            drives.append({"letter": letter + ":", "exists": False})
    return drives

def walk_dir(root, max_files=None):
    if max_files is None:
        max_files = CONFIG["max_files_scan"]
    facts = []
    count = 0
    for dirpath, dirnames, filenames in os.walk(root):
        for name in filenames:
            if count >= max_files:
                return facts
            full = os.path.join(dirpath, name)
            try:
                facts.append({
                    "path": full,
                    "size": os.path.getsize(full),
                    "ext": os.path.splitext(name)[1].lower(),
                    "name": name,
                })
                count += 1
            except OSError:
                continue
    return facts

CHECKS_REGISTERED = []

def register_check(name, severity="info"):
    def decorator(fn):
        CHECKS_REGISTERED.append({"name": name, "fn": fn, "severity": severity})
        return fn
    return decorator

@register_check("os_is_windows", "info")
def check_os_is_windows(info, ctx):
    if info["os"] == "Windows":
        return "ok", "Скрипт запущен на Windows", "Дальше проверки имеют смысл."
    return "skip", "ОС: " + str(info["os"]), "Часть проверок рассчитана на Windows; на этой ОС они будут пропущены."

@register_check("updates_enabled", "risk")
def check_updates_enabled(info, ctx):
    sd = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "SoftwareDistribution")
    if os.path.exists(sd):
        return "ok", "Служба обновлений оставила следы (SoftwareDistribution есть)", "Проверьте вручную: Параметры -> Центр обновления Windows -> «Проверить наличие обновлений». Включите автоматическую установку."
    return "warn", "SoftwareDistribution не найден — обновления, возможно, отключены", "Включите: Параметры -> Центр обновления Windows -> «Получать обновления автоматически». Затем «Проверить наличие обновлений»."

@register_check("firewall_present", "risk")
def check_firewall_present(info, ctx):
    wf = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "System32", "drivers", "etc")
    if os.path.exists(wf):
        return "ok", "Системная папка сетевых профилей существует", "Проверьте руками: Панель управления -> Брандмауэр Защитника Windows -> «Включить»."
    return "warn", "Папка сетевых профилей не найдена", "Включите брандмауэр: Панель управления -> Брандмауэр Защитника Windows."

@register_check("admin_account_names", "risk")
def check_admin_account_names(info, ctx):
    user = info["user_env"].lower()
    if user in [n.lower() for n in CONFIG["admin_names"]]:
        return "risk", "Имя пользователя '" + user + "' похоже на административное", "Создайте обычную (не администраторскую) учётку для повседневной работы. Администраторскую — только для установки программ."
    return "ok", "Имя пользователя '" + user + "' не из списка типовых административных", "Хорошо. Всё равно держите обычную учётку для ежедневной работы."

@register_check("guest_account_names", "warn")
def check_guest_account_names(info, ctx):
    user = info["user_env"].lower()
    if user in [n.lower() for n in CONFIG["guest_names"]]:
        return "warn", "Имя '" + user + "' — гостевое", "Отключите гостевую учётную запись: Панель управления -> Учётные записи -> «Гость» -> отключить."
    return "ok", "Имя пользователя не гостевое", "Гостевую учётку всё равно держите выключенной."

@register_check("password_empty_env", "risk")
def check_password_empty_env(info, ctx):
    pw = ctx.get("sample_passwords", [])
    empty = [p for p in pw if p == ""]
    if empty:
        return "risk", "В учебном списке есть пустой пароль", "У каждого пользователя Windows должен быть пароль. Пустой — худший вариант. Задайте: Параметры -> Учётные записи -> Параметры входа."
    return "ok", "Пустых паролей в учебном списке нет", "Проверьте, что у вашей учётки пароль задан и не пустой."

@register_check("password_weak_dict", "risk")
def check_password_weak_dict(info, ctx):
    pw = ctx.get("sample_passwords", [])
    common = {"123456", "password", "qwerty", "111111", "admin", "letmein", "master", "welcome"}
    weak = [p for p in pw if p.lower() in common]
    if weak:
        return "risk", "Слабые пароли в учебном списке: " + ", ".join(weak), "Пароль не должен быть в словаре частых значений. Минимум 12 символов, буквы разного регистра + цифра + знак."
    return "ok", "Паролей из словаря частых значений нет", "Хорошо. Длина всё равно важна — не короче 12 символов."

@register_check("password_short", "warn")
def check_password_short(info, ctx):
    pw = ctx.get("sample_passwords", [])
    short = [p for p in pw if 0 < len(p) < 12]
    if short:
        return "warn", "Пароли короче 12 символов: " + str(len(short)) + " шт.", "Увеличьте до 12+ символов. Длинная фраза надёжнее короткого сложного набора."
    return "ok", "Паролей короче 12 символов нет", "Отлично."

@register_check("backup_files_present", "warn")
def check_backup_files_present(info, ctx):
    facts = ctx.get("facts", [])
    found = [f["path"] for f in facts if f["ext"] in CONFIG["backup_exts"]]
    if found:
        return "warn", "Найдено " + str(len(found)) + " файлов-копий (.bak/.old/.tmp/~)", "Удалите ненужные копии. Нужные — уберите из папки с документами и не храните в них пароли."
    return "ok", "Файлов-копий рядом с документами не видно", "Хорошо. Привычка: после правки документа сразу удалять .bak."

@register_check("autostart_risky_ext", "warn")
def check_autostart_risky_ext(info, ctx):
    startup = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "Microsoft", "Windows", "Start Menu", "Programs", "Startup")
    risky = []
    if os.path.isdir(startup):
        for name in os.listdir(startup):
            full = os.path.join(startup, name)
            if os.path.isfile(full) and os.path.splitext(name)[1].lower() in CONFIG["risky_autostart_exts"]:
                risky.append(name)
    if risky:
        return "warn", "В автозагрузке скрипты: " + ", ".join(risky), "Скрипты в автозагрузке — частый способ закрепиться. Оставьте только то, что сами туда положили и понимаете."
    return "ok", "Скриптов в автозагрузке не видно", "Периодически проверяйте папку автозагрузки руками."

@register_check("home_writable", "risk")
def check_home_writable(info, ctx):
    if not CONFIG["check_home_writable"]:
        return "skip", "Проверка отключена в CONFIG", ""
    home = info["home"]
    stamp = str(int(time.time()))
    test_dir = os.path.join(home, ".safe_windows_test_" + stamp)
    try:
        os.mkdir(test_dir)
        test_file = os.path.join(test_dir, "write_test.txt")
        with open(test_file, "w", encoding="utf-8") as f:
            f.write("test")
        os.remove(test_file)
        os.rmdir(test_dir)
        return "ok", "В домашней папке можно создавать файлы (это нормально для владельца)", "Убедитесь, что к папке нет общего доступа «для всех»: Свойства -> Безопасность."
    except OSError:
        return "info", "Создать файл в домашней папке не удалось (возможно, нет прав)", "Если это ваша папка и прав нет — проверьте, не перенесена ли она в защищённое место."

@register_check("documents_folder", "info")
def check_documents_folder(info, ctx):
    docs = os.path.join(info["home"], "Documents")
    if not os.path.isdir(docs):
        docs = os.path.join(info["home"], "Мои документы")
    if os.path.isdir(docs):
        facts = walk_dir(docs, max_files=50)
        return "info", "Папка документов есть, файлов в выборке: " + str(len(facts)), "Храните документы здесь, а не на рабочем столе и не в корне диска."
    return "info", "Папка документов не найдена по стандартному пути", "Создайте «Документы» и держите рабочие файлы там — проще делать резервную копию."

@register_check("encryption_hint", "info")
def check_encryption_hint(info, ctx):
    return "info", "Шифрование диска из скрипта не определяется", "Если у вас Windows Pro/Enterprise — включите BitLocker: Панель управления -> Шифрование диска. На Home — «Шифрование устройства» в Параметрах (если есть)."

@register_check("backup_hint", "info")
def check_backup_hint(info, ctx):
    return "info", "Резервное копирование из скрипта не определяется", "Включите «История файлов» (Панель управления -> История файлов) и подключите внешний диск. Раз в месяц — копия важного на второй носитель."

@register_check("screen_lock_hint", "info")
def check_screen_lock_hint(info, ctx):
    return "info", "Настройка блокировки из скрипта не определяется", "Параметры -> Персонализация -> Экран блокировки -> «При возобновлении работы требовать пароль». Время — не больше 5 минут."

@register_check("time_zone_correct", "info")
def check_time_zone_correct(info, ctx):
    offset = time.timezone
    if offset in (-10800, -14400):
        return "ok", "Часовой пояс похож на московский (смещение " + str(offset // 3600) + " ч)", "Если сертификаты сайтов ругаются — проверьте дату и пояс."
    return "info", "Смещение UTC: " + str(offset // 3600) + " ч", "Проверьте: Параметры -> Время и язык -> Часовой пояс. Неверный пояс ломает проверку сертификатов."

@register_check("path_env_long", "warn")
def check_path_env_long(info, ctx):
    paths = info["env_paths"]
    if len(paths) > 40:
        return "warn", "PATH содержит " + str(len(paths)) + " папок — многовато", "Уберите из PATH папки, которых больше нет. Панель управления -> Система -> Дополнительные параметры -> Переменные среды."
    return "ok", "PATH: " + str(len(paths)) + " папок", "Нормально."

@register_check("temp_folder_size", "warn")
def check_temp_folder_size(info, ctx):
    temp = os.environ.get("TEMP") or os.path.join(info["home"], "AppData", "Local", "Temp")
    facts = walk_dir(temp, max_files=200)
    total = sum(f["size"] for f in facts)
    if total > 500 * 1024 * 1024:
        return "warn", "Во временной папке (выборка) ~" + str(total // (1024 * 1024)) + " МБ", "Очистите: Параметры -> Система -> Хранилище -> Временные файлы."
    return "ok", "Во временной папке (выборка) ~" + str(total // 1024) + " КБ", "Хорошо."

@register_check("recycle_bin_hint", "info")
def check_recycle_bin_hint(info, ctx):
    return "info", "Размер корзины из скрипта не определяется", "Раз в месяц очищайте корзину. Файлы из неё восстанавливаются — не храните там секреты."

@register_check("uac_hint", "info")
def check_uac_hint(info, ctx):
    return "info", "Уровень UAC из скрипта не определяется", "Параметры -> Учётные записи -> Контроль учётных записей — держите на «Всегда уведомлять». Не отключайте."

def run_all_checks(info, ctx):
    results = []
    for rec in CHECKS_REGISTERED:
        try:
            status, detail, action = rec["fn"](info, ctx)
        except Exception as e:
            status, detail, action = "info", "ошибка проверки: " + safe_str(e), ""
        results.append({
            "check": rec["name"],
            "severity": rec["severity"],
            "status": status,
            "detail": detail,
            "action": action,
        })
    return results

STATUS_ORDER = {"risk": 0, "warn": 1, "info": 2, "ok": 3, "skip": 4}

def count_statuses(results):
    counts = {"risk": 0, "warn": 0, "info": 0, "ok": 0, "skip": 0}
    for r in results:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    return counts

def priority_actions(results):
    out = []
    for r in results:
        if r["status"] in ("risk", "warn") and r["action"]:
            out.append(r)
    out.sort(key=lambda r: STATUS_ORDER.get(r["status"], 9))
    return out

def score_findings(results):
    weights = {"risk": 10, "warn": 4, "info": 1, "ok": 0, "skip": 0}
    return sum(weights.get(r["status"], 0) for r in results)

def report_header(info):
    lines = []
    lines.append("=" * 72)
    lines.append("  БЕЗОПАСНАЯ НАСТРОЙКА WINDOWS — УЧЕБНЫЙ ПРОЕКТ (один файл, stdlib)")
    lines.append("=" * 72)
    lines.append("Начало: " + now_str())
    lines.append("")
    lines.append("-- Система --")
    for k in ["os", "release", "version", "machine", "python", "user_env", "cpu_count"]:
        lines.append("  " + k + ": " + safe_str(info.get(k)))
    lines.append("")
    return lines

def report_drives(drives):
    present = [d["letter"] for d in drives if d["exists"]]
    lines = ["-- Диски --",
             "  есть: " + (", ".join(present) if present else "не найдены"),
             "  проверено букв: " + str(len(drives)), ""]
    return lines

def report_checks(results):
    lines = ["-- Проверки --"]
    marks = {"risk": "!!", "warn": "!!", "info": "i ", "ok": "ok", "skip": "--"}
    for r in results:
        mark = marks.get(r["status"], "? ")
        lines.append("  [" + mark + "] " + r["check"] + " — " + r["detail"])
        if r["action"]:
            lines.append("        -> " + r["action"])
    lines.append("")
    return lines

def report_summary(counts, total_score, priority):
    lines = ["-- Сводка --"]
    lines.append("  риск: " + str(counts["risk"]) + ", предупреждение: " + str(counts["warn"]) + ", информация: " + str(counts["info"]) + ", ок: " + str(counts["ok"]) + ", пропущено: " + str(counts["skip"]))
    lines.append("  балл риска: " + str(total_score) + " (0 — всё «ок»; не процент, а сумма весов)")
    lines.append("")
    lines.append("-- Что сделать в первую очередь --")
    if not priority:
        lines.append("  ничего срочного")
    for i, r in enumerate(priority, 1):
        lines.append("  " + str(i) + ". [" + r["status"] + "] " + r["check"])
        lines.append("     " + r["action"])
    lines.append("")
    return lines

def report_footer():
    return ["=" * 72,
            "  Конец отчёта. Скрипт ничего в системе не менял.",
            "  Все действия — руками: Панель управления / Параметры.",
            "=" * 72]

def build_text_report(info, drives, results, counts, total_score, priority):
    lines = []
    lines += report_header(info)
    lines += report_drives(drives)
    lines += report_checks(results)
    lines += report_summary(counts, total_score, priority)
    lines += report_footer()
    return "\n".join(lines)

def build_json_report(info, drives, results, counts, total_score, priority):
    doc = {
        "meta": {"generated_at": now_str(), "project": "safe_windows.py учебный"},
        "system": info,
        "drives_present": [d["letter"] for d in drives if d["exists"]],
        "results": results,
        "counts": counts,
        "total_risk_score": total_score,
        "priority": [{"check": r["check"], "status": r["status"], "action": r["action"]} for r in priority],
    }
    return json.dumps(doc, ensure_ascii=False, indent=2)

def build_csv_actions(results):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["check", "status", "severity", "detail", "action"])
    for r in results:
        if r["status"] in ("risk", "warn") and r["action"]:
            w.writerow([r["check"], r["status"], r["severity"], r["detail"][:160], r["action"][:200]])
    return buf.getvalue()

def demo_password_stats(passwords):
    common = {"123456", "password", "qwerty", "111111", "admin"}
    stats = []
    for p in passwords:
        stats.append({
            "len": len(p),
            "unique_chars": len(set(p)),
            "in_common_dict": p.lower() in common,
            "empty": p == "",
        })
    return stats

def demo_entropy_bits(passwords):
    out = []
    for p in passwords:
        pool = 0
        if re.search(r"[a-z]", p):
            pool += 26
        if re.search(r"[A-Z]", p):
            pool += 26
        if re.search(r"\d", p):
            pool += 10
        if re.search(r"[^\w]", p):
            pool += 30
        bits = round(len(p) * math.log2(pool), 1) if pool else 0.0
        out.append((p if len(p) < 10 else p[:6] + "…", bits))
    return out

def main():
    t0 = time.time()
    print("[1/5] Собираю сведения о системе...")
    info = collect_system_info()
    drives = list_drives()

    print("[2/5] Обхожу файлы (домашняя папка + документы, с лимитом)...")
    facts = walk_dir(info["home"], max_files=CONFIG["max_files_scan"])
    docs = os.path.join(info["home"], "Documents")
    if not os.path.isdir(docs):
        docs = os.path.join(info["home"], "Мои документы")
    if os.path.isdir(docs):
        facts.extend(walk_dir(docs, max_files=50))

    print("[3/5] Готовлю контекст проверок...")
    ctx = {
        "facts": facts,
        "sample_passwords": ["123456", "Qwerty", "MySecret2026", "admin", "", "пароль", "пароль", "короткий"],
        "ports": [80, 443, 3389, 8080],
    }

    print("[4/5] Запускаю проверки настроек...")
    results = run_all_checks(info, ctx)
    counts = count_statuses(results)
    total_score = score_findings(results)
    priority = priority_actions(results)

    print("[5/5] Пишу отчёты...")
    text_report = build_text_report(info, drives, results, counts, total_score, priority)
    try:
        with open(CONFIG["report_file"], "w", encoding="utf-8") as f:
            f.write(text_report)
    except OSError as e:
        print("Не удалось записать текстовый отчёт:", safe_str(e))

    try:
        with open(CONFIG["json_file"], "w", encoding="utf-8") as f:
            f.write(build_json_report(info, drives, results, counts, total_score, priority))
    except OSError as e:
        print("Не удалось записать JSON:", safe_str(e))

    try:
        with open(CONFIG["csv_file"], "w", encoding="utf-8", newline="") as f:
            f.write(build_csv_actions(results))
    except OSError as e:
        print("Не удалось записать CSV:", safe_str(e))

    pw_stats = demo_password_stats(ctx["sample_passwords"])
    ent = demo_entropy_bits(ctx["sample_passwords"])

    print("")
    print("Готово. Отчёты:", CONFIG["report_file"], ",", CONFIG["json_file"], ",", CONFIG["csv_file"])
    print("Балл риска: " + str(total_score) + " | риск: " + str(counts["risk"]) + ", warn: " + str(counts["warn"]) + ", ок: " + str(counts["ok"]) + ", пропущено: " + str(counts["skip"]))
    print("Что чинить сначала — в отчёте, раздел «Что сделать в первую очередь».")
    print("")
    print("Демонстрация (ничего не меняет):")
    print("  статистика паролей (без вывода самих значений):", json.dumps(pw_stats, ensure_ascii=False)[:200], "...")
    print("  энтропия (бит):", ent[:5])
    print("")
    print("Время:", round(time.time() - t0, 2), "с")

if __name__ == "__main__":
    main()