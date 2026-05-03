from PIL import Image

img = Image.open('frontend/unnamed.png')
print(f'图片尺寸: {img.width} x {img.height}')

# 目测大约18列、13行，算出每格大小
cols = 17
rows = 12
cell_w = img.width  / cols
cell_h = img.height / rows
print(f'估算每格大小: {cell_w:.1f} x {cell_h:.1f}')