# smart_home_generator.py

# Весь код фронтенда (HTML, CSS, JS) в одной переменной
app_code = """<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <title>ИИ-ассистент "Умного дома" (Офлайн)</title>
    <style>
        :root {
            --bg-dark: #0f172a;
            --bg-panel: #1e293b;
            --bg-card: #334155;
            --text-light: #f1f5f9;
            --text-muted: #94a3b8;
            --accent-cyan: #06b6d4;
            --accent-green: #22c55e;
            --accent-red: #ef4444;
            --radius: 16px;
            --transition: 0.3s;
        }

        * { box-sizing: border-box; margin: 0; padding: 0; }
        body { 
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif; 
            background: linear-gradient(135deg, var(--bg-dark) 0%, #1a202c 100%); 
            color: var(--text-light); 
            min-height: 100vh; 
            display: flex; 
            align-items: center; 
            justify-content: center;
            padding: 20px;
        }

        .terminal {
            width: 100%;
            max-width: 600px;
            background: var(--bg-panel);
            border-radius: var(--radius);
            box-shadow: 0 10px 30px rgba(0,0,0,0.4);
            overflow: hidden;
            display: flex;
            flex-direction: column;
            height: 70vh;
        }

        /* ШАПКА */
        .header {
            background: var(--bg-card);
            padding: 15px 20px;
            display: flex;
            align-items: center;
            gap: 12px;
            border-bottom: 1px solid #334155;
        }
        .logo-dot {
            width: 12px; height: 12px; border-radius: 50%;
        }
        .dot-green { background: var(--accent-green); box-shadow: 0 0 8px var(--accent-green); }
        .dot-blue { background: var(--accent-cyan); box-shadow: 0 0 8px var(--accent-cyan); }
        .header h2 { font-size: 1.1rem; margin: 0; flex-grow: 1; text-align: center; }

        /* ЭКРАН */
        .screen {
            flex-grow: 1;
            padding: 20px;
            display: flex;
            flex-direction: column;
            gap: 15px;
            overflow-y: auto;
            position: relative;
        }

        .log-entry {
            display: flex;
            align-items: flex-start;
            gap: 10px;
            animation: fadeIn 0.4s ease-in;
        }
        .avatar {
            width: 32px; height: 32px; border-radius: 50%; 
            background: var(--accent-cyan); display: flex; align-items: center; justify-content: center;
            font-weight: bold; color: var(--bg-dark); flex-shrink: 0;
        }
        .user-avatar { background: var(--accent-green); }
        .bubble {
            background: var(--bg-card);
            padding: 12px 16px;
            border-radius: 12px;
            max-width: 80%;
            line-height: 1.5;
            border: 1px solid #4b5563;
        }
        .bubble.user { 
            background: #4b5563; 
            margin-left: auto; 
            border-color: #6b7280;
        }
        .timestamp { 
            color: var(--text-muted); 
            font-size: 0.75rem; 
            margin-left: 5px; 
            align-self: flex-end; 
        }

        /* ИНПУТ */
        .input-area {
            padding: 20px;
            border-top: 1px solid #334155;
            background: var(--bg-card);
            display: flex;
            gap: 10px;
        }
        .input-area input {
            flex: 1;
            background: var(--bg-dark);
            border: 1px solid #334155;
            color: var(--text-light);
            padding: 12px 16px;
            border-radius: 10px;
            font-size: 1rem;
            outline: none;
        }
        .input-area input:focus { border-color: var(--accent-cyan); }
        .input-area button {
            background: var(--accent-cyan);
            color: white;
            border: none;
            padding: 0 20px;
            border-radius: 10px;
            cursor: pointer;
            font-weight: 600;
            transition: background 0.2s;
        }
        .input-area button:hover { background: #0891a5; }

        /* АНИМАЦИИ */
        @keyframes fadeIn { from { opacity: 0; transform: translateY(10px);} to { opacity: 1; transform: translateY(0);} }
        .pulse { animation: pulse 1.5s infinite; }
        @keyframes pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.4; } }

        .status-indicator {
            position: absolute;
            top: 15px;
            right: 15px;
            width: 10px; height: 10px; border-radius: 50%;
            background: var(--accent-green); box-shadow: 0 0 10px var(--accent-green);
            display: none;
        }
        .status-indicator.thinking { background: var(--accent-cyan); animation: pulse 1.5s infinite; }
    </style>
</head>
<body>

<div class="terminal">
    <div class="header">
        <div class="logo-dot dot-green"></div>
        <div class="logo-dot dot-blue"></div>
        <h2>Домовой AI v2.4 | ОФЛАЙН-РЕЖИМ</h2>
    </div>
    <div class="screen" id="chat-screen">
        <div class="status-indicator" id="status-light"></div>
        <div class="log-entry">
            <div class="avatar">AI</div>
            <div class="bubble">
                Система «Умный дом» активирована. Оболочка загружена. Я вас слышу.
            </div>
        </div>
    </div>
    <div class="input-area">
        <input type="text" id="user-input" placeholder="Скажите: 'Включи свет в гостиной' или 'Какая температура?'">
        <button id="send-btn">Отправить</button>
    </div>
</div>

<script>
    const screen = document.getElementById('chat-screen');
    const input = document.getElementById('user-input');
    const btn = document.getElementById('send-btn');
    const status = document.getElementById('status-light');

    // База знаний нашего "ИИ" (офлайн)
    const KNOWLEDGE_BASE = {
        "свет": {
            "включи свет в гостиной": "Включаю освещение в гостиной. Яркость 80%.",
            "выключи свет": "Свет погашен во всем доме.",
            "статус света": "В гостиной — включен, в спальне — выключен, на кухне — включен."
        },
        "температура": {
            "какая температура": "Датчики показывают: в доме +22°C, на улице -5°C.",
            "сделай теплее": "Увеличил мощность отопления. Целевая температура: +24°C."
        },
        "безопасность": {
            "статус охраны": "Дом под охраной. Все датчики движения в норме.",
            "включи охрану": "Система охраны активирована. Включены лазерные барьеры."
        },
        "медиа": {
            "включи музыку": "Запускаю плейлист 'Спокойный вечер' через встроенные колонки.",
            "громкость выше": "Громкость увеличена до 75%."
        }
    };

    function addLog(sender, text, isUser = false) {
        const time = new Date().toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'});
        
        const entry = document.createElement('div');
        entry.className = 'log-entry';
        
        if (!isUser) {
            entry.innerHTML = `
                <div class="avatar">AI</div>
                <div class="bubble">${text}</div>
            `;
        } else {
            entry.innerHTML = `
                <div class="bubble user">${text}</div>
                <div class="avatar user-avatar">U</div>
            `;
        }
        
        const ts = document.createElement('span');
        ts.className = 'timestamp';
        ts.textContent = time;
        entry.appendChild(ts);

        screen.appendChild(entry);
        screen.scrollTop = screen.scrollHeight;
    }

    function processCommand(cmd) {
        cmd = cmd.toLowerCase().trim();
        if (cmd.length === 0) return;

        addLog('user', cmd, true);
        
        // Имитируем "размышление" ИИ
        status.classList.add('thinking');
        status.style.display = 'block';

        setTimeout(() => {
            status.classList.remove('thinking');
            
            let response = "Команда не распознана. Доступные модули: свет, температура, охрана, медиа.";
            
            // Поиск по базе знаний (наша "нейросеть")
            for (const category in KNOWLEDGE_BASE) {
                for (const key in KNOWLEDGE_BASE[category]) {
                    if (cmd.includes(key)) {
                        response = KNOWLEDGE_BASE[category][key];
                        break;
                    }
                }
                if (response !== "Команда не распознана. Доступные модули: свет, температура, охрана, медиа.") break;
            }

            addLog('ai', response);
            status.style.display = 'none';
        }, 1000 + Math.random() * 1000); // Задержка от 1 до 2 секунд
    }

    btn.addEventListener('click', () => processCommand(input.value));
    
    input.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') {
            processCommand(input.value);
        }
    });

    // Автозапуск приветствия
    setTimeout(() => {
        addLog('ai', 'Системы климат-контроля и безопасности работают в штатном режиме. Хорошего вечера.');
    }, 1500);
</script>

</body>
</html>
"""

def build_app():
    """Генерирует файл index.html"""
    try:
        with open("index.html", "w", encoding="utf-8") as f:
            f.write(app_code)
        print("Файл 'index.html' успешно создан!")
        print("Тема: ИИ-ассистент умного дома (полностью офлайн).")
        print("Откройте файл в браузере и попробуйте команды: 'включи свет', 'какая температура', 'статус охраны'.")
    except Exception as e:
        print(f"Ошибка при записи файла: {e}")

if __name__ == "__main__":
    build_app()