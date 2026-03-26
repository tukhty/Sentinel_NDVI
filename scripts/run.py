# Создаем файл run.py
@'
#!/usr/bin/env python3
"""
Power Places Project - Главный запускальщик
"""
import os
import sys
from pathlib import Path

def main():
    print("="*60)
    print("🚀 Power Places Recommender System")
    print("="*60)
    print(f"Python: {sys.version}")
    print(f"Project: {Path.cwd()}")
    print("="*60)
    
    # Проверяем наличие .env файла
    env_file = Path(".env")
    if not env_file.exists():
        print("\n⚠️  Внимание: Файл .env не найден!")
        print("   Скопируйте .env.example в .env и заполните credentials")
        return
    
    print("\n📋 Доступные команды:")
    print("   python scripts/sentinel2_download.py  - Загрузка Sentinel-2")
    print("   python scripts/swarm_download.py      - Загрузка Swarm")
    print("   jupyter notebook                      - Запуск Jupyter")
    print("   python scripts/train_model.py         - Обучение модели")
    
if __name__ == "__main__":
    main()
'@ | Out-File -FilePath run.py -Encoding utf8