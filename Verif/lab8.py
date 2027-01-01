import re

def validate_nickname(nick: str) -> tuple[bool, str]:

    if not (3 <= len(nick) <= 16):
        return False, "Длина никнейма должна быть от 3 до 16 символов."
    if not nick[0].isalpha():
        return False, "Никнейм должен начинаться с буквы."
    if not re.match(r'^[a-zA-Z0-9_-]+$', nick):
        return False, "Разрешены только латиница, цифры, _ и -."
    return True, ""

def validate_status(status: str) -> tuple[bool, str]:

    stripped = status.strip()
    if len(stripped) == 0:
        return False, "Статус не может состоять только из пробелов."
    if not (5 <= len(stripped) <= 50):
        return False, "Длина статуса должна быть от 5 до 50 символов."
    if re.search(r'!{4,}', status):
        return False, "Не более трех восклицательных знаков подряд."
    return True, ""

def create_profile():

    print("=== Создание нового профиля ===\n")
    
    while True:
        
        while True:
            nickname = input("Введите никнейм: ")
            is_valid, message = validate_nickname(nickname)
            if is_valid:
                break
            print(f"Ошибка в никнейме: {message}")

        while True:
            status = input("Введите персональный статус: ")
            is_valid, message = validate_status(status)
            if is_valid:
                break
            print(f"Ошибка в статусе: {message}")

       
        print("\n--- ПРЕДОСМОТР ПРОФИЛЯ ---")
        print(f"Никнейм: {nickname}")
        print(f"Статус: {status}")
        
        confirm = input("\nПрофиль будет сохранен. Продолжить? (д/н): ").lower().strip()
        
        if confirm == 'д':
            print("\nПрофиль успешно создан!")
            break
        elif confirm == 'н':
            print("\nВвод отменен. Начинаем заново.\n")
            continue
        else:
            print("\nНеверный ввод. Ожидалось 'д' или 'н'. Начинаем заново.\n")

def show_examples():
    """Демонстрация трех сценариев работы программы."""
    print("=" * 50)
    print("ПРИМЕРЫ РАБОТЫ ПРОГРАММЫ (3 сценария)")
    print("=" * 50)
    
    print("\n1. Сценарий: Успешное создание")
    print("   Ввод никнейма: 'Alex_Dev'")
    print("   Ввод статуса: 'Изучаю Python на Windows'")
    print("   Подтверждение: 'д'")
    print("   Результат: Профиль создан.\n")
    
    print("2. Сценарий: Ошибки валидации")
    print("   Ввод никнейма: '9start' -> Ошибка: должен начинаться с буквы")
    print("   Ввод никнейма: 'A' -> Ошибка: длина от 3 до 16")
    print("   Ввод никнейма: 'Good_User'")
    print("   Ввод статуса: '!!!' -> Ошибка: длина от 5 символов")
    print("   Ввод статуса: 'Wow!!!!Really' -> Ошибка: более 3 восклицаний")
    print("   Ввод статуса: 'Готов к работе'")
    print("   Результат: Данные приняты после исправлений.\n")
    
    print("3. Сценарий: Отмена верификации")
    print("   Ввод никнейма: 'TestUser'")
    print("   Ввод статуса: 'Пример рабочего статуса'")
    print("   Предпросмотр показывает данные")
    print("   Подтверждение: 'н'")
    print("   Результат: Сообщение 'Начинаем заново', поля очищаются.\n")
    
    print("=" * 50)

if __name__ == "__main__":
   
    show_examples()
    
   
    create_profile()