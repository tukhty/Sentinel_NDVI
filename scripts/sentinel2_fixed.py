# scripts/sentinel2_fixed.py
#!/usr/bin/env python3
"""
Исправленная версия для Copernicus Data Space Ecosystem
"""
from sentinelsat import SentinelAPI
from datetime import datetime, timedelta
from pathlib import Path
from shapely.geometry import box
import getpass

def download_sentinel2_fixed(username, password, output_dir="data/raw/sentinel2"):
    """
    Исправленная версия с правильным API URL
    """
    # ВАЖНО: используем правильный эндпоинт для Data Space Ecosystem
    # Документация: https://documentation.dataspace.copernicus.eu/APIs/OData.html
    api_url = 'https://catalogue.dataspace.copernicus.eu/odata/v1'
    
    print("="*60)
    print("🚀 SENTINEL-2 DOWNLOADER (Copernicus Data Space)")
    print("="*60)
    print(f"API URL: {api_url}")
    
    try:
        # Инициализация API
        api = SentinelAPI(
            username, 
            password, 
            api_url,
            show_progressbars=True
        )
        print("✅ API инициализирован")
        
        # Тестовый запрос для проверки
        print("\n📡 Проверка соединения...")
        # Простой запрос на количество продуктов (не требует загрузки)
        test_products = api.query(
            date=(datetime.now() - timedelta(days=7), datetime.now()),
            platformname='Sentinel-2',
            limit=1
        )
        print(f"✅ Тест пройден. Найдено продуктов: {len(test_products)}")
        
    except Exception as e:
        print(f"❌ Ошибка API: {e}")
        print("\nПопробуйте альтернативный метод (см. ниже)")
        return
    
    # Создаем директорию
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    # Места силы
    power_places = [
        {"name": "Stonehenge", "lat": 51.18, "lon": -1.83, "bbox": 0.05},
        {"name": "Arkaim", "lat": 52.65, "lon": 59.57, "bbox": 0.1},
        {"name": "Belukha", "lat": 49.81, "lon": 86.59, "bbox": 0.2},
    ]
    
    # Период: последние 3 месяца
    end_date = datetime.now()
    start_date = end_date - timedelta(days=90)
    
    print(f"\n📅 Период: {start_date.date()} - {end_date.date()}")
    
    for place in power_places:
        print(f"\n📍 {place['name']}")
        
        min_lon = place['lon'] - place['bbox']
        max_lon = place['lon'] + place['bbox']
        min_lat = place['lat'] - place['bbox']
        max_lat = place['lat'] + place['bbox']
        
        footprint = box(min_lon, min_lat, max_lon, max_lat)
        
        try:
            # Поиск с более мягкими параметрами
            products = api.query(
                footprint,
                date=(start_date, end_date),
                platformname='Sentinel-2',
                producttype='S2MSI2A',
                cloudcoverpercentage=(0, 100),  # Без ограничения облачности
                limit=5
            )
            
            print(f"   Найдено: {len(products)} продуктов")
            
            if products:
                products_df = api.to_dataframe(products)
                metadata_file = output_path / f"{place['name'].lower()}_metadata.csv"
                products_df.to_csv(metadata_file)
                print(f"   📊 Метаданные: {metadata_file}")
                
                # Скачиваем 1 продукт для теста
                for product_id, product_info in list(products.items())[:1]:
                    place_dir = output_path / place['name'].lower()
                    place_dir.mkdir(exist_ok=True)
                    print(f"   📥 Скачивание: {product_info['title'][:50]}...")
                    api.download(product_id, str(place_dir))
                    print(f"   ✅ Скачано")
                    
        except Exception as e:
            print(f"   ❌ Ошибка: {e}")

if __name__ == "__main__":
    print("="*60)
    print("🔐 Введите учетные данные Copernicus Data Space Ecosystem")
    print("Регистрация: https://dataspace.copernicus.eu")
    print("="*60)
    
    username = input("Username: ").strip()
    password = getpass.getpass("Password: ")
    
    if username and password:
        download_sentinel2_fixed(username, password)
    else:
        print("❌ Не указаны учетные данные")