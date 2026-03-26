# scripts/test_imports.py
"""Тест всех импортов"""

import sys
print("Python:", sys.version)

try:
    import sentinelsat
    print("✅ sentinelsat")
except ImportError as e:
    print(f"❌ sentinelsat: {e}")

try:
    import geopandas as gpd
    print("✅ geopandas")
except ImportError as e:
    print(f"❌ geopandas: {e}")

try:
    import pandas as pd
    print("✅ pandas")
except ImportError as e:
    print(f"❌ pandas: {e}")

try:
    import numpy as np
    print("✅ numpy")
except ImportError as e:
    print(f"❌ numpy: {e}")

try:
    import tensorflow as tf
    print(f"✅ tensorflow {tf.__version__}")
    gpus = tf.config.list_physical_devices('GPU')
    if gpus:
        print(f"   GPU доступен: {gpus}")
    else:
        print("   GPU не обнаружен (CPU режим)")
except ImportError as e:
    print(f"❌ tensorflow: {e}")

print("\n✅ Все импорты проверены!")
