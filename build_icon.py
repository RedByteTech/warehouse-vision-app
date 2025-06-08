#!/usr/bin/env python3
"""
Simple script to generate an application icon for RedByteAi.

This creates a basic icon file (icon.ico) in the build_data directory.
The icon is a simple camera image with the text 'RB' for RedByteAi.
"""

import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

def create_icon():
    """Create a simple application icon."""
    # Create build_data directory if it doesn't exist
    data_dir = Path("build_data")
    data_dir.mkdir(exist_ok=True)
    
    # Icon sizes to generate
    sizes = [16, 32, 48, 64, 128, 256]
    
    # Create base image (largest size)
    base_size = max(sizes)
    base_img = Image.new('RGBA', (base_size, base_size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(base_img)
    
    # Draw a camera shape
    bg_color = (24, 118, 210)  # Blue
    fg_color = (255, 255, 255)  # White
    
    # Camera body
    draw.rectangle(
        [(base_size * 0.15, base_size * 0.3), 
         (base_size * 0.85, base_size * 0.7)], 
        fill=bg_color, 
        width=0
    )
    
    # Camera lens
    center_x, center_y = base_size / 2, base_size / 2
    radius = base_size * 0.2
    draw.ellipse(
        [(center_x - radius, center_y - radius), 
         (center_x + radius, center_y + radius)], 
        fill=fg_color, 
        outline=bg_color, 
        width=2
    )
    
    # Camera top
    draw.rectangle(
        [(base_size * 0.35, base_size * 0.2), 
         (base_size * 0.65, base_size * 0.3)], 
        fill=bg_color, 
        width=0
    )
    
    # Text
    try:
        font = ImageFont.truetype("arial.ttf", int(base_size * 0.15))
    except IOError:
        # Fallback to default font if Arial not available
        font = ImageFont.load_default()
    
    text = "RB"
    text_width, text_height = draw.textbbox((0, 0), text, font=font)[2:4]
    text_x = (base_size - text_width) / 2
    text_y = (base_size - text_height) / 2
    draw.text((text_x, text_y), text, font=font, fill=(0, 0, 0))
    
    # Generate different sizes
    icons = []
    for size in sizes:
        icon = base_img.resize((size, size), Image.LANCZOS)
        icons.append(icon)
    
    # Save as ICO file
    icon_path = data_dir / "icon.ico"
    icons[0].save(
        icon_path, 
        format='ICO', 
        sizes=[(size, size) for size in sizes],
        append_images=icons[1:]
    )
    
    print(f"Icon created at: {icon_path.absolute()}")
    return icon_path

if __name__ == "__main__":
    icon_path = create_icon()
    print(f"Icon file: {icon_path}")
    print("To use this icon in the executable, run the build script:")
    print("  python build_exe.py --onefile") 