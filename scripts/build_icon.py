"""Draw the Centurion icon (an original crested helmet) and write privacy_guardian/data/centurion.ico.

Run from the repository root: python scripts/build_icon.py [preview.png]
Standard library only; every size is drawn from the same shapes and stored as PNG inside the .ico.
"""
import math
from pathlib import Path
import struct
import sys
import zlib

# Every size Windows asks for at 100% to 200% scaling, so none has to be stretched from another.
SIZES=(16,20,24,30,32,36,40,48,60,64,72,96,128,256)
SMALL=48  # Up to this size a simpler drawing with edges on whole pixels is used, so it stays crisp.
ICON=Path(__file__).resolve().parents[1]/'privacy_guardian/data/centurion.ico'

def color(text):return tuple(int(text[i:i+2],16) for i in (1,3,5))
BG,EDGE,CREST,BRISTLE,STEEL,BAND=map(color,('#24252B','#B79CFF','#9E84F2','#7C63CF','#E9E3FF','#B79CFF'))

def rounded(x,y,left,top,right,bottom,r):
    dx=max(left+r-x,0,x-(right-r));dy=max(top+r-y,0,y-(bottom-r))
    return left<=x<=right and top<=y<=bottom and dx*dx+dy*dy<=r*r

def polygon(x,y,points):
    inside=False
    for (ax,ay),(bx,by) in zip(points,points[1:]+points[:1]):
        if (ay>y)!=(by>y) and x<ax+(y-ay)*(bx-ax)/(by-ay):inside=not inside
    return inside

CHEEK=[(23,61),(42,61),(42,71),(38,89),(29,85),(23,73)]

def sample(x,y,size):
    """RGBA of one point on a 100 by 100 canvas."""
    if not rounded(x,y,2,2,98,98,22):return (0,0,0,0)
    if not rounded(x,y,4,4,96,96,20):return EDGE+(255,)
    paint=BG
    radius=math.hypot(x-50,y-57);angle=math.degrees(math.atan2(57-y,x-50))
    if 31<=radius<=46 and 14<=angle<=166:
        paint=BRISTLE if size>=48 and (angle-14)%19>15.5 else CREST
    if rounded(x,y,45,22,55,34,2):paint=BAND
    if y<=56 and math.hypot(x-50,y-56)<=27:paint=STEEL
    if rounded(x,y,19,53,81,63,4):paint=BAND
    if polygon(x,y,CHEEK) or polygon(100-x,y,CHEEK):paint=STEEL
    return paint+(255,)

def small(size):
    """The same helmet for small sizes: no outline or bristles, a clear gap under the crest, straight edges on whole pixels."""
    middle=size/2;base=round(size*.56)
    outer=size*.47;inner=size*.32;dome=inner-max(1,round(size*.07))
    band=max(2,round(size*.11));half=round(size*.33)
    gap=max(1,round(size*.09));cheek=max(2,round(size*.19))
    left=round(middle)-half;right=round(middle)+half
    foot=size-max(1,round(size*.08));notch=max(1,round(size*.07))
    def point(x,y):
        px=x*size/100;py=y*size/100
        if not rounded(x,y,0,0,100,100,18):return (0,0,0,0)
        paint=BG
        radius=math.hypot(px-middle,py-base)
        if inner<=radius<=outer and py<=base-size*.07:paint=CREST
        if py<=base and radius<=dome:paint=STEEL
        if left<=px<right and base<=py<base+band:paint=BAND
        if base+band<=py<foot:
            for start,end,side in ((round(middle)-gap-cheek,round(middle)-gap,0),(round(middle)+gap,round(middle)+gap+cheek,1)):
                corner=px<start+notch if side==0 else px>=end-notch
                if start<=px<end and not (corner and py>=foot-notch):paint=STEEL
        return paint+(255,)
    return point

def draw(size):
    n=8 if size<=SMALL else 4;rows=[]
    point=small(size) if size<=SMALL else lambda x,y:sample(x,y,size)
    for py in range(size):
        row=bytearray()
        for px in range(size):
            total=[0,0,0,0]
            for sy in range(n):
                for sx in range(n):
                    r,g,b,a=point((px+(sx+.5)/n)*100/size,(py+(sy+.5)/n)*100/size)
                    total[0]+=r*a;total[1]+=g*a;total[2]+=b*a;total[3]+=a
            alpha=total[3]
            row.extend([round(v/alpha) if alpha else 0 for v in total[:3]]+[round(alpha/(n*n))])
        rows.append(bytes(row))
    return rows

def png(rows,width):
    def chunk(tag,data):return struct.pack('>I',len(data))+tag+data+struct.pack('>I',zlib.crc32(tag+data))
    header=struct.pack('>IIBBBBB',width,len(rows),8,6,0,0,0)
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',header)+chunk(b'IDAT',zlib.compress(b''.join(b'\0'+r for r in rows),9))+chunk(b'IEND',b'')

def ico(images):
    offset=6+16*len(images);entries=b''
    for size,data in images:
        entries+=struct.pack('<BBBBHHII',size%256,size%256,0,0,1,32,len(data),offset);offset+=len(data)
    return struct.pack('<HHH',0,1,len(images))+entries+b''.join(data for _,data in images)

def preview(drawn):
    """Small sizes at real size (dark and light strips) and enlarged pixel for pixel."""
    width=760;height=330;canvas=[[color('#17181C' if y<250 else '#F3F3F3')+(255,) for _ in range(width)] for y in range(height)]
    def paste(rows,left,top,zoom=1):
        for y in range(len(rows)*zoom):
            row=rows[y//zoom]
            for x in range(len(row)//4*zoom):
                r,g,b,a=row[4*(x//zoom):4*(x//zoom)+4];under=canvas[top+y][left+x]
                canvas[top+y][left+x]=tuple((c*a+u*(255-a))//255 for c,u in zip((r,g,b),under))+(255,)
    paste(drawn[128],20,56)
    left=170
    for size,zoom in ((16,8),(24,6),(32,5)):
        paste(drawn[size],left,40,zoom);left+=size*zoom+30
    for middle in (222,290):
        left=170
        for size in (16,20,24,32,48):
            paste(drawn[size],left,middle-size//2);left+=size+30
    return png([bytes(v for pixel in row for v in pixel) for row in canvas],width)

def main():
    drawn={size:draw(size) for size in SIZES}
    ICON.write_bytes(ico([(size,png(drawn[size],size)) for size in SIZES]))
    if len(sys.argv)>1:Path(sys.argv[1]).write_bytes(preview(drawn))

if __name__=='__main__':main()
