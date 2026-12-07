from pathlib import Path
from PIL import Image, ImageDraw

folder=Path(__file__).resolve().parent/"v15-device-snapshots"
prefix="20261207T132006_"
names=[]
for attempt in (2,5,9):
    base=prefix+"%02d"%attempt
    candidates=sorted(folder.glob(base+"_transfer_*_escape_*.jpg"))
    latest_by_transfer={}
    for path in candidates:
        parts=path.stem.split("_")
        transfer=int(parts[3]); step=int(parts[5])
        if transfer not in latest_by_transfer or step>latest_by_transfer[transfer][0]:
            latest_by_transfer[transfer]=(step,path)
    names.extend(path for _,path in latest_by_transfer.values())
    names.append(folder/(base+"_result.jpg"))
cols,w,h,label_h=3,480,270,24
rows=(len(names)+cols-1)//cols
sheet=Image.new("RGB",(cols*w,rows*(h+label_h)),"white")
draw=ImageDraw.Draw(sheet)
for i,path in enumerate(names):
    image=Image.open(path).convert("RGB"); image.thumbnail((w,h))
    x,y=(i%cols)*w,(i//cols)*(h+label_h)
    sheet.paste(image,(x,y)); draw.text((x+3,y+h+3),path.name,fill="black")
out=folder.parent/"v15-failure-contact.jpg"
sheet.save(out,quality=90)
print(out,len(names),sheet.size)
