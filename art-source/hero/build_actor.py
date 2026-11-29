"""Export the CC0 Fantasy Warrior or a manually edited Aseprite file to the game."""
from pathlib import Path
import argparse
import json
import math
import shutil
import struct
import tempfile
import zlib
import numpy as np
from PIL import Image
from vendor_frames import LAYERS, SIZE, POSES, TIMES, render

HERE = Path(__file__).resolve().parent
GAME = HERE.parents[1]

def vec(point):
    return np.asarray(point, dtype=float)

def axis(first, second):
    delta = second - first
    return delta / np.linalg.norm(delta)

def save_ase(frames,names,file):
    def p(fmt,*vals):return struct.pack("<"+fmt,*vals)
    def st(s):
        data=s.encode();return p("H",len(data))+data
    def chunk(tag,b):return p("IH",len(b)+6,tag)+b
    packed=[]
    for i,(pose,layers) in enumerate(zip(names,frames)):
        blocks=[]
        if i==0:
            for n in LAYERS:blocks.append(chunk(0x2004,p("6HB",3,0,0,0,0,0,255)+bytes(3)+st(n)))
            tags=p("H",len(names))+bytes(8)
            for j,n in enumerate(names):tags+=p("HHBH",j,j,0,0)+bytes(6)+bytes([170,148,109,0])+st(n)
            blocks.append(chunk(0x2018,tags))
        for j,n in enumerate(LAYERS):
            im=layers[n];bb=im.getbbox()
            if bb:
                cel=im.crop(bb)
                blocks.append(chunk(0x2005,p("HhhBHh",j,bb[0],bb[1],255,2,0)+bytes(5)+p("HH",*cel.size)+zlib.compress(cel.tobytes(),9)))
        raw=b"".join(blocks)
        packed.append(p("IHHH",16+len(raw),0xf1fa,len(blocks),TIMES[i])+bytes(2)+p("I",len(blocks))+raw)
    raw=b"".join(packed)
    header=p("I5HIH",128+len(raw),0xa5e0,len(names),*SIZE,32,1,100)+bytes(12)+p("HBBhhHH",0,1,1,0,0,0,0)
    file.write_bytes(header.ljust(128,b"\0")+raw)


def write_json(file,data):
    file.write_text(json.dumps(data,ensure_ascii=False,indent=2,default=lambda x:int(x))+"\n",encoding="utf-8")


def bake(dest, edited=None):
    dest.mkdir(parents=True,exist_ok=True)
    meta={"size":list(SIZE),"pivot":[36,57],"layers":LAYERS,"poses":{}}
    if edited:
        from read_keys import read_keys
        source_meta=json.loads((HERE/"hero.json").read_text(encoding="utf-8"))
        frames=read_keys(edited, list(POSES), LAYERS, SIZE)
    contacts={}; layers_by_key={}; atlas=Image.new("RGBA",(520,60 * math.ceil(len(POSES) / 5)))
    for i,(name,p) in enumerate(POSES.items()):
        if edited:
            layers=frames[name]
            final=Image.new("RGBA", SIZE)
            for layer in layers.values():
                final.alpha_composite(layer)
            params=source_meta["poses"][name]
            tip=tuple(params["tip"]) if params["tip"] is not None else None
            if (tip and not layers["Sword"].getpixel(tip)[3]) or final.getbbox()[3]!=57:
                raise ValueError(f"{name}: check sword tip metadata and ground at y=57")
        else:
            layers,final,params=render(name,p)
        layers_by_key[name]=layers
        params["rect"]=[(i%5)*104,(i//5)*60,104,60]
        meta["poses"][name]=params
        atlas.alpha_composite(final,tuple(params["rect"][:2]))
        final.save(dest/f"hero-{name}.png")
        if name in ("guard-brace","guard-middle","guard-low","hit"):
            rows=[]
            tip=vec(params["tip"]); grip=vec(params["grip"]);u=axis(grip,tip)
            for y in range(1,57):
                for x in range(103,-1,-1):
                    if not final.getpixel((x,y))[3]:continue
                    if name=="hit":
                        if any(layers[k].getpixel((x,y))[3] for k in ("Coat","Head","Legs")) and not any(layers[k].getpixel((x,y))[3] for k in ("Sword","Sword arm","Fingers")):
                            rows.append([x,y])
                    elif (vec((x,y))-grip)@u>=3 and layers["Sword"].getpixel((x,y))[3]:
                        rows.append([x,y])
                    break
            assert rows,name
            contacts[name]=rows
        if name in ("guard-middle","guard-low"):
            partdir=dest/"guard-parts"/name;partdir.mkdir(parents=True,exist_ok=True)
            for layer,im in layers.items():im.save(partdir/f"{layer}.png")
    atlas.save(dest/"hero-atlas.png")
    write_json(dest/"hero.json",meta);write_json(dest/"hero-contact-rows.json",contacts)
    if edited:
        shutil.copyfile(edited, dest/"hero.aseprite")
    else:
        save_ase(layers_by_key.values(),list(POSES),dest/"hero.aseprite")
    print("Baked",len(POSES),"poses; attack tip",meta["poses"]["attack"]["tip"])


def parry_actor_rows(art):
    # The golem counter is a separate precomposed exchange with its own
    # weapon contacts. Keep its two approach drawings paired with those contacts.
    golem_approach={pose: render("golem-counter-"+pose, spec)[1]
                    for pose,spec in (("attack-prepare",("Attack2",0,0)),("step",("Run",0,0)))}
    sequences={
        "parry":[("idle",0),("guard-lift",1),("guard",3),("guard",6),("guard-lift",11),
                 ("guard-brace",15),("guard",13),("guard",6),("recover",3),("idle",0),
                 ("idle",0),("idle",0),("guard-brace",13),("guard",10)],
        "counter":[("guard",0),("attack-prepare",0),("guard-lift",0),("step",0),("step",3),
                   ("attack",0),("attack-follow",0),("idle",0)]}
    for sequence, keys in sequences.items():
        file=art/f"golem-{sequence}.png"
        with Image.open(file) as source:
            atlas=source.convert("RGBA")
        assert atlas.height==88 and atlas.width%72==0
        for index in range(atlas.width//72):
            pose,dx=keys[min(index,len(keys)-1)]
            if sequence=="counter" and pose in golem_approach:
                actor=golem_approach[pose].resize((76,44),Image.Resampling.NEAREST)
            else:
                with Image.open(art/f"hero-{pose}.png") as image:
                    actor=image.resize((76,44),Image.Resampling.NEAREST)
            cell=Image.new("RGBA",(72,44))
            cell.alpha_composite(actor,(-8+dx,-2))
            atlas.paste(cell,(index*72,0))
        atlas.save(file)


def install(dest):
    art=GAME/"public/art"
    for pose in POSES:shutil.copyfile(dest/f"hero-{pose}.png",art/f"hero-{pose}.png")
    for filename in ("hero-atlas.png","hero.aseprite","hero.json"):
        shutil.copyfile(dest/filename,HERE/filename)
    for key in ("guard-middle","guard-low"):
        for layer in LAYERS:
            shutil.copyfile(dest/"guard-parts"/key/f"{layer}.png",HERE.parent/"hero-guards"/key/f"{layer}.png")
    shutil.copyfile(dest/"hero-contact-rows.json",GAME/"src/hero-contact-rows.json")
    meta=json.loads((dest/"hero.json").read_text(encoding="utf-8"))
    rows=json.loads((dest/"hero-contact-rows.json").read_text(encoding="utf-8"))
    guard=meta["poses"]["guard-brace"]
    blade_mid=(vec(guard["guard"])+vec(guard["tip"]))/2
    block=min(rows["guard-brace"],key=lambda p:np.linalg.norm(vec(p)-blade_mid))
    chest=min(rows["hit"],key=lambda p:abs(p[1]-(meta["poses"]["hit"]["hip"][1]-4)))
    write_json(GAME/"src/hero-geometry.json",{"pivot":meta["pivot"],"swordTip":meta["poses"]["attack"]["tip"],
                                           "attackTopPad":0,"stepSwordTip":meta["poses"]["step"]["tip"],
                                           "descendSwordTip":meta["poses"]["attack-descend"]["tip"],
                                           "poolGuard":block,"poolHit":chest})
    parry_actor_rows(art)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("out",type=Path,nargs="?")
    parser.add_argument("--install",action="store_true")
    parser.add_argument("--parry-only",action="store_true")
    parser.add_argument("--edited",type=Path,help="export the edited layered Aseprite file using hero.json anchors")
    args=parser.parse_args()
    if args.parry_only:
        parry_actor_rows(GAME/"public/art")
    elif args.out:
        bake(args.out,args.edited)
        if args.install:install(args.out)
    elif args.install:
        with tempfile.TemporaryDirectory() as temp:
            bake(Path(temp),args.edited)
            install(Path(temp))
    else:parser.error("Choose an output directory or --install.")
