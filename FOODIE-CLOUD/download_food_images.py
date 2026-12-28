
import json
import os
import re
import html

# Project paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FOOD_FILE = os.path.join(BASE_DIR, "seed", "foods.json")
IMAGE_DIR = os.path.join(BASE_DIR, "static", "images")

os.makedirs(IMAGE_DIR, exist_ok=True)

# Read food data
with open(FOOD_FILE, "r", encoding="utf-8") as file:
    foods = json.load(file)

# Support list or dictionary format
food_list = foods if isinstance(foods, list) else foods["foods"]

for food in food_list:

    name = food["name"]

    # Create safe filename
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    filename = slug + ".svg"

    image_path = os.path.join(IMAGE_DIR, filename)

    # Sample food image
    svg = f"""
    <svg xmlns="http://www.w3.org/2000/svg"
         width="640" height="400" viewBox="0 0 640 400">

      <defs>
        <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="#fff0dc"/>
          <stop offset="100%" stop-color="#f5c58e"/>
        </linearGradient>
      </defs>

      <rect width="640" height="400" fill="url(#bg)"/>

      <circle cx="320" cy="175" r="125"
              fill="#ffffff" stroke="#e8d7c2" stroke-width="12"/>

      <circle cx="320" cy="175" r="100"
              fill="#f4d7a5"/>

      <circle cx="280" cy="145" r="23" fill="#d97728"/>
      <circle cx="350" cy="140" r="28" fill="#bd5422"/>
      <circle cx="315" cy="205" r="25" fill="#e89c38"/>
      <circle cx="370" cy="205" r="18" fill="#6c9144"/>
      <circle cx="260" cy="210" r="17" fill="#719b4e"/>

      <text x="320" y="340"
            font-size="25"
            font-family="Arial"
            font-weight="bold"
            text-anchor="middle"
            fill="#284f3d">
        {html.escape(name)}
      </text>

    </svg>
    """

    with open(image_path, "w", encoding="utf-8") as file:
        file.write(svg)

    food["image_url"] = "/static/images/" + filename

    print("CREATED:", filename)

# Save updated JSON
with open(FOOD_FILE, "w", encoding="utf-8") as file:
    json.dump(foods, file, indent=4, ensure_ascii=False)

print("\nSuccessfully created all sample food images!")
