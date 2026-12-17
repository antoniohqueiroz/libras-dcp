import math, cairocffi as cairo
from PIL import Image
S = 1024
surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, S, S); c = cairo.Context(surf)
def rr(x, y, w, h, r):
    c.new_sub_path(); c.arc(x+w-r, y+r, r, -math.pi/2, 0); c.arc(x+w-r, y+h-r, r, 0, math.pi/2)
    c.arc(x+r, y+h-r, r, math.pi/2, math.pi); c.arc(x+r, y+r, r, math.pi, 3*math.pi/2); c.close_path()
# fundo vermelho Setup
rr(32, 32, S-64, S-64, 200); c.set_source_rgb(0xB7/255, 0, 3/255); c.fill()
# mão em "L" (configuração de mão da letra L), branca
c.set_source_rgb(1, 1, 1)
def capsula(cx, base, topo, larg, ang=0):
    c.save(); c.translate(cx, base); c.rotate(math.radians(ang)); rr(-larg/2, -(base-topo), larg, (base-topo)+larg/2, larg/2); c.fill(); c.restore()
L = 122
px, py, pw, ph = 196, 500, 400, 300
rr(px, py, pw, ph, 110); c.fill()
for i in range(3):                              # três dedos dobrados
    rr(px + i*(L-28), py - 58, L-34, 150, (L-34)/2); c.fill()
capsula(px + pw - L/2, py + 80, 215, L)
capsula(px + pw - 40, py + 196, py + 196 - 270, L, 90)
surf.write_to_png('icone_1024.png')
im = Image.open('icone_1024.png')
im.resize((256, 256), Image.LANCZOS).save('../app/icone.png')
im.save('../app/icone.ico', sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
# folha de conferência
prev = Image.new('RGB', (620, 280), (40, 42, 48)); x = 12
for s in (256, 128, 64, 48, 32, 16):
    t = im.resize((s, s), Image.LANCZOS); prev.paste(t, (x, 12), t); x += s + 12
prev.save('icone_previa.png')
