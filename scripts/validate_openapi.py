import pathlib
import sys
import yaml
path = pathlib.Path(sys.argv[1])
with path.open("r", encoding="utf-8") as f:
    yaml.safe_load(f)  # синтаксическая проверка YAML
print("OK:", path)