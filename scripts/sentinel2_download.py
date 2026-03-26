# scripts/sentinel2_download.py
#!/usr/bin/env python3
"""
Скачивание данных Sentinel-2 для вычисления NDVI
"""
from sentinelsat import SentinelAPI
from datetime import datetime, timedelta
import os
from pathlib import Path
import geopandas as gpd
from shapely.geometry import box

def download_sentinel2_for_ndvi(username, password, output_dir="data/raw/sentinel2"):
    """
    Скачивание Sentinel-2 данных для расчета NDVI по местам силы
    
    Args:
        username: логин от Copernicus Data Space Ecosystem
        password: пароль от Copernicus Data Space Ecosystem
        output_dir: директория для сохранения
    """
    
    # Правильный эндпоинт для Sentinel данных
    api_url = 'https://catalogue.dataspace.copernicus.eu/odata/v1/'
    
    # Инициализация API
    api = SentinelAPI(
        username, 
        password, 
        api_url,
        show_progressbars=True
    )
    
    # Создаем директорию для данных
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    # Координаты известных "мест силы" для теста
    power_places = [
        {"name": "Arkaim", "lat": 52.65, "lon": 59.57, "bbox": 0.1},  # Россия
        {"name": "Belukha", "lat": 49.81, "lon": 86.59, "bbox": 0.2},  # Алтай
        {"name": "Stonehenge", "lat": 51.18, "lon": -1.83, "bbox": 0.05},  # Англия
        {"name": "Kailash", "lat": 31.07, "lon": 81.31, "bbox": 0.3},  # Тибет
    ]
    
    # Период поиска: вегетационный сезон (лето) для хорошего NDVI
    date_range = (datetime(2024, 6, 1), datetime(2024, 8, 31))
    
    for place in power_places:
        print(f"\n🔍 Поиск данных для {place['name']}...")
        
        # Создаем bounding box вокруг места силы
        min_lon = place['lon'] - place['bbox']
        max_lon = place['lon'] + place['bbox']
        min_lat = place['lat'] - place['bbox']
        max_lat = place['lat'] + place['bbox']
        
        footprint = box(min_lon, min_lat, max_lon, max_lat)
        
        # Поиск продуктов Sentinel-2 Level-2A (атмосферная коррекция)
        products = api.query(
            footprint,
            date=date_range,
            platformname='Sentinel-2',
            producttype='S2MSI2A',  # Level-2A продукт
            cloudcoverpercentage=(0, 30),  # Максимум 30% облачности
            limit=5  # Ограничиваем для теста
        )
        
        print(f"   Найдено продуктов: {len(products)}")
        
        if len(products) > 0:
            # Конвертируем в DataFrame для анализа
            products_df = api.to_dataframe(products)
            
            # Сохраняем метаданные
            metadata_file = output_path / f"{place['name'].lower()}_metadata.csv"
            products_df.to_csv(metadata_file)
            print(f"   📊 Метаданные сохранены: {metadata_file}")
            
            # Скачиваем первые 2 продукта для теста
            for product_id, product_info in list(products.items())[:2]:
                try:
                    print(f"   📥 Скачивание: {product_info['title']}")
                    api.download(product_id, str(output_path / place['name'].lower()))
                except Exception as e:
                    print(f"   ❌ Ошибка скачивания: {e}")
        else:
            print(f"   ⚠️ Продукты не найдены. Попробуйте расширить даты или уменьшить требования к облачности")

def calculate_ndvi_from_downloaded(product_path):
    """
    Расчет NDVI из скачанного продукта Sentinel-2
    (упрощенная версия для демонстрации)
    
    NDVI = (NIR - RED) / (NIR + RED)
    Для Sentinel-2: NIR = Band 8 (842 nm), RED = Band 4 (665 nm)
    """
    import rasterio
    import numpy as np
    
    # В реальном коде здесь будет распаковка .SAFE формата
    # и чтение соответствующих band'ов
    
    print(f"NDVI будет рассчитан по формуле: (B8 - B4) / (B8 + B4)")
    print(f"Теоретический диапазон: от -1 (вода) до +1 (густая растительность)")
    
    # Пример значений для мест силы:
    # - Густой лес: NDVI ~ 0.7-0.9
    # - Степи/луга: NDVI ~ 0.3-0.6
    # - Скалы/пустыни: NDVI ~ 0.0-0.2
    # - Вода: NDVI < 0

if __name__ == "__main__":
    import getpass
    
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