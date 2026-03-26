# scripts/sentinel2_odata.py
#!/usr/bin/env python3
"""
Прямой запрос к OData API Copernicus Data Space
"""
import requests
from datetime import datetime, timedelta
import getpass
import json
from pathlib import Path

class CopernicusDataSpace:
    def __init__(self, username, password):
        self.username = username
        self.password = password
        self.base_url = "https://catalogue.dataspace.copernicus.eu/odata/v1"
        self.session = requests.Session()
        self.session.auth = (username, password)
        
    def test_connection(self):
        """Тест соединения"""
        try:
            # Простой запрос к каталогу
            response = self.session.get(f"{self.base_url}/Products")
            if response.status_code == 200:
                print("✅ Соединение установлено")
                return True
            else:
                print(f"❌ Ошибка: {response.status_code}")
                print(response.text[:200])
                return False
        except Exception as e:
            print(f"❌ Ошибка: {e}")
            return False
    
    def search_products(self, bbox, start_date, end_date, max_items=10):
        """
        Поиск продуктов по bounding box
        """
        # Формируем OData запрос
        query = f"""
        {self.base_url}/Products?
        $filter=
            Collection/Name eq 'SENTINEL-2' and
            ContentDate/Start gt {start_date.strftime('%Y-%m-%dT%H:%M:%S.000Z')} and
            ContentDate/Start lt {end_date.strftime('%Y-%m-%dT%H:%M:%S.000Z')} and
            OData.CSC.Intersects(area=geography'SRID=4326;POLYGON(({bbox}))')
        &$top={max_items}
        &$expand=Attributes
        """
        
        # Убираем лишние пробелы
        query = ' '.join(query.split())
        
        try:
            response = self.session.get(query)
            if response.status_code == 200:
                data = response.json()
                products = data.get('value', [])
                print(f"Найдено: {len(products)} продуктов")
                return products
            else:
                print(f"Ошибка: {response.status_code}")
                return []
        except Exception as e:
            print(f"Ошибка: {e}")
            return []

def main():
    print("="*60)
    print("🔐 Copernicus Data Space - OData API")
    print("="*60)
    
    username = input("Username: ").strip()
    password = getpass.getpass("Password: ")
    
    client = CopernicusDataSpace(username, password)
    
    if not client.test_connection():
        print("❌ Не удалось подключиться")
        return
    
    # Bounding box для Stonehenge
    bbox = "-1.86,51.13,-1.80,51.23"  # min_lon,min_lat,max_lon,max_lat
    
    end_date = datetime.now()
    start_date = end_date - timedelta(days=30)
    
    print(f"\n🔍 Поиск для Stonehenge...")
    products = client.search_products(bbox, start_date, end_date, max_items=5)
    
    for product in products:
        print(f"\n📦 {product.get('Name', 'Unknown')}")
        print(f"   Дата: {product.get('ContentDate', {}).get('Start', 'Unknown')}")
        print(f"   ID: {product.get('Id', 'Unknown')}")
        
        # Получаем ссылку для скачивания
        download_url = f"{client.base_url}/Products({product['Id']})/$value"
        print(f"   Ссылка: {download_url}")

if __name__ == "__main__":
    main()