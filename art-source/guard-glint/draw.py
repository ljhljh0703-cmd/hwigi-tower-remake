"""Five keyed drawings of a blade deflection, ordinary guard above perfect guard."""
from pathlib import Path
from PIL import Image, ImageDraw

CELL=(38,36)
PIN=(8,28)
WHITE="#fff9dd"
LIGHT="#f7dc99"
GOLD="#d6a665"
BRONZE="#a87850"

def draw_key(i,perfect):
    im=Image.new("RGBA",CELL)
    pen=ImageDraw.Draw(im)
    def shape(colour,*points):
        coords=[(PIN[0]+x,PIN[1]+y) for x,y in points]
        if len(coords)<3: pen.line(coords,fill=colour)
        else: pen.polygon(coords,fill=colour)
    # One continuous cutting edge narrows and breaks into two raised chips.
    # The blade contact stays at the same pivot through the first three drawings.
    if i==0:
        shape(GOLD,(-4,5),(-1,0),(-3,-4),(0,-2),(5,-8),(3,-2),(7,-3),(2,1),(0,4))
        shape(WHITE,(-2,2),(0,-1),(3,-4),(2,-1),(1,1))
        shape(LIGHT,(1,0),(8,-4))
    elif i==1:
        shape(GOLD,(-4,5),(1,-3),(6,-9),(12,-18),(9,-9),(6,-4),(3,0))
        shape(LIGHT,(-2,3),(2,-4),(8,-11),(12,-18),(9,-10),(6,-5))
        shape(WHITE,(-2,2),(1,-3),(7,-9),(5,-4),(2,0))
        shape(WHITE,(-5,0),(-1,-1),(1,-5),(2,-1),(6,-1),(2,1),(0,4),(0,1))
        shape(GOLD,(4,-1),(12,-4),(8,-1))
    elif i==2:
        shape(GOLD,(2,-4),(7,-11),(13,-20),(16,-25),(14,-18),(10,-11),(5,-6))
        shape(LIGHT,(4,-6),(8,-13),(14,-21),(11,-15),(8,-10))
        shape(WHITE,(6,-9),(10,-15),(13,-19),(10,-13))
        shape(GOLD,(6,-3),(12,-6),(14,-6),(9,-3))
        shape(LIGHT,(0,1),(2,-2))
    elif i==3:
        shape(GOLD,(8,-13),(11,-18),(13,-20),(12,-17))
        shape(LIGHT,(14,-21),(18,-27),(17,-24))
        shape(GOLD,(13,-6),(16,-8))
    else:
        shape(GOLD,(18,-25),(20,-28))
        shape(BRONZE,(12,-18),(13,-19))
    if perfect:
        # The short secondary rays separate an exact guard from an ordinary block.
        if i==0:
            shape(WHITE,(0,0),(-2,-8),(1,-3),(2,0))
        elif i==1:
            shape(GOLD,(0,-4),(-2,-15),(1,-10),(2,-5))
            shape(LIGHT,(0,-4),(-1,-12),(1,-8))
            shape(LIGHT,(8,-6),(17,-12),(13,-8))
            shape(WHITE,(-4,1),(-1,0))
        elif i==2:
            shape(LIGHT,(-2,-14),(-3,-20),(-1,-17))
            shape(GOLD,(14,-9),(21,-14),(18,-10))
        elif i==3:
            shape(BRONZE,(-3,-20),(-3,-22))
            shape(LIGHT,(21,-13),(24,-16))
    return im


if __name__=="__main__":
    sheet=Image.new("RGBA",(CELL[0]*5,CELL[1]*2))
    for row in range(2):
        for i in range(5):
            sheet.paste(draw_key(i,bool(row)),(i*CELL[0],row*CELL[1]))
    sheet.save(Path(__file__).resolve().parents[2]/"public/art/guard-glint.png")
