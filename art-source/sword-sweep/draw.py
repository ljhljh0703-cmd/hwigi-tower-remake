"""Rasterise four contact-and-fade cels behind the finished attack pose."""
from math import hypot
from pathlib import Path
from PIL import Image, ImageDraw

CELL = 64
PIN = (59, 52)  # live tip of hero-attack, in cell coordinates
STEEL = (66, 99, 124, 165)
BLUE = (102, 153, 174, 224)
EDGE = (171, 217, 224, 246)
HOT = (237, 248, 235, 255)

# The outside edge passes forward of the fist and turns down to the blade.
PATH = ((-56, -39), (-29, -54), (7, -32), (0, 0))

def edge(t):
    # Leave the final few source pixels clear so the blue arc and silver tip
    # keep independent silhouettes on both mobile viewport sizes.
    t *= .95
    a,b,c,d = PATH
    s = 1 - t
    pos = [s**3*a[i] + 3*s*s*t*b[i] + 3*s*t*t*c[i] + t**3*d[i] for i in (0, 1)]
    tangent = [s*s*(b[i]-a[i]) + 2*s*t*(c[i]-b[i]) + t*t*(d[i]-c[i]) for i in (0, 1)]
    length = hypot(*tangent)
    return pos, (-tangent[1] / length, tangent[0] / length)

# Time along the edge, distance inward from it. Each change of width is an
# intentional cut into the silhouette. Unpainted space separates trailing ink.
def ribbon(draw, colour, knots):
    outer, inner = [], []
    for i in range(len(knots)-1):
        ta, oa, ia = knots[i]
        tb, ob, ib = knots[i+1]
        for step in range(9):
            u = step / 8
            pos, normal = edge(ta + (tb-ta)*u)
            for pixels, offset in ((outer, oa+(ob-oa)*u), (inner, ia+(ib-ia)*u)):
                pixels.append(tuple(round(PIN[j]+pos[j]+normal[j]*offset) for j in (0, 1)))
    draw.polygon(outer + list(reversed(inner)), fill=colour)

def key(index):
    im = Image.new('RGBA', (CELL,CELL))
    d = ImageDraw.Draw(im)
    def band(colour,*points): ribbon(d,colour,points)
    if index==0:
        band(STEEL,(0,0,0),(.17,0,2),(.37,0,5),(.58,0,10),(.74,0,14),(.88,0,8),(1,0,0))
        band(BLUE,(.10,0,0),(.29,0,2),(.49,0,5),(.67,0,9),(.76,0,11),(.89,0,6),(.99,0,0))
        band(EDGE,(.18,0,0),(.41,0,2),(.60,0,5),(.77,0,8),(.89,0,5),(1,0,0))
        band(HOT,(.41,0,0),(.62,0,2),(.77,0,5),(.86,0,4),(.96,0,1),(.99,0,0))
        band(BLUE,(.18,5,5),(.31,6,8),(.42,8,9),(.51,11,11))
        band(EDGE,(.55,13,13),(.66,16,17),(.72,17,17))
    elif index==1:
        band(STEEL,(.12,0,0),(.39,0,2),(.56,0,5),(.72,0,9),(.84,0,8),(.94,0,4),(1,0,0))
        band(BLUE,(.25,0,0),(.47,0,2),(.65,0,5),(.79,0,7),(.9,0,5),(1,0,0))
        band(EDGE,(.42,0,0),(.65,0,3),(.80,0,5),(.9,0,3),(.98,0,0))
        band(HOT,(.58,0,0),(.78,0,2),(.87,0,3),(.94,0,1),(.98,0,0))
        band(BLUE,(.54,9,9),(.65,11,12),(.74,12,12))
    elif index==2:
        band(STEEL,(.33,1,1),(.46,0,2),(.56,0,0))
        band(BLUE,(.58,0,0),(.75,0,3),(.86,0,5),(.94,0,2),(1,0,0))
        band(EDGE,(.71,0,0),(.84,0,2),(.93,0,2),(.98,0,0))
    else:
        band(STEEL,(.74,1,1),(.83,0,1),(.86,0,0))
        band(BLUE,(.92,0,0),(.96,0,1),(1,0,0))
    return im

if __name__=='__main__':
    game = Path(__file__).resolve().parents[2]
    sheet=Image.new('RGBA',(CELL*4,CELL))
    for i in range(4): sheet.paste(key(i),(i*CELL,0))
    sheet.save(game/'public/art/sword-sweep.png')
