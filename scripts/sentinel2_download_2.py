# scripts/sentinel2_download.py
#!/usr/bin/env python3
"""
Скачивание данных Sentinel-2 для вычисления NDVI
Версия с улучшенной обработкой путей для Windows
"""

import os
import sys
import subprocess
import pkg_resources
from pathlib import Path

def setup_windows_environment():
    """Настройка окружения для Windows"""
    if sys.platform == 'win32':
        # Добавляем пути Anaconda в sys.path если нужно
        anaconda_paths = [
            r'C:\Anaconda3',
            r'C:\Anaconda3\Lib\site-packages',
            r'C:\Anaconda3\Scripts',
        ]
        for path in anaconda_paths:
            if path not in sys.path and os.path.exists(path):
                sys.path.append(path)

def ensure_dependencies():
    """Проверка и установка зависимостей"""
    required = {'sentinelsat', 'geopandas', 'shapely', 'pandas', 'numpy', 'tqdm'}
    installed = {pkg.key for pkg in pkg_resources.working_set}
    missing = required - installed
    
    if missing:
        print(f"📦 Установка отсутствующих пакетов: {missing}")
        python_exe = sys.executable
        for package in missing:
            try:
                subprocess.check_call([python_exe, "-m", "pip", "install", package])
                print(f"  ✅ {package} установлен")
            except subprocess.CalledProcessError as e:
                print(f"  ❌ Ошибка установки {package}: {e}")
                return False
    return True

# Настройка окружения
setup_windows_environment()

# Проверка зависимостей
if not ensure_dependencies():
    print("❌ Не удалось установить все зависимости")
    sys.exit(1)

# Импорты
try:
    from sentinelsat import SentinelAPI
    from datetime import datetime, timedelta
    import geopandas as gpd
    from shapely.geometry import box
    import getpass
    import pandas as pd
    import numpy as np
    from tqdm import tqdm
    
    print("✅ Все библиотеки успешно загружены")
    
except ImportError as e:
    print(f"❌ Ошибка импорта: {e}")
    print("\nПопробуйте установить вручную:")
    print(f'"{sys.executable}" -m pip install sentinelsat geopandas pandas numpy shapely tqdm')
    sys.exit(1)

def download_sentinel2_for_ndvi(username, password, output_dir="data/raw/sentinel2"):
    """
    Скачивание Sentinel-2 данных для расчета NDVI по местам силы
    """
    # Правильный эндпоинт для Sentinel данных
    api_url = 'https://catalogue.dataspace.copernicus.eu/odata/v1/'
    
    # Создаем директорию для данных
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    print(f"📁 Данные будут сохранены в: {output_path.absolute()}")
    
    # Инициализация API
    try:
        api = SentinelAPI(
            username, 
            password, 
            api_url,
            show_progressbars=True
        )
        print("✅ Подключение к Copernicus API успешно")
    except Exception as e:
        print(f"❌ Ошибка подключения к API: {e}")
        return
    
    # Координаты известных "мест силы" для теста
    power_places = [
        {"name": "Arkaim", "lat": 52.65, "lon": 59.57, "bbox": 0.1},  # Россия
        {"name": "Belukha", "lat": 49.81, "lon": 86.59, "bbox": 0.2},  # Алтай
        {"name": "Stonehenge", "lat": 51.18, "lon": -1.83, "bbox": 0.05},  # Англия
    ]
    
    # Период поиска: последние 3 месяца
    end_date = datetime.now()
    start_date = end_date - timedelta(days=90)
    
    print(f"\n🔍 Период поиска: {start_date.date()} - {end_date.date()}")
    
    for place in tqdm(power_places, desc="Обработка мест силы"):
        print(f"\n📍 {place['name']}...")
        
        # Создаем bounding box вокруг места силы
        min_lon = place['lon'] - place['bbox']
        max_lon = place['lon'] + place['bbox']
        min_lat = place['lat'] - place['bbox']
        max_lat = place['lat'] + place['bbox']
        
        footprint = box(min_lon, min_lat, max_lon, max_lat)
        
        try:
            # Поиск продуктов Sentinel-2 Level-2A
            products = api.query(
                footprint,
                date=(start_date, end_date),
                platformname='Sentinel-2',
                producttype='S2MSI2A',  # Level-2A продукт
                cloudcoverpercentage=(0, 30),  # Максимум 30% облачности
                limit=5
            )
            
            print(f"   Найдено продуктов: {len(products)}")
            
            if len(products) > 0:
                # Конвертируем в DataFrame для анализа
                products_df = api.to_dataframe(products)
                
                # Создаем директорию для места
                place_dir = output_path / place['name'].lower()
                place_dir.mkdir(exist_ok=True)
                
                # Сохраняем метаданные
                metadata_file = place_dir / "metadata.csv"
                products_df.to_csv(metadata_file)
                print(f"   📊 Метаданные сохранены: {metadata_file}")
                
                # Скачиваем первые 2 продукта для теста
                downloaded = 0
                for product_id, product_info in list(products.items())[:2]:
                    try:
                        print(f"   📥 Скачивание: {product_info['title'][:50]}...")
                        api.download(product_id, str(place_dir))
                        downloaded += 1
                    except Exception as e:
                        print(f"   ❌ Ошибка скачивания: {e}")
                
                print(f"   ✅ Скачано: {downloaded} продуктов")
            else:
                print("   ⚠️ Продукты не найдены")
                
        except Exception as e:
            print(f"   ❌ Ошибка: {e}")
    
    print("\n✅ Загрузка завершена!")

if __name__ == "__main__":
    print("="*60)
    print("🔐 Введите учетные данные Copernicus Data Space Ecosystem")
    print("(зарегистрируйтесь на https://dataspace.copernicus.eu если еще не сделали)")
    print("="*60)
    
    username = input("Username: ").strip()
    password = getpass.getpass("Password: ")
    
    if username and password:
        download_sentinel2_for_ndvi(username, password)
    else:
        print("❌ Не указаны учетные данные")