# 独立验证：小地图视野扇形纠偏，最多6次转镜头、一次400毫秒短步。
import os,time,json,traceback,math
import cv2,numpy as np
from ascript.android import action,screen
from ascript.android.screen import Ocr
root=os.path.dirname(__file__)
rows=[]
def observe(label):
    screen.cache(False)
    img=screen.capture_cv()
    cv2.imwrite(os.path.join(root,label+".png"),img)
    hsv=cv2.cvtColor(img,cv2.COLOR_BGR2HSV)
    gray=cv2.cvtColor(img,cv2.COLOR_BGR2GRAY)
    # 只观察实测小地图中心外的灰色视野扇形；不把角色、队友图标作为镜头朝向。
    angles=[]
    for degree in range(360):
        values=[]
        for radius in range(20,31):
            x=round(124+math.cos(math.radians(degree))*radius)
            y=round(113+math.sin(math.radians(degree))*radius)
            values.append(55<=gray[y,x]<=160 and hsv[y,x,1]<=25)
        if sum(values)>=7:
            angles.append(degree)
    heading=None
    spread=None
    if len(angles)>=20:
        sx=sum(math.cos(math.radians(a)) for a in angles)
        sy=sum(math.sin(math.radians(a)) for a in angles)
        heading=math.degrees(math.atan2(sy,sx))%360
        spread=(sx*sx+sy*sy)**.5/len(angles)
        if spread<.8 or len(angles)>125:
            heading=None
    crop=img[48:174,49:199]
    blue,green,red=cv2.split(crop)
    mask=((red>=210)&(green>=180)&(blue<=235)&(green.astype("int16")-blue>=18)).astype("uint8")*255
    contours=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[-2]
    targets=[]
    for contour in contours:
        x,y,w,h=cv2.boundingRect(contour)
        area=cv2.contourArea(contour)
        if 10<=w<=20 and 10<=h<=20 and .75<=w/float(h)<=1.3 and 35<=area<=200:
            tx=x+(w-1)/2.+49; ty=y+(h-1)/2.+48
            if math.hypot(tx-124,ty-113)>13:
                targets.append((tx,ty))
    target=targets[0] if len(targets)==1 else None
    desired=math.degrees(math.atan2(target[1]-113,target[0]-124))%360 if target else None
    error=(desired-heading+180)%360-180 if desired is not None and heading is not None else None
    result=dict(label=label,heading=heading,desired=desired,error=error,fan_samples=len(angles),
                spread=spread,target=target,target_pixels=math.hypot(target[0]-124,target[1]-113) if target else None,
                stage=[r.text for r in Ocr.mlkitocr_v2(rect=[145,142,365,215]) or []])
    rows.append(result);print("MINIMAP",json.dumps(result,ensure_ascii=False))
    return result
try:
    scans=0
    aligned=False
    for i in range(16):
        state=observe("recover_%02d"%i)
        error=state["error"]
        if state["target"] is None:
            print("TARGET_UNCERTAIN_STOP");break
        if error is None:
            if scans>=10:
                print("SEARCH_LIMIT_STOP");break
            # 只转镜头找回扇形，累计最多10次；没有方向时禁止角色位移。
            action.slide(640,210,760,210,dur=300);time.sleep(.5)
            scans+=1;continue
        if abs(error)<=12:
            print("MINIMAP_RECOVERED_ALIGNED",scans)
            aligned=True;break
        delta=round(max(20,min(120,abs(error)*3.5)))
        action.slide(640,210,640+(delta if error>0 else -delta),210,dur=300);time.sleep(.5)
    if aligned:
        # 方向已确认后，仅走几个短步验证是否接近目标；最多8次，总测试限时45秒。
        for i in range(8):
            stage=[r.text for r in Ocr.mlkitocr_v2(rect=[145,142,365,215]) or []]
            if any("解锁" in text for text in stage):
                print("MINIMAP_TRANSFER_REACHED");break
            state=observe("approach_%02d"%i)
            if state["error"] is None or abs(state["error"])>20:
                print("APPROACH_DIRECTION_UNCERTAIN_STOP");break
            action.slide(209,553,209,453,dur=600);time.sleep(.4)
        observe("approach_final")
except Exception:
    print("MINIMAP_ERROR",traceback.format_exc())
finally:
    with open(os.path.join(root,"recovery_results.json"),"w",encoding="utf-8") as stream:json.dump(rows,stream,ensure_ascii=False)
    print("MINIMAP_DONE")
