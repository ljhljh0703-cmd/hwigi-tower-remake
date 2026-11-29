"""Map the original CC0 Fantasy Warrior cells to right-facing combat keys."""
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
import math

from PIL import Image, ImageDraw

SIZE = (104, 60)
PIVOT = (36, 57)
LAYERS = ["Rear arm", "Mantle", "Legs", "Coat", "Head", "Sword", "Sword arm", "Fingers"]
IDLES = ["idle", "idle-01", "idle-02", "idle-03", "idle-breathe", "idle-05", "idle-06", "idle-07", "idle-08", "idle-09"]
# Sheet, zero-based frame, rotation of the original blade in degrees counterclockwise.
POSES = {key: ("Idle", i, 0) for i, key in enumerate(IDLES)}
POSES.update({
    "guard-lift": ("Run", 3, 34), "guard": ("Attack3", 7, 66),
    "guard-brace": ("Attack3", 7, 88), "guard-middle": ("Attack3", 7, 42),
    "guard-low": ("Attack3", 7, -6), "attack-prepare": ("Attack3", 3, 0),
    "step": ("Attack3", 2, 39), "attack-descend": ("Attack3", 5, 6), "attack": ("Attack3", 7, 0),
    "attack-follow": ("Attack3", 7, -8), "hit": ("Take hit", 1, 0),
    "recover": ("Take hit", 2, 0), "fall": ("Death", 4, 0), "down": ("Death", 6, 0),
})
TIMES = [115] * 10 + [55,60,65,65,65,45,26,20,55,90,100,115,120,480]
STEEL = {(210,221,247), (127,137,160)}
HAIR_FACE = {(188,178,194), (212,207,215), (205,199,188), (139,124,94), (158,143,114), (241,235,245)}
CLOAK_TRIM = {(165,166,155), (214,223,216), (51,79,108)}
LEATHER = {(65,31,34), (76,37,44), (81,57,58), (102,76,78), (47,22,24), (52,21,16)}
SPARK = (45,255,243)
HERE = Path(__file__).resolve().parent
# Keep the two live silhouettes as complete drawings, including the artist's
# own hand and weapon. The older composite keys remain available in the atlas.
DIRECT_CROPS = {'attack-prepare':26, 'attack':45}
BODY_OFFSETS = {'step':14, 'attack-descend':0}


@lru_cache(maxsize=None)
def sheet(name):
    with ZipFile(HERE / "Fantasy-Warrior.zip") as source:
        return Image.open(BytesIO(source.read(f"Fantasy Warrior/Sprites/{name}.png"))).convert("RGBA")


def source_cell(spec):
    name, index, _ = spec
    im = sheet(name)
    full = im.crop((162 * index, 0, 162 * (index + 1), 162))
    # All selected cels are on the original ground line, y=101. Retain the native pixel grid.
    return full.crop((45, 44, 149, 104))


def rotate_part(part, pivot, target, angle):
    # Inverse rigid transform on pixel centers. Sample straight into the final
    # cel so the tip is never clipped by an intermediate rotated rectangle.
    radians=math.radians(angle); c=math.cos(radians); s=math.sin(radians)
    ox,oy=(n+.5 for n in pivot); tx,ty=(n+.5 for n in target)
    return part.transform(SIZE, Image.Transform.AFFINE,
                          (c,-s,ox-c*tx+s*ty, s,c,oy-s*tx-c*ty),Image.Resampling.NEAREST)


@lru_cache(maxsize=1)
def contact_blade():
    cell=source_cell(('Attack3',7,0))
    # Rotate on one common canvas. Per-pose affine offsets can otherwise
    # choose a different nearest sample for thin edge pixels at shallow angles.
    blade=Image.new('RGBA',(240,180))
    for y in range(SIZE[1]):
        for x in range(SIZE[0]):
            pixel=cell.getpixel((x,y))
            if pixel[:3] in STEEL: blade.putpixel((112-57+x,92-43+y),pixel)
    return blade


def take_part(body, x_ranges):
    part=Image.new('RGBA',SIZE)
    for y,(left,right) in x_ranges.items():
        for x in range(left,right+1):
            part.putpixel((x,y),body.getpixel((x,y)))
            body.putpixel((x,y),(0,0,0,0))
    return part


def higher_body(body):
    # Lift the middle of the native fifth cel into the passage. Keep both toes
    # painted on the artist's ground row while the body transfers its weight.
    out=Image.new('RGBA',SIZE)
    marks=[(0,6,-5),(29,35,-5),(38,43,-3),(46,48,-1),(56,56,0),(59,59,0)]
    for (y0,a0,x0),(y1,a1,x1) in zip(marks,marks[1:]):
        for y in range(y0,y1+1):
            p=(y-y0)/(y1-y0); a=round(a0+(a1-a0)*p); dx=round(x0+(x1-x0)*p)
            out.paste(body.crop((0,a,SIZE[0],a+1)),(dx,y))
    return out


def striking_cell(name,spec):
    left=45-BODY_OFFSETS[name]+spec[1]*162
    body=sheet(spec[0]).crop((left,44,left+SIZE[0],44+SIZE[1]))
    for y in range(body.height):
        for x in range(body.width):
            color=body.getpixel((x,y))[:3]
            if color in STEEL or color==SPARK:
                body.putpixel((x,y),(0,0,0,0))
    posed_arm=Image.new('RGBA',SIZE)
    if name=='step':
        # Keep a visible sleeve to the left of the face. The elbow lifts and
        # the brown glove passes above the hair before moving out in front.
        glove=take_part(body,{6+i:(26,x) for i,x in enumerate([32,31,31,30,30,29,29])})
        upper=take_part(body,{13+i:(26,x) for i,x in enumerate([28,28,29,30,30,30,30,31,31,32])})
        posed_arm.alpha_composite(rotate_part(upper,(31,23),(31,23),-20))
        posed_arm.alpha_composite(rotate_part(glove,(27,13),(31,12),-65))
        root=(40,12)
    elif name=='attack-descend':
        # Attack3 #5 supplies the lifted rear hem, split boots, twisting torso
        # and face. Re-articulate its upper sleeve and glove at their two joints.
        upper=take_part(body,{y:(x,57) for y,x in enumerate([47,47,48,48,48,50,51,52],34)})
        glove=take_part(body,{y:(x,62) for y,x in enumerate([53,54,54,56,57,58],42)})
        body=higher_body(body)
        # The bent elbow remains below the wrist. The leading hand is still at
        # brow height as the steel turns down, before the arm opens at contact.
        posed_arm.alpha_composite(rotate_part(upper,(47,34),(42,28),34))
        posed_arm.alpha_composite(rotate_part(glove,(54,41),(51,30),106))
        # Repaint the seam under the articulated shoulder and the fold exposed
        # between the old hand and the flying cape.
        for p in [(43,30),(43,31)]: body.putpixel(p,(36,47,33,255))
        body.putpixel((36,26),(51,79,108,255))
        # Turn the leading fold out of the light with the shadow already used
        # by Attack3. Keep the artist's flying hem and its jagged outer pixels.
        fold=Image.new('1',SIZE)
        ImageDraw.Draw(fold).polygon([(7,28),(13,31),(23,34),(29,34),(38,29),(35,34),
                                     (31,36),(26,37),(18,35),(12,32)],fill=1)
        for y in range(28,38):
            for x in range(7,39):
                if fold.getpixel((x,y)) and body.getpixel((x,y))[:3]==(51,79,108):
                    body.putpixel((x,y),(52,55,76,255))
        root=(54,21)
    body.alpha_composite(posed_arm)
    rotated=contact_blade().rotate(spec[2],Image.Resampling.NEAREST,center=(112.5,92.5))
    x,y=112-root[0],92-root[1]
    body.alpha_composite(rotated.crop((x,y,x+SIZE[0],y+SIZE[1])))
    return body,root,posed_arm


def render(name, spec):
    posed_arm=None
    if name in DIRECT_CROPS:
        x=162*spec[1]+DIRECT_CROPS[name]
        cell=sheet(spec[0]).crop((x,44,x+SIZE[0],44+SIZE[1]))
    elif name in BODY_OFFSETS:
        cell,root,posed_arm=striking_cell(name,spec)
    else:
        cell=source_cell(spec)
    layers = {layer: Image.new("RGBA", SIZE) for layer in LAYERS}
    points = [(x, y) for y in range(60) for x in range(104) if cell.getpixel((x,y))[:3] in STEEL]
    if name not in BODY_OFFSETS and points:
        # The windup carries the blade behind the hand; other selected blades face forward.
        root = max(points) if name == "attack-prepare" else min(points)
    elif name not in BODY_OFFSETS:
        root = None
    for y in range(60):
        for x in range(104):
            pixel = cell.getpixel((x,y))
            color = pixel[:3]
            if not pixel[3] or color == SPARK:
                continue
            if color in STEEL:
                layer = "Sword"
            elif posed_arm is not None and posed_arm.getpixel((x,y))[3]:
                layer = 'Fingers' if math.dist((x,y),root)<3 else 'Sword arm'
            elif name=='attack-descend' and color in ((51,79,108),(52,55,76)):
                layer = 'Mantle'
            elif color in HAIR_FACE:
                layer = "Head"
            elif color in CLOAK_TRIM:
                layer = "Mantle"
            elif root and math.dist((x,y), root) <= 2.5:
                layer = "Fingers"
            elif color in LEATHER:
                if y >= 48:
                    layer = "Legs"
                elif root and math.dist((x,y), root) < 10:
                    layer = "Sword arm"
                else:
                    layer = "Rear arm"
            else:
                layer = "Coat"
            layers[layer].putpixel((x,y),pixel)
    if root and spec[2] and name not in BODY_OFFSETS:
        layers["Sword"] = layers["Sword"].rotate(spec[2], Image.Resampling.NEAREST, center=(root[0]+.5,root[1]+.5))
    final = Image.new("RGBA",SIZE)
    for part in layers.values():
        final.alpha_composite(part)
    tip = None
    if root:
        blade = layers["Sword"]
        blade_pixels = [(x,y) for y in range(60) for x in range(104) if blade.getpixel((x,y))[3]]
        tip = max(blade_pixels,key=lambda p:math.dist(p,root))
    assert final.getbbox()[3] == 57, (name,final.getbbox())
    meta = {"source":spec[0], "sourceFrame":spec[1], "bladeRotation":spec[2], "foot":list(PIVOT),
            "grip":list(root) if root else None, "guard":list(root) if root else None,
            "tip":list(tip) if tip else None, "hip":[36,33]}
    if name in BODY_OFFSETS: meta['sourceOffsetX']=BODY_OFFSETS[name]
    if name in BODY_OFFSETS or name=='attack-follow':
        meta['bladeSource']={'sheet':'Attack3','frame':7,'grip':[57,43]}
    if name in DIRECT_CROPS:
        meta['sourceCrop']=[DIRECT_CROPS[name],44,*SIZE]
        meta['wholeDrawing']=True
    return layers, final, meta
