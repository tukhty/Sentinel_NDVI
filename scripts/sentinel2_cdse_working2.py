# scripts/sentinel2_cdse_working2.py
#!/usr/bin/env python3
"""
Рабочая версия для Copernicus Data Space Ecosystem
Использует OAuth2 аутентификацию и OData API
Загрузка данных Sentinel-2 для мест силы
"""

import os
import sys
import json
import time
import getpass
from pathlib import Path
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple

import requests
from dotenv import load_dotenv

# Загружаем переменные окружения из .env файла
load_dotenv()


class CopernicusDataSpace:
    """Клиент для работы с Copernicus Data Space Ecosystem"""
    
    def __init__(self):
        """Инициализация с credentials из .env"""
        self.username = os.getenv('COPERNICUS_USER')
        self.password = os.getenv('COPERNICUS_PASSWORD')
        self.token = None
        self.token_expiry = None
        
        # Проверяем наличие credentials
        if not self.username or not self.password:
            print("⚠️  Credentials не найдены в .env файле")
            self._prompt_credentials()
    
    def _prompt_credentials(self):
        """Запрос credentials в интерактивном режиме"""
        print("\n🔐 Введите учетные данные Copernicus Data Space Ecosystem")
        self.username = input("Username (email): ").strip()
        self.password = getpass.getpass("Password: ")
    
    def get_token(self) -> str:
        """
        Получение OAuth2 токена через Keycloak
        Документация: https://documentation.dataspace.copernicus.eu/APIs/OData.html
        """
        if self.token:
            return self.token
        
        print("🔐 Получение токена аутентификации...")
        
        token_url = "https://identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token"
        
        data = {
            "client_id": "cdse-public",
            "username": self.username,
            "password": self.password,
            "grant_type": "password",
        }
        
        try:
            response = requests.post(token_url, data=data, timeout=30)
            response.raise_for_status()
            
            token_data = response.json()
            self.token = token_data["access_token"]
            expires_in = token_data.get("expires_in", 3600)
            self.token_expiry = datetime.now() + timedelta(seconds=expires_in)
            
            print(f"✅ Токен получен (действителен {expires_in // 60} минут)")
            return self.token
            
        except requests.exceptions.ConnectionError as e:
            print(f"❌ Ошибка соединения: {e}")
            print("   Проверьте интернет-соединение")
            sys.exit(1)
        except requests.exceptions.HTTPError as e:
            print(f"❌ Ошибка аутентификации: {e}")
            if e.response.status_code == 401:
                print("   Неверный логин или пароль")
                print("   Проверьте учетные данные в .env файле")
            sys.exit(1)
        except Exception as e:
            print(f"❌ Неожиданная ошибка: {e}")
            sys.exit(1)
    
    def search_products(self, bbox: Tuple[float, float, float, float],
                       start_date: datetime,
                       end_date: datetime,
                       max_cloud: int = 50,
                       max_items: int = 20) -> List[Dict]:
        """
        Поиск продуктов Sentinel-2 через OData API
        
        Args:
            bbox: (min_lon, min_lat, max_lon, max_lat)
            start_date: начальная дата
            end_date: конечная дата
            max_cloud: максимальная облачность (%)
            max_items: максимальное количество продуктов
            
        Returns:
            список найденных продуктов
        """
        token = self.get_token()
        
        # Формируем WKT полигон из bbox
        min_lon, min_lat, max_lon, max_lat = bbox
        wkt_polygon = f"POLYGON(({min_lon} {min_lat},{max_lon} {min_lat},{max_lon} {max_lat},{min_lon} {max_lat},{min_lon} {min_lat}))"
        
        # OData запрос
        url = "https://catalogue.dataspace.copernicus.eu/odata/v1/Products"
        
        # Фильтры
        date_filter = f"ContentDate/Start gt {start_date.strftime('%Y-%m-%dT%H:%M:%S.000Z')} and ContentDate/Start lt {end_date.strftime('%Y-%m-%dT%H:%M:%S.000Z')}"
        collection_filter = "Collection/Name eq 'SENTINEL-2'"
        geometry_filter = f"OData.CSC.Intersects(area=geography'SRID=4326;{wkt_polygon}')"
        
        # Полный запрос
        query = f"{url}?$filter={collection_filter} and {date_filter} and {geometry_filter}&$top={max_items}&$expand=Attributes"
        
        headers = {
            "Authorization": f"Bearer {token}"
        }
        
        try:
            response = requests.get(query, headers=headers, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            products = data.get('value', [])
            print(f"   Найдено продуктов: {len(products)}")
            
            # Фильтруем по облачности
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
                print(f"   После фильтрации по облачности (≤{max_cloud}%): {len(filtered_products)}")
            
            return filtered_products
            
        except requests.exceptions.RequestException as e:
            print(f"   ❌ Ошибка поиска: {e}")
            return []
    
    def download_product(self, product_id: str, output_path: Path, 
                        retries: int = 3) -> bool:
        """
        Скачивание продукта с обработкой сетевых ошибок
        
        Args:
            product_id: ID продукта
            output_path: путь для сохранения
            retries: количество попыток
            
        Returns:
            True если скачивание успешно, иначе False
        """
        token = self.get_token()
        download_url = f"https://catalogue.dataspace.copernicus.eu/odata/v1/Products({product_id})/$value"
        headers = {"Authorization": f"Bearer {token}"}
        
        for attempt in range(retries):
            try:
                if attempt > 0:
                    wait_time = 5 * attempt
                    print(f"   Повтор через {wait_time} секунд...")
                    time.sleep(wait_time)
                
                # Получаем редирект
                response = requests.get(download_url, headers=headers, 
                                       allow_redirects=False, timeout=30)
                response.raise_for_status()
                
                # Следуем редиректу
                redirect_url = response.headers.get('Location')
                if redirect_url:
                    print(f"   Редирект на скачивание...")
                    download_response = requests.get(redirect_url, stream=True, timeout=120)
                else:
                    download_response = response
                
                download_response.raise_for_status()
                
                # Сохраняем файл
                total_size = int(download_response.headers.get('content-length', 0))
                downloaded = 0
                
                with open(output_path, 'wb') as f:
                    for chunk in download_response.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)
                            downloaded += len(chunk)
                            
                            if total_size > 0:
                                percent = (downloaded / total_size) * 100
                                print(f"\r   Прогресс: {percent:.1f}%", end='')
                
                print(f"\n   ✅ Скачано: {output_path.name}")
                return True
                
            except requests.exceptions.ConnectionError as e:
                print(f"\n   ⚠️ Ошибка соединения: {e}")
                if attempt == retries - 1:
                    print(f"   ❌ Не удалось скачать после {retries} попыток")
            except Exception as e:
                print(f"\n   ❌ Ошибка: {e}")
                if attempt == retries - 1:
                    return False
        
        return False


def main():
    """Основная функция"""
    print("="*60)
    print("🚀 Copernicus Data Space Ecosystem - Загрузчик Sentinel-2")
    print("="*60)
    print(f"📁 Рабочая директория: {Path.cwd()}")
    
    # Инициализация клиента
    client = CopernicusDataSpace()
    
    # Места силы
    power_places = [
        {"name": "Stonehenge", "lat": 51.1789, "lon": -1.8262, "bbox": 0.05},
        {"name": "Arkaim", "lat": 52.6500, "lon": 59.5700, "bbox": 0.1},
        {"name": "Belukha", "lat": 49.8073, "lon": 86.5900, "bbox": 0.2},
        {"name": "Kailash", "lat": 31.0667, "lon": 81.3128, "bbox": 0.3},
    ]
    
    # Период: последние 6 месяцев
    end_date = datetime.now()
    start_date = end_date - timedelta(days=180)
    
    print(f"\n📅 Период поиска: {start_date.strftime('%Y-%m-%d')} - {end_date.strftime('%Y-%m-%d')}")
    print(f"☁️  Максимальная облачность: 50%")
    
    # Создаем директорию для данных
    output_dir = Path("data/raw/sentinel2")
    output_dir.mkdir(parents=True, exist_ok=True)
    print(f"📁 Данные будут сохранены в: {output_dir.absolute()}")
    
    # Статистика
    total_downloaded = 0
    
    for place in power_places:
        print(f"\n" + "="*50)
        print(f"📍 {place['name']}")
        print(f"   Координаты: {place['lat']}, {place['lon']}")
        
        # Создаем bounding box
        bbox = (
            place['lon'] - place['bbox'],
            place['lat'] - place['bbox'],
            place['lon'] + place['bbox'],
            place['lat'] + place['bbox']
        )
        print(f"   Bounding box: {bbox[0]:.4f}, {bbox[1]:.4f}, {bbox[2]:.4f}, {bbox[3]:.4f}")
        
        # Поиск продуктов
        products = client.search_products(
            bbox=bbox,
            start_date=start_date,
            end_date=end_date,
            max_cloud=50,
            max_items=10
        )
        
        if not products:
            print("   ⚠️ Продукты не найдены")
            continue
        
        # Сохраняем метаданные
        place_dir = output_dir / place['name'].lower()
        place_dir.mkdir(exist_ok=True)
        
        metadata_file = place_dir / "metadata.json"
        with open(metadata_file, 'w', encoding='utf-8') as f:
            json.dump(products, f, indent=2, default=str, ensure_ascii=False)
        print(f"   📊 Метаданные сохранены: {metadata_file}")
        
        # Показываем найденные продукты
        print(f"\n   📋 Найденные продукты:")
        for i, product in enumerate(products[:5]):
            name = product.get('Name', 'Unknown')
            cloud = product.get('cloud_cover', 'N/A')
            date = product.get('ContentDate', {}).get('Start', 'Unknown')[:10]
            print(f"      {i+1}. {date} | Облачность: {cloud}% | {name[:40]}...")
        
        # Скачиваем до 2 продуктов
        print(f"\n   📥 Скачивание (макс. 2 продукта)...")
        downloaded = 0
        
        for product in products[:2]:
            product_id = product['Id']
            product_name = product.get('Name', f'product_{product_id}')
            
            # Создаем безопасное имя файла
            safe_name = product_name.replace(':', '_').replace('/', '_')
            output_path = place_dir / f"{safe_name}.zip"
            
            if output_path.exists():
                file_size = output_path.stat().st_size / (1024 * 1024)
                print(f"\n   ⏭️ Пропуск: {output_path.name} (уже существует, {file_size:.1f} MB)")
                continue
            
            print(f"\n   📥 {product_name[:60]}...")
            success = client.download_product(product_id, output_path)
            
            if success:
                downloaded += 1
                total_downloaded += 1
            else:
                print(f"   ❌ Ошибка скачивания")
        
        print(f"\n   ✅ Скачано: {downloaded} продуктов для {place['name']}")
        
        # Пауза между местами
        if place != power_places[-1]:
            print("\n   ⏸️  Пауза 3 секунды...")
            time.sleep(3)
    
    # Итоговая статистика
    print("\n" + "="*60)
    print("📊 ИТОГОВАЯ СТАТИСТИКА")
    print("="*60)
    print(f"✅ Всего скачано продуктов: {total_downloaded}")
    print(f"📁 Данные сохранены в: {output_dir.absolute()}")
    
    # Проверяем содержимое
    if total_downloaded > 0:
        print("\n📂 Содержимое директории:")
        for place_dir in output_dir.iterdir():
            if place_dir.is_dir():
                files = list(place_dir.glob("*.zip"))
                print(f"   {place_dir.name}/: {len(files)} ZIP файлов")
                for f in files:
                    size = f.stat().st_size / (1024 * 1024)
                    print(f"      - {f.name} ({size:.1f} MB)")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠️  Прервано пользователем")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ Неожиданная ошибка: {e}")
        sys.exit(1)