"""Contact sheet of an animation:  python3 sheet.py <dir> <clip> <views> <frames> <out.png> [cols]
Tiles <dir>/<clip>_<view>_fNNN.png (one cell per frame, the views of a frame side by side, or stacked if the first view is wide),
labels each cell and saves a 256-colour PNG (small, < 1 MB)."""
import sys
from PIL import Image, ImageDraw

d, clip, views, frames, out = sys.argv[1], sys.argv[2], sys.argv[3].split(','), [int(x) for x in sys.argv[4].split(',')], sys.argv[5]
cols = int(sys.argv[6]) if len(sys.argv) > 6 else 4
cells = []
for f in frames:
    ims = [Image.open('%s/%s_%s_f%03d.png' % (d, clip, v, f)).convert('RGB') for v in views]
    vert = len(ims) > 1 and ims[0].size[0] > 1.6 * ims[0].size[1]   # wide view: stack the views
    if vert:
        w = max(i.size[0] for i in ims); h = sum(i.size[1] for i in ims)
    else:
        w = sum(i.size[0] for i in ims); h = max(i.size[1] for i in ims)
    c = Image.new('RGB', (w, h), 'white'); x = y = 0
    for i in ims:
        c.paste(i, (x, y))
        if vert:
            y += i.size[1]
        else:
            x += i.size[0]
    ImageDraw.Draw(c).text((6, 4), '%s  frame %d  (t = %.2f s)' % (clip, f, f / 30.0), fill=(0, 0, 0))
    cells.append(c)
cw, ch = cells[0].size
rows = (len(cells) + cols - 1) // cols
W = Image.new('RGB', (cw * cols + 2 * (cols - 1), ch * rows + 2 * (rows - 1)), (255, 255, 255))
for k, c in enumerate(cells):
    W.paste(c, ((k % cols) * (cw + 2), (k // cols) * (ch + 2)))
W.quantize(256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(out, optimize=True)
print('sheet', out, W.size)
