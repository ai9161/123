import json
import os
import shutil
from datetime import datetime
from typing import Optional

from models import DataBundle

class JsonStorage:
    def __init__(self, path="exam_scheduler_data.json"):
        self.path = path

    def save(self, bundle: DataBundle) -> bool:
        try:
            if os.path.exists(self.path):
                backup_name = f"{self.path}.bak.{datetime.now().strftime('%Y%m%d_%H%M%S')}"
                shutil.copy2(self.path, backup_name)

            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(bundle.to_dict(), f, ensure_ascii=False, indent=2)

            return True
        except Exception as e:
            print(f"保存失败: {e}")
            return False

    def load(self) -> Optional[DataBundle]:
        if not os.path.exists(self.path):
            return None

        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return DataBundle.from_dict(data)
        except Exception as e:
            print(f"加载失败: {e}")
            return None