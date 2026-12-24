"""Local-only branding. Never fetch images, scripts or fonts from third parties."""
from pathlib import Path
import re
from io import BytesIO


def prepare_brand(cfg, config_dir):
    title = cfg.get("guest_title","").strip()
    color = cfg.get("guest_color","").strip() or "#21744f"
    if not re.fullmatch(r"#[a-fA-F0-9]{6}", color) or len(title)>55 or any(ord(c)<32 for c in title):
        raise ValueError("Invalid title or accent color")
    base = Path(__file__).parent / "brand"
    images = {}
    if cfg.get("custom_logo"):
        from PIL import Image
        logo = Path(config_dir)/"digital_pinpad_logo.png"
        if logo.is_symlink() or not logo.is_file() or logo.stat().st_size>1048576:
            raise ValueError("Invalid logo file")
        with Image.open(logo, formats=["PNG"]) as image:
            if max(image.size)>2048 or image.is_animated:
                raise ValueError("Use a static PNG up to 2048 pixels")
            image = image.convert("RGBA")
            image.info.clear()
            for size in (192,512):
                copy = image.copy()
                copy.thumbnail((size,size))
                icon = Image.new("RGBA",(size,size))
                icon.paste(copy,((size-copy.width)//2,(size-copy.height)//2))
                out = BytesIO()
                icon.save(out,"PNG")
                images[size]=out.getvalue()
    else:
        from PIL import Image
        with Image.open(base/"icon.png") as original:
            out = BytesIO()
            original.resize((192,192), Image.Resampling.LANCZOS).save(out,"PNG")
            images[192] = out.getvalue()
        images[512] = (base/"icon@2x.png").read_bytes()
    return title,color,images
