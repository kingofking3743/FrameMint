"""Four shots with aspect-aware framing, motion graphics and local MP4 encoding."""
from functools import lru_cache
from pathlib import Path
import math
import os
import subprocess
import tempfile
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from music import soundtrack
from vision import prepare

FPS = 24
SIZES = {'9:16':(720,1280), '1:1':(960,960), '16:9':(1280,720)}
STYLES = ('mist', 'night', 'peach')


@lru_cache(maxsize=96)
def font(size, latin=False):
    windows = Path(os.getenv("WINDIR", "C:/Windows")) / "Fonts"
    files = ([windows/"arialbd.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"] if latin else [])
    files += [os.getenv("FRAMEMINT_FONT"), windows/"msyhbd.ttc",
              "/System/Library/Fonts/PingFang.ttc",
              "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
              "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"]
    for f in files:
        if f and Path(f).is_file():
            return ImageFont.truetype(str(f), size)
    raise ValueError("缺少中文字体，请设置 FRAMEMINT_FONT")


def backdrop(size, style, color, shot):
    w,h = size
    k = min(size)
    wide = w > h
    cx = (.70 if wide else .5) + (.11 if shot == 1 else 0)
    cy = .49 if wide else .54
    y,x = np.mgrid[:h,:w].astype('f')
    x /= w
    y /= h
    glow = np.exp(-((x-cx)**2*4 + (y-cy+.05)**2*5))
    ramp = np.clip(.53*glow + .3*(1-y)+.14*np.sin(7*x+5*y+shot),0,1)
    tint = np.array(color, dtype='f')
    if style == "night":
        low, high = (9,13,24), tint*.32 + [25,32,46]
        ink,accent = "#f6f9ff","#bae1fc"
    elif style == "peach":
        low, high = (238,150,107), (255,246,216)
        ink,accent = "#462118","#912f15"
    else:
        low, high = tint*.23 + [148,156,165], (252,253,255)
        ink,accent = "#152332","#37587a"
    bg = Image.fromarray(np.uint8(np.clip(np.array(low)+(np.array(high)-low)*ramp[:,:,None],0,255)))
    d = ImageDraw.Draw(bg,'RGBA')
    # A halo and a low plinth give the cutout a stage.
    for scale in [.41,.425] if shot != 1 else [.61]:
        r = int(k*scale)
        d.ellipse((cx*w-r,cy*h-r,cx*w+r,cy*h+r),outline=(255,255,255,85),width=max(1,k//360))
    if shot in (0,3):
        floor = h*(.865 if wide else .817)
        d.ellipse((cx*w-.47*k,floor-.039*k,cx*w+.47*k,floor+.058*k),fill=(255,255,255,28))
        d.ellipse((cx*w-.47*k,floor-.049*k,cx*w+.47*k,floor+.043*k),
                  fill=(255,255,255,48),outline=(255,255,255,96),width=2)
        shadow = Image.new('L',size)
        ImageDraw.Draw(shadow).ellipse((cx*w-.22*k,floor-.024*k,cx*w+.22*k,floor+.024*k),fill=122)
        bg.paste((9,11,25),mask=shadow.filter(ImageFilter.GaussianBlur(.019*k)))
    return bg,ink,accent


def copy_layer(size, shot, opts, ink, accent):
    w,h = size
    wide = w>h
    k = min(size)
    layer = Image.new('RGBA',size)
    draw = ImageDraw.Draw(layer)
    x = int(w*(.074 if wide or shot==1 else .5))
    anchor = 'lm' if wide or shot == 1 else 'mm'
    y = int(h*(.43 if wide else (.143 if shot!=1 else .153)))
    titles = [opts['name'] or "好物登场", "细节近赏", opts['tagline'] or "换个角度看", opts['name'] or "心动之选"]
    labels = ["THE EDIT", "IN DETAIL", "PERSPECTIVE", "DISCOVER"]
    limit = int(w*(.35 if wide else .86))
    def label(s, pos, px, col, latin=False):
        face = font(round(px), latin)
        if face.getlength(s) > limit:
            face = font(max(12,int(px*limit/face.getlength(s))), latin)
        draw.text((x,round(pos)),s,font=face,fill=col,anchor=anchor)
    label("0%d   /   %s"%(shot+1,labels[shot]),y-k*.087,k*.023,accent,True)
    label(titles[shot],y,k*(.092 if not wide else .076),ink)
    if shot==3:
        cta = opts['cta'] or "即刻探索"
        face = font(round(.037*k))
        length = int(face.getlength(cta)+.105*k)
        left = x if wide else (w-length)//2
        center = int(y+.15*k if wide else .91*h)
        draw.rounded_rectangle((left,center-.043*k,left+length,center+.043*k),radius=int(.05*k),fill=ink)
        draw.text((left+length//2,center),cta,font=face,anchor='mm',fill='#112032' if ink=='#f6f9ff' else 'white')
    elif shot!=1 and opts['name'] and shot==0 and opts['tagline']:
        label(opts['tagline'],y+k*.088,k*.032,accent)
    return layer


def shot_frames(item, shot, opts, size, count):
    im, color, status = item
    w,h = size
    wide = w>h
    k = min(size)
    bg,ink,accent = backdrop(size,opts['style'],color,shot)
    copy = copy_layer(size,shot,opts,ink,accent)
    base = min(w*(.47 if wide else .83)/im.width, h*(.66 if wide else .535)/im.height)
    flat = status == "原图"
    if flat:
        rounded = Image.new('L',im.size)
        ImageDraw.Draw(rounded).rounded_rectangle((0,0,im.width-1,im.height-1),radius=int(min(im.size)*.045),fill=255)
        im = im.copy()
        im.putalpha(rounded)
    # Premultiply alpha once to avoid dark fringes on scaled contours.
    im = im.convert('RGBa')
    for i in range(count):
        p = i/(count-1)
        ease = 1-(1-p)**3
        frame = bg.copy()
        x = .70 if wide else .5
        y = .51 if wide else .536
        if shot==0:
            scale = .88 + .10*ease+.035*p
            y += (1-ease)*.037
        elif shot==1:
            scale = (1.22 if flat else 1.83) + .24*p
            x = .79 if wide else .58-.15*p
            y = (.67 if wide else .79)-.14*p
            if not flat and im.width > im.height:
                x += .18-.33*p
        elif shot==2:
            scale = 1.06-.14*ease
            x += .08*(.5-p)
            y += .018*math.cos(p*math.pi)
        else:
            scale = .92+.064*ease
        sw,sh = max(1,int(base*im.width*scale)),max(1,int(base*im.height*scale))
        obj = im.resize((sw,sh), Image.Resampling.BILINEAR)
        if shot==2 and not flat:
            obj = obj.rotate(-10+14*ease, resample=Image.Resampling.BILINEAR,expand=True)
        obj = obj.convert('RGBA')
        pos = (round(w*x-obj.width/2),round(h*y-obj.height/2))
        if shot == 1:
            # Keep a clear text area even with landscape product photos.
            cut = max(0,round((.46*w-pos[0]) if wide else (.25*h-pos[1])))
            if cut:
                obj = obj.crop((cut,0,obj.width,obj.height) if wide else (0,cut,obj.width,obj.height))
                pos = (pos[0]+cut,pos[1]) if wide else (pos[0],pos[1]+cut)
        frame.paste(obj,pos,obj)
        rise = max(0,1-i/11)**3
        if rise:
            letters = copy.copy()
            letters.putalpha(copy.getchannel('A').point(lambda a: int(a*(1-rise))))
            frame.paste(letters,(0,int(k*.047*rise)),letters)
        else:
            frame.paste(copy,(0,0),copy)
        yield frame


def render(images, opts, target, progress=lambda n, detail:None, stopped=lambda:False):
    progress(1, "正在分析图片")
    items = []
    for j,data in enumerate(images):
        if stopped():
            raise InterruptedError
        items.append(prepare(data, opts['cutout']))
        progress(3+int(9*(j+1)/len(images)), "正在提取商品主体")
    size = SIZES[opts['ratio']]
    duration = opts['duration']
    count = FPS*duration//4
    with tempfile.TemporaryDirectory() as td:
        cmd = [imageio_ffmpeg.get_ffmpeg_exe(),'-v','error','-y','-f','rawvideo',
               '-pix_fmt','rgb24','-s','%dx%d'%size,'-r',str(FPS),'-i','pipe:0']
        if opts['music']:
            audio = Path(td)/'music.wav'
            soundtrack(audio,duration,opts['style'])
            cmd += ['-i', str(audio),'-c:a','aac','-b:a','128k']
        cmd += ['-threads','4','-c:v','libx264','-preset','veryfast','-crf','17',
                '-pix_fmt','yuv420p','-movflags','+faststart',str(target)]
        with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                              creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)) as proc:
            try:
                last = None
                for shot in range(4):
                    item = items[shot%len(items)]
                    for i,frame in enumerate(shot_frames(item,shot,opts,size,count)):
                        if stopped():
                            raise InterruptedError
                        if i < 8 and last is not None:
                            frame = Image.blend(last,frame,(i+1)/8)
                        proc.stdin.write(frame.tobytes())
                        if i%4==0:
                            progress(12+int(85*(shot*count+i)/(4*count)),f"正在合成镜头 {shot+1} / 4")
                    last = frame
                proc.stdin.close()
                progress(98,"封装 MP4")
                if proc.wait(timeout=60):
                    raise RuntimeError("编码器异常")
            except BaseException:
                proc.kill()
                raise
    return [item[2] for item in items]
