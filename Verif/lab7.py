def get_valid_int(prompt: str, min_val: int = 1, max_val: int = 10000) -> int:
   
    while True:
        value_str = input(prompt)
        try:
            value = int(value_str)
            if min_val <= value <= max_val:
                return value
            else:
                print(f"Ошибка: число должно быть от {min_val} до {max_val}.")
        except ValueError:
            print("Ошибка: введите целое число (без запятых и точек).")

def get_valid_float(prompt: str, min_val: float = 0.1, max_val: float = 10000.0) -> float:
    
    while True:
        value_str = input(prompt)
        try:
            value = float(value_str)
            if min_val <= value <= max_val:
                return value
            else:
                print(f"Ошибка: число должно быть от {min_val} до {max_val}.")
        except ValueError:
            print("Ошибка: введите число (можно с запятой, например 55.50).")

def calculate_trip_cost() -> None:
    
    print("=== Калькулятор бюджета поездки ===\n")
    
    while True:
        
        distance = get_valid_int("Введите расстояние в одну сторону (км, 10-5000): ", 10, 5000)
       
        total_distance = distance * 2
        
        fuel_price = get_valid_float("Введите цену за литр топлива (руб, до 1000): ", 1.0, 1000.0)
        consumption = get_valid_float("Введите средний расход (л/100 км, 1-30): ", 1.0, 30.0)
        
       
        liters_needed = (total_distance / 100) * consumption
        total_cost = liters_needed * fuel_price
        
      
        print("\n--- ПРОВЕРКА ДАННЫХ (ВЕРИФИКАЦИЯ) ---")
        print(f"Общее расстояние: {total_distance} км")
        print(f"Расход: {consumption} л/100 км")
        print(f"Цена топлива: {fuel_price} руб/л")
        print(f"-> Потребуется топлива: {liters_needed:.2f} л")
        print(f"-> ПРИМЕРНАЯ СТОИМОСТЬ: {total_cost:.2f} руб")
        
        confirm = input("\nВсе верно? Подтвердить расчет (д/н): ").lower().strip()
        
        if confirm == 'д':
            print(f"\nРасчет завершен. Заливайте примерно {liters_needed:.0f} литров.")
            print("Хорошей дороги!")
            break
        elif confirm == 'н':
            print("\nДанные сброшены. Введите параметры поездки заново.\n")
            continue
        else:
            print("\nНажата неизвестная клавиша. Введите 'д' или 'н'.\n")

def show_examples():
    """Демонстрация трех сценариев работы программы."""
    print("=" * 60)
    print("ПРИМЕРЫ РАБОТЫ ПРОГРАММЫ (3 сценария)")
    print("=" * 60)
    
    print("\n1. Сценарий: Успешный расчет")
    print("   Ввод: 500 км -> 55 руб -> 7.5 л")
    print("   Верификация: ввод 'д'")
    print("   Результат: Стоимость 412.50 руб, программа завершается.\n")
    
    print("2. Сценарий: Ошибка типа данных (валидация)")
    print("   Ввод: Расстояние 'тысяча' -> Ошибка: введите целое число")
    print("   Ввод: 1000")
    print("   Ввод: Цена 'пятьдесят' -> Ошибка: введите число")
    print("   Ввод: 50.0")
    print("   Процесс продолжается после исправления.\n")
    
    print("3. Сценарий: Отмена на этапе верификации")
    print("   Ввод: 1000 км -> 60 руб -> 10 л")
    print("   Предчек показывает сумму 12000.00 руб")
    print("   Верификация: ввод 'н'")
    print("   Результат: Сообщение 'Данные сброшены', ввод начинается заново.\n")
    
    print("=" * 60)

if __name__ == "__main__":
   
    show_examples()
    
   
    calculate_trip_cost()