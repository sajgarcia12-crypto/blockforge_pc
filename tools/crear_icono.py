from pathlib import Path
from PIL import Image, ImageDraw

salida = Path("assets")
salida.mkdir(parents=True, exist_ok=True)
imagen = Image.new("RGBA", (256, 256), (17, 19, 38, 255))
d = ImageDraw.Draw(imagen)
# Emblema cúbico violeta original, legible también en tamaños pequeños.
d.polygon([(128, 18), (226, 72), (226, 184), (128, 238), (30, 184), (30, 72)], fill=(91, 34, 190))
d.polygon([(128, 18), (226, 72), (128, 128), (30, 72)], fill=(157, 82, 255))
d.polygon([(30, 72), (128, 128), (128, 238), (30, 184)], fill=(102, 43, 220))
d.polygon([(226, 72), (128, 128), (128, 238), (226, 184)], fill=(67, 30, 153))
d.polygon([(91, 91), (128, 70), (165, 91), (165, 164), (128, 185), (91, 164)], fill=(24, 21, 49))
d.polygon([(108, 100), (128, 89), (148, 100), (128, 112)], fill=(190, 137, 255))
d.polygon([(108, 100), (128, 112), (128, 157), (108, 145)], fill=(117, 66, 222))
d.polygon([(148, 100), (128, 112), (128, 157), (148, 145)], fill=(78, 42, 168))
imagen.save(salida / "blockforge.ico", format="ICO", sizes=[(256,256),(128,128),(64,64),(32,32),(16,16)])
