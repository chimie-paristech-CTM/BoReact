from PIL import Image
import os 

img = Image.open(r"BoReact\ui\icons\BoReact_logo.png")

# Windows icons usually include multiple sizes
img.save(
    "app.ico",
    format="ICO",
    sizes=[(16,16), (32,32), (48,48), (64,64), (128,128), (256,256)]
)
