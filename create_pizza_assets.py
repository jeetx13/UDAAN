from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
import math

OUT = Path("assets/props")
OUT.mkdir(parents=True, exist_ok=True)
S = 700
CENTER = (S // 2, S // 2)
R = 285

def point(angle_deg, radius=R):
    a = math.radians(angle_deg)
    return (CENTER[0] + radius * math.cos(a), CENTER[1] + radius * math.sin(a))

def make_pizza(denominator=1, highlighted=None, filename="pizza_whole.png"):
    if highlighted is None:
        highlighted = list(range(denominator))
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    # soft shadow and crust
    d.ellipse((CENTER[0]-R-12, CENTER[1]-R+2, CENTER[0]+R+12, CENTER[1]+R+26), fill=(65, 35, 20, 65))
    d.ellipse((CENTER[0]-R-10, CENTER[1]-R-10, CENTER[0]+R+10, CENTER[1]+R+10), fill=(155, 75, 25, 255))
    d.ellipse((CENTER[0]-R, CENTER[1]-R, CENTER[0]+R, CENTER[1]+R), fill=(245, 174, 55, 255))
    inner = R - 23
    d.ellipse((CENTER[0]-inner, CENTER[1]-inner, CENTER[0]+inner, CENTER[1]+inner), fill=(255, 218, 112, 255))
    # cheese base
    d.ellipse((CENTER[0]-inner+10, CENTER[1]-inner+10, CENTER[0]+inner-10, CENTER[1]+inner-10), fill=(255, 225, 132, 255))
    # toppings, deterministic positions
    toppings = [(-125,-130),(-25,-170),(100,-125),(165,-20),(120,105),(5,155),(-120,115),(-175,5),(-20,-20),(55,45),(-75,55),(20,-95)]
    for idx,(dx,dy) in enumerate(toppings):
        if dx*dx+dy*dy < (inner-45)**2:
            rr=25
            d.ellipse((CENTER[0]+dx-rr,CENTER[1]+dy-rr,CENTER[0]+dx+rr,CENTER[1]+dy+rr), fill=(190,35,35,255), outline=(125,30,25,255), width=5)
            d.ellipse((CENTER[0]+dx-8,CENTER[1]+dy-8,CENTER[0]+dx+7,CENTER[1]+dy+7), fill=(235,90,70,255))
    # slice sectors: start at top, clockwise
    step = 360 / denominator
    for i in range(denominator):
        start = -90 + i*step
        end = start + step
        if i not in highlighted:
            # pale overlay on unselected pieces
            mask = Image.new("L",(S,S),0)
            md = ImageDraw.Draw(mask)
            md.pieslice((CENTER[0]-inner,CENTER[1]-inner,CENTER[0]+inner,CENTER[1]+inner), start=start, end=end, fill=175)
            pale = Image.new("RGBA",(S,S),(255,255,255,0))
            pale.putalpha(mask)
            im = Image.alpha_composite(im,pale)
        if denominator > 1:
            d = ImageDraw.Draw(im)
            p1=point(start,inner)
            p2=point(end,inner)
            d.line([CENTER,p1], fill=(255,250,225,255), width=9)
            d.line([CENTER,p2], fill=(255,250,225,255), width=9)
    # outer edge
    d=ImageDraw.Draw(im)
    d.ellipse((CENTER[0]-R,CENTER[1]-R,CENTER[0]+R,CENTER[1]+R), outline=(125,55,20,255), width=10)
    im.save(OUT/filename)

make_pizza(1,[0],"pizza_whole.png")
make_pizza(2,[0],"pizza_half.png")
make_pizza(3,[0],"pizza_third.png")
make_pizza(6,[0,1,2],"pizza_sixths.png")

# Individual triangular slice, transparent
im=Image.new("RGBA",(520,430),(0,0,0,0)); d=ImageDraw.Draw(im)
d.polygon([(55,350),(455,350),(255,45)],fill=(245,174,55,255),outline=(130,55,20,255),width=12)
d.polygon([(85,330),(425,330),(255,85)],fill=(255,220,115,255),outline=(190,110,35,255),width=5)
for x,y in [(210,250),(300,250),(255,175)]:
    d.ellipse((x-22,y-22,x+22,y+22),fill=(190,35,35,255),outline=(120,25,25,255),width=4)
im.save(OUT/"pizza_slice.png")

# Simple plate
im=Image.new("RGBA",(600,420),(0,0,0,0)); d=ImageDraw.Draw(im)
d.ellipse((30,40,570,380),fill=(80,55,40,45))
d.ellipse((25,20,575,360),fill=(245,247,255,255),outline=(70,80,115,255),width=12)
d.ellipse((95,75,505,305),fill=(255,255,255,255),outline=(190,195,210,255),width=8)
im.save(OUT/"plate.png")

print("Created exact fraction pizza assets:")
for name in ["pizza_whole.png","pizza_half.png","pizza_third.png","pizza_sixths.png","pizza_slice.png","plate.png"]:
    print(f" - {OUT/name}")
