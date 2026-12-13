"""Contact sheet: python3 sheet.py <dir> <clip> <views> <frames> <out.png> [cols]"""
import sys, glob
from PIL import Image, ImageDraw
d, anim, views, frames, out = sys.argv[1], sys.argv[2], sys.argv[3].split(','), [int(x) for x in sys.argv[4].split(',')], sys.argv[5]
ims = [[Image.open('%s/%s_%s_f%03d.png' % (d, anim, v, f)) for v in views] for f in frames]
cols = int(sys.argv[6]) if len(sys.argv) > 6 else 1
w = sum(im.size[0] for im in ims[0]); h = max(im.size[1] for im in ims[0])
rows = (len(frames) + cols - 1) // cols
W = Image.new('RGB', (w * cols, h * rows), 'white')
for i, row in enumerate(ims):
    x = (i % cols) * w; y = (i // cols) * h
    for im in row:
        W.paste(im, (x, y)); x += im.size[0]
    ImageDraw.Draw(W).text(((i % cols) * w + 8, y + 6), '%s frame %d' % (anim, frames[i]), fill=(0, 0, 0))
W.save(out)
