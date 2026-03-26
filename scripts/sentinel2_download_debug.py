# scripts/sentinel2_download_debug.py
#!/usr/bin/env python3
"""
Отладочная версия для диагностики проблем с загрузкой Sentinel-2
"""
from sentinelsat import SentinelAPI
from datetime import datetime, timedelta
from pathlib import Path
from shapely.geometry import box
import getpass
import logging

# Включаем подробное логирование
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def debug_download_sentinel2(username, password, output_dir="data/raw/sentinel2"):
    """
    Отладочная версия загрузки с подробным выводом
    """
    
    # Правильный эндпоинт для Sentinel данных
    api_url = 'https://catalogue.dataspace.copernicus.eu/odata/v1/'
    
    print("="*60)
    print("🔍 ОТЛАДОЧНАЯ ЗАГРУЗКА SENTINEL-2")
    print("="*60)
    
    # Инициализация API
    try:
        api = SentinelAPI(
            username, 
            password, 
            api_url,
            show_progressbars=True
        )
        print("✅ API инициализирован успешно")
        
        # Проверяем доступность API
        print("\n📡 Проверка доступности API...")
        print(f"   API URL: {api_url}")
        
        # Получаем информацию о доступных продуктах (простой тестовый запрос)
        test_query = api.query(
            date=(datetime.now() - timedelta(days=1), datetime.now()),
            platformname='Sentinel-2',
            limit=1
        )
        print(f"   Тестовый запрос выполнен, найдено: {len(test_query)} продуктов")
        
    except Exception as e:
        print(f"❌ Ошибка API: {e}")
        return
    
    # Создаем директорию для данных
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    print(f"\n📁 Директория для данных: {output_path.absolute()}")
    
    # Координаты известных "мест силы" для теста
    power_places = [
        {"name": "Arkaim", "lat": 52.65, "lon": 59.57, "bbox": 0.1},
        {"name": "Belukha", "lat": 49.81, "lon": 86.59, "bbox": 0.2},
        {"name": "Stonehenge", "lat": 51.18, "lon": -1.83, "bbox": 0.05},
        {"name": "Kailash", "lat": 31.07, "lon": 81.31, "bbox": 0.3},
    ]
    
    # Период поиска: расширенный интервал
    end_date = datetime.now()
    start_date = end_date - timedelta(days=180)  # Последние 6 месяцев
    
    print(f"\n📅 Период поиска: {start_date.date()} - {end_date.date()}")
    
    for place in power_places:
        print(f"\n" + "="*50)
        print(f"📍 МЕСТО: {place['name']}")
        print(f"   Координаты: {place['lat']}, {place['lon']}")
        print(f"   Bounding box: ±{place['bbox']} градусов")
        
        # Создаем bounding box
        min_lon = place['lon'] - place['bbox']
        max_lon = place['lon'] + place['bbox']
        min_lat = place['lat'] - place['bbox']
        max_lat = place['lat'] + place['bbox']
        
        footprint = box(min_lon, min_lat, max_lon, max_lat)
        print(f"   Полигон: {min_lon}, {min_lat}, {max_lon}, {max_lat}")
        
        try:
            # Поиск продуктов с разными параметрами
            print("\n   🔍 Поиск продуктов...")
            
            # Попробуем найти любые продукты без фильтра облачности
            products_all = api.query(
                footprint,
                date=(start_date, end_date),
                platformname='Sentinel-2',
                producttype='S2MSI2A',
                limit=10
            )
            print(f"   📊 Найдено продуктов (все): {len(products_all)}")
            
            if len(products_all) > 0:
                # Показываем первые 3 продукта
                print("\n   📋 Первые найденные продукты:")
                for i, (prod_id, prod_info) in enumerate(list(products_all.items())[:3]):
                    print(f"      {i+1}. {prod_info['title']}")
                    print(f"         Дата: {prod_info['beginposition']}")
                    print(f"         Облачность: {prod_info.get('cloudcoverpercentage', 'N/A')}%")
                
                # Сохраняем метаданные
                products_df = api.to_dataframe(products_all)
                metadata_file = output_path / f"{place['name'].lower()}_metadata.csv"
                products_df.to_csv(metadata_file)
                print(f"\n   📊 Метаданные сохранены: {metadata_file}")
                
                # Скачиваем первые 2 продукта
                downloaded = 0
                for product_id, product_info in list(products_all.items())[:2]:
                    try:
                        place_dir = output_path / place['name'].lower()
                        place_dir.mkdir(exist_ok=True)
                        print(f"\n   📥 Скачивание: {product_info['title']}")
                        api.download(product_id, str(place_dir))
                        downloaded += 1
                    except Exception as e:
                        print(f"   ❌ Ошибка скачивания: {e}")
                
                print(f"\n   ✅ Скачано продуктов: {downloaded}")
            else:
                print("\n   ⚠️ НЕТ ПРОДУКТОВ!")
                print("   Возможные причины:")
                print("      - Облачность в этом регионе")
                print("      - Нет данных за выбранный период")
                print("      - Проблемы с авторизацией")
                
                # Проверим авторизацию
                print("\n   🔐 Проверка авторизации...")
                try:
                    # Простой запрос на любой продукт
                    any_products = api.query(
                        date=(datetime.now() - timedelta(days=30), datetime.now()),
                        platformname='Sentinel-2',
                        limit=1
                    )
                    if len(any_products) > 0:
                        print("   ✅ Авторизация работает, продукты есть в других регионах")
                    else:
                        print("   ⚠️ Авторизация работает, но нет продуктов за последние 30 дней")
                except Exception as e:
                    print(f"   ❌ Ошибка авторизации: {e}")
                    
        except Exception as e:
            print(f"   ❌ Ошибка запроса: {e}")
    
    print("\n" + "="*60)
    print("✅ ОТЛАДКА ЗАВЕРШЕНА")
    print("="*60)

if __name__ == "__main__":
    print("="*60)
    print("🔐 Введите учетные данные Copernicus Data Space Ecosystem")
    print("(зарегистрируйтесь на https://dataspace.copernicus.eu если еще не сделали)")
    print("="*60)
    
    username = input("Username: ").strip()
    password = getpass.getpass("Password: ")
    
    if username and password:
        debug_download_sentinel2(username, password)
    else:
        print("❌ Не указаны учетные данные")