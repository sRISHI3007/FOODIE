
import json
import os
import re

JSON_FILE = "seed/foods.json"
IMAGE_DIR = "static/images"

def slugify(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")

with open(JSON_FILE, "r", encoding="utf-8") as f:
    foods = json.load(f)

files = os.listdir(IMAGE_DIR)
updated = 0
missing = []

for food in foods:
    slug = slugify(food["name"])

    match = next(
        (filename for filename in files
         if re.match(r"^\d+-" + re.escape(slug) + r"\.(jpg|jpeg|png)$",
                     filename, re.IGNORECASE)),
        None
    )

    if match:
        food["image_url"] = "/static/images/" + match
        updated += 1
    else:
        missing.append(food["name"])

with open(JSON_FILE, "w", encoding="utf-8") as f:
    json.dump(foods, f, indent=4, ensure_ascii=False)

print("Updated images:", updated)
print("Missing images:", missing)
