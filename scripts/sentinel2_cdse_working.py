# scripts/tukhty.py
#!/usr/bin/env python3
"""
Рабочая версия для Copernicus Data Space Ecosystem
Использует OAuth2 аутентификацию и OData API
"""
import requests
from datetime import datetime, timedelta
import getpass
import os
from pathlib import Path
import json
import time

def get_keycloak_token(username: str, password: str) -> str:
    """
    Получение OAuth2 токена через Keycloak
    Документация: https://documentation.dataspace.copernicus.eu/APIs/OData.html
    """
    print("🔐 Получение токена аутентификации...")
    
    # Эндпоинт для получения токена
    token_url = "https://identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token"
    
    # Данные для аутентификации
    data = {
        "client_id": "cdse-public",
        "username": username,
        "password": password,
        "grant_type": "password",
    }
    
    try:
        response = requests.post(token_url, data=data)
        response.raise_for_status()
        token = response.json()["access_token"]
        print("✅ Токен получен успешно")
        return token
    except Exception as e:
        print(f"❌ Ошибка получения токена: {e}")
        if hasattr(e, 'response') and e.response:
            print(f"   Ответ сервера: {e.response.text[:200]}")
        raise

def search_sentinel2_products(token: str, bbox: tuple, start_date: datetime, end_date: datetime, max_cloud: int = 100):
    """
    Поиск продуктов Sentinel-2 через OData API
    
    Args:
        token: OAuth2 токен
        bbox: (min_lon, min_lat, max_lon, max_lat)
        start_date: начальная дата
        end_date: конечная дата
        max_cloud: максимальная облачность (%)
    """
    print("🔍 Поиск продуктов...")
    
    # Формируем WKT полигон из bbox
    min_lon, min_lat, max_lon, max_lat = bbox
    wkt_polygon = f"POLYGON(({min_lon} {min_lat},{max_lon} {min_lat},{max_lon} {max_lat},{min_lon} {max_lat},{min_lon} {min_lat}))"
    
    # Формируем OData запрос
    # Документация: https://documentation.dataspace.copernicus.eu/APIs/OData.html
    url = "https://catalogue.dataspace.copernicus.eu/odata/v1/Products"
    
    # Фильтры
    date_filter = f"ContentDate/Start gt {start_date.strftime('%Y-%m-%dT%H:%M:%S.000Z')} and ContentDate/Start lt {end_date.strftime('%Y-%m-%dT%H:%M:%S.000Z')}"
    collection_filter = "Collection/Name eq 'SENTINEL-2'"
    geometry_filter = f"OData.CSC.Intersects(area=geography'SRID=4326;{wkt_polygon}')"
    
    # Полный запрос
    query = f"{url}?$filter={collection_filter} and {date_filter} and {geometry_filter}&$top=20&$expand=Attributes"
    
    headers = {
        "Authorization": f"Bearer {token}"
    }
    
    try:
        response = requests.get(query, headers=headers)
        response.raise_for_status()
        data = response.json()
        
        products = data.get('value', [])
        print(f"✅ Найдено продуктов: {len(products)}")
        
        # Фильтруем по облачности (если есть атрибут)
        filtered_products = []
        for product in products:
            cloud_cover = None
            for attr in product.get('Attributes', []):
                if attr.get('Name') == 'cloudCover':
                    cloud_cover = attr.get('Value')
                    break
            
            if cloud_cover is None or cloud_cover <= max_cloud:
                product['cloud_cover'] = cloud_cover
                filtered_products.append(product)
        
        if max_cloud < 100:
            print(f"   После фильтрации по облачности ({max_cloud}%): {len(filtered_products)}")
        
        return filtered_products
        
    except Exception as e:
        print(f"❌ Ошибка поиска: {e}")
        return []

def download_product(token: str, product_id: str, output_path: Path, retries: int = 3):
    """
    Скачивание продукта с обработкой сетевых ошибок
    """
    download_url = f"https://catalogue.dataspace.copernicus.eu/odata/v1/Products({product_id})/$value"
    headers = {"Authorization": f"Bearer {token}"}
    
    for attempt in range(retries):
        try:
            print(f"   Попытка {attempt + 1}/{retries}...")
            
            # Сначала получаем редирект
            response = requests.get(download_url, headers=headers, allow_redirects=False)
            
            # Следуем редиректу на zipper.dataspace
            while response.status_code in (301, 302, 303, 307):
                redirect_url = response.headers['Location']
                print(f"   Редирект на: {redirect_url[:50]}...")
                response = requests.get(redirect_url, headers=headers, allow_redirects=False)
            
            # Скачиваем файл
            download_response = requests.get(response.url, headers=headers, stream=True)
            download_response.raise_for_status()
            
            # Сохраняем файл
            total_size = int(download_response.headers.get('content-length', 0))
            downloaded = 0
            
            with open(output_path, 'wb') as f:
                for chunk in download_response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
                        downloaded += len(chunk)
                        
                        # Прогресс
                        if total_size > 0:
                            percent = (downloaded / total_size) * 100
                            print(f"\r   Прогресс: {percent:.1f}%", end='')
            
            print(f"\n   ✅ Скачано: {output_path.name}")
            return True
            
        except requests.exceptions.ConnectionError as e:
            print(f"\n   ⚠️ Ошибка соединения: {e}")
            if attempt < retries - 1:
                wait_time = 5 * (attempt + 1)
                print(f"   Повтор через {wait_time} секунд...")
                time.sleep(wait_time)
            else:
                print(f"   ❌ Не удалось скачать после {retries} попыток")
                return False
        except Exception as e:
            print(f"\n   ❌ Ошибка: {e}")
            return False
    
    return False

def main():
    print("="*60)
    print("🚀 Copernicus Data Space Ecosystem - Загрузчик Sentinel-2")
    print("="*60)
    
    # Получаем учетные данные
    username = input("Username (email): ").strip()
    password = getpass.getpass("Password: ")
    
    try:
        # Получаем токен
        token = get_keycloak_token(username, password)
        
        # Места силы для теста
        power_places = [
            {"name": "Stonehenge", "lat": 51.18, "lon": -1.83, "bbox": 0.05},
            {"name": "Arkaim", "lat": 52.65, "lon": 59.57, "bbox": 0.1},
            {"name": "Belukha", "lat": 49.81, "lon": 86.59, "bbox": 0.2},
        ]
        
        # Период: последние 3 месяца
        end_date = datetime.now()
        start_date = end_date - timedelta(days=90)
        
        print(f"\n📅 Период: {start_date.date()} - {end_date.date()}")
        
        # Создаем директорию для данных
        output_dir = Path("data/raw/sentinel2")
        output_dir.mkdir(parents=True, exist_ok=True)
        
        for place in power_places:
            print(f"\n" + "="*50)
            print(f"📍 {place['name']}")
            
            # Создаем bounding box
            bbox = (
                place['lon'] - place['bbox'],
                place['lat'] - place['bbox'],
                place['lon'] + place['bbox'],
                place['lat'] + place['bbox']
            )
            
            # Поиск продуктов
            products = search_sentinel2_products(
                token=token,
                bbox=bbox,
                start_date=start_date,
                end_date=end_date,
                max_cloud=50
            )
            
            if products:
                print(f"   Найдено: {len(products)} продуктов")
                
                # Сохраняем метаданные
                metadata_file = output_dir / f"{place['name'].lower()}_metadata.json"
                with open(metadata_file, 'w', encoding='utf-8') as f:
                    json.dump(products, f, indent=2, default=str)
                print(f"   📊 Метаданные: {metadata_file}")
                
                # Скачиваем первые 2 продукта
                place_dir = output_dir / place['name'].lower()
                place_dir.mkdir(exist_ok=True)
                
                for i, product in enumerate(products[:2]):
                    product_id = product['Id']
                    product_name = product.get('Name', f'product_{product_id}')
                    output_path = place_dir / f"{product_name}.zip"
                    
                    print(f"\n   📥 Скачивание {i+1}/2: {product_name[:50]}...")
                    success = download_product(token, product_id, output_path)
                    
                    if success:
                        print(f"   ✅ Сохранено: {output_path}")
                    else:
                        print(f"   ❌ Ошибка скачивания")
            else:
                print("   ⚠️ Продукты не найдены")
            
            # Пауза между местами
            time.sleep(2)
            
    except Exception as e:
        print(f"❌ Ошибка: {e}")

if __name__ == "__main__":
    main()