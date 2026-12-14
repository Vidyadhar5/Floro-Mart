import os
from PIL import Image

FLOWER_SLUGS = [
    "red-rose",
    "pink-rose",
    "yellow-rose",
    "white-rose",
    "orange-rose",
    "purple-rose",
    "white-jasmine",
    "orange-marigold",
    "yellow-marigold",
    "white-chrysanthemum",
    "yellow-chrysanthemum",
    "purple-chrysanthemum",
    "pink-lotus",
    "white-lotus",
    "pink-lily",
    "white-lily",
    "orange-lily",
    "yellow-sunflower",
    "orange-kanakambara",
    "pink-gerbera",
    "red-gerbera",
    "yellow-gerbera",
    "orange-crossandra",
    "yellow-crossandra",
    "hero-garden",
]


def generate_flower_images(output_dir: str):
    """Ensure image directory exists; preserve downloaded real-world flower photographs."""
    os.makedirs(output_dir, exist_ok=True)
    for slug in FLOWER_SLUGS:
        path = os.path.join(output_dir, f"{slug}.png")
        if os.path.exists(path):
            continue
        img = Image.new("RGB", (800, 600), (238, 248, 240))
        img.save(path, format="PNG")
