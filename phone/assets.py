import zipfile,hashlib
from pathlib import Path
from PIL import Image,ImageDraw
root=Path(__file__).resolve().parent
app=root/"build/flutter/app/app.zip"
if app.parent.is_dir():
    with zipfile.ZipFile(app,"w",zipfile.ZIP_DEFLATED) as z:
        for name in ("main.py","library.py","identity.py"):
            z.write(root/"src"/name,name)
    app.with_suffix(".zip.hash").write_text(hashlib.sha256(app.read_bytes()).hexdigest())
im=Image.new("RGB",(512,512),"#141129")
draw=ImageDraw.Draw(im)
for i in range(380):
    t=i/380
    draw.line((66,i+66,445,i+66),fill=(int(132+118*t),int(135-25*t),int(255-62*t)))
draw.polygon([(255,116),(289,219),(394,256),(289,291),(255,396),(222,291),(118,256),(222,219)],fill="white")
draw.polygon([(362,112),(373,141),(400,152),(373,163),(362,191),(351,163),(324,152),(351,141)],fill="white")
im.save(root/"archive.ico")
for f in (root/"build/flutter/android/app/src/main/res").glob("mipmap-*/ic_launcher.png"):
    size=Image.open(f).size
    im.resize(size,Image.Resampling.LANCZOS).save(f)
