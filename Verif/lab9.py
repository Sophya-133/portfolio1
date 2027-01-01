def validate_time(time_str: str) -> tuple[bool, str]:
    """
    Валидация времени в формате ЧЧ:ММ.
    Проверяет формат через split и диапазоны чисел.
    
    Примеры:
    >>> validate_time("07:30")
    (True, "")
    >>> validate_time("7:30")
    (False, "Неверный формат. Используйте ЧЧ:ММ (например, 07:05).")
    >>> validate_time("24:00")
    (False, "Часы должны быть в диапазоне от 00 до 23.")
    >>> validate_time("12:60")
    (False, "Минуты должны быть в диапазоне от 00 до 59.")
    >>> validate_time("ab:cd")
    (False, "Неверный формат. Используйте цифры.")
    """
    
    parts = time_str.split(":")
    if len(parts) != 2:
        return False, "Неверный формат. Используйте ЧЧ:ММ (например, 07:05)."
    
    hours_str, minutes_str = parts
    

    if len(hours_str) != 2 or len(minutes_str) != 2 or not hours_str.isdigit() or not minutes_str.isdigit():
        return False, "Неверный формат. Используйте ЧЧ:ММ (например, 07:05)."
    
    hours = int(hours_str)
    minutes = int(minutes_str)
 
    if not (0 <= hours <= 23):
        return False, "Часы должны быть в диапазоне от 00 до 23."
    if not (0 <= minutes <= 59):
        return False, "Минуты должны быть в диапазоне от 00 до 59."
        
    return True, ""

def set_alarm():
    """Основной цикл настройки будильника с верификацией."""
    print("=== Настройка будильника ===\n")
    print("Введите время в 24-часовом формате (ЧЧ:ММ).\n")
    
    while True:
   
        while True:
            alarm_time = input("На какое время поставить будильник? ")
            is_valid, message = validate_time(alarm_time)
            if is_valid:
                break
            print(f"Ошибка: {message}")
        
        confirm = input(f"\nБудильник установлен на {alarm_time}. Подтвердить? (д/н): ").lower().strip()
        
        if confirm == 'д':
            print(f"\nБудильник на {alarm_time} успешно активирован!")
            print("Приятных снов и доброго утра!")
            break
        elif confirm == 'н':
            print("\nУстановка отменена. Введите новое время.\n")
            continue
        else:
            print("\nНажата неизвестная клавиша. Введите 'д' или 'н'.\n")

def show_examples():
    """Демонстрация трех сценариев работы программы."""
    print("=" * 50)
    print("ПРИМЕРЫ РАБОТЫ ПРОГРАММЫ (3 сценария)")
    print("=" * 50)
    
    print("\n1. Сценарий: Успешная установка")
    print("   Ввод: 07:30")
    print("   Верификация: 'д'")
    print("   Результат: Будильник активирован на 07:30.\n")
    
    print("2. Сценарий: Ошибки формата и диапазона")
    print("   Ввод: '7:30' -> Ошибка: Неверный формат. Используйте ЧЧ:ММ.")
    print("   Ввод: '24:00' -> Ошибка: Часы должны быть в диапазоне от 00 до 23.")
    print("   Ввод: '12:60' -> Ошибка: Минуты должны быть в диапазоне от 00 до 59.")
    print("   Ввод: '18:45' -> Принято.")
    print("   Верификация: 'д'")
    print("   Результат: Будильник активирован.\n")
    
    print("3. Сценарий: Отмена верификации")
    print("   Ввод: 22:00")
    print("   Верификация: 'н'")
    print("   Результат: Установка отменена, запрос времени повторяется.\n")
    
    print("=" * 50)

if __name__ == "__main__":
   
    show_examples()
    
  
    set_alarm()