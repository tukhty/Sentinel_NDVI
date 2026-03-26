# scripts/simple_sentinel_test.py
"""Максимально простой тест для проверки работы API"""
from sentinelsat import SentinelAPI
from datetime import datetime, timedelta
import getpass

username = input("Username: ")
password = getpass.getpass("Password: ")

api = SentinelAPI(username, password, 'https://catalogue.dataspace.copernicus.eu/odata/v1/')

# Самый простой запрос - ищем любые продукты за последние 30 дней
print("Поиск любых продуктов за последние 30 дней...")
products = api.query(
    date=(datetime.now() - timedelta(days=30), datetime.now()),
    platformname='Sentinel-2',
    limit=5
)

print(f"Найдено продуктов: {len(products)}")
for prod_id, prod_info in products.items():
    print(f"  {prod_info['title']} - {prod_info['beginposition']}")