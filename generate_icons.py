"""
generate_icons.py
Creates crisp PWA icons in public/static/icons/
"""
from PIL import Image, ImageDraw, ImageFont
import os

icons_dir = os.path.join("public", "static", "icons")
os.makedirs(icons_dir, exist_ok=True)

sizes = [72, 96, 128, 144, 152, 192, 384, 512]

for size in sizes:
    img = Image.new("RGBA", (size, size), color=(30, 64, 175, 255)) # Royal Blue
    draw = ImageDraw.Draw(img)
    
    # Draw rounded-like inner border
    margin = int(size * 0.08)
    draw.rectangle([margin, margin, size - margin, size - margin], outline=(255, 255, 255, 180), width=max(2, int(size * 0.02)))
    
    # Draw plate and fork/spoon icon representation
    center_x, center_y = size // 2, size // 2
    plate_radius = int(size * 0.28)
    draw.ellipse([center_x - plate_radius, center_y - plate_radius, center_x + plate_radius, center_y + plate_radius], outline=(255, 255, 255, 255), width=max(2, int(size * 0.04)))
    
    inner_radius = int(size * 0.18)
    draw.ellipse([center_x - inner_radius, center_y - inner_radius, center_x + inner_radius, center_y + inner_radius], fill=(245, 158, 11, 255)) # Golden Amber
    
    # Draw an "R" in the center
    # Fallback to simple geometric drawing for "R"
    r_color = (255, 255, 255, 255)
    w = max(2, int(size * 0.03))
    r_left = center_x - int(size * 0.08)
    r_top = center_y - int(size * 0.10)
    r_bottom = center_y + int(size * 0.10)
    draw.line([r_left, r_top, r_left, r_bottom], fill=r_color, width=w)
    draw.line([r_left, r_top, r_left + int(size * 0.10), r_top], fill=r_color, width=w)
    draw.line([r_left + int(size * 0.10), r_top, r_left + int(size * 0.10), center_y], fill=r_color, width=w)
    draw.line([r_left, center_y, r_left + int(size * 0.10), center_y], fill=r_color, width=w)
    draw.line([r_left + int(size * 0.02), center_y, r_left + int(size * 0.10), r_bottom], fill=r_color, width=w)

    img.save(os.path.join(icons_dir, f"icon-{size}x{size}.png"))

print("PWA icons generated successfully!")
