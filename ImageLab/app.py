import os, json, uuid, csv, io
from datetime import datetime
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from flask import Flask, render_template, request, jsonify, send_from_directory, make_response
from werkzeug.utils import secure_filename

BASE = Path(__file__).resolve().parent
UPLOAD_DIR = BASE / "static" / "uploads"
RESULT_DIR = BASE / "static" / "results"
DATA_DIR = BASE / "data"
HISTORY_FILE = DATA_DIR / "history.json"
for p in (UPLOAD_DIR, RESULT_DIR, DATA_DIR):
    p.mkdir(parents=True, exist_ok=True)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024
app.config["UPLOAD_FOLDER"] = str(UPLOAD_DIR)
ALLOWED = {"png", "jpg", "jpeg", "webp", "bmp"}

def allowed_file(name):
    return "." in name and name.rsplit(".", 1)[1].lower() in ALLOWED

def load_history():
    if HISTORY_FILE.exists():
        try:
            return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
        except Exception:
            return []
    return []

def save_history(items):
    HISTORY_FILE.write_text(json.dumps(items[:100], ensure_ascii=False, indent=2), encoding="utf-8")

def create_samples():
    samples = BASE / "static" / "samples"
    samples.mkdir(exist_ok=True)
    if all((samples / f).exists() for f in ["landscape.png", "city.png", "flower.png", "texture.png"]):
        return
    w, h = 640, 420
    # Landscape
    im = Image.new("RGB", (w,h), (170,210,238)); d=ImageDraw.Draw(im)
    d.rectangle((0,260,w,h), fill=(70,145,180))
    d.polygon([(0,270),(150,90),(300,270)], fill=(70,125,105))
    d.polygon([(190,270),(420,65),(640,270)], fill=(55,105,95))
    d.polygon([(150,90),(190,135),(225,120),(300,270)], fill=(225,230,220))
    d.ellipse((500,35,565,100), fill=(255,220,120))
    d.rectangle((285,190,350,320), fill=(225,220,195))
    d.polygon([(275,200),(318,155),(360,200)], fill=(120,75,55))
    im.save(samples/"landscape.png")
    # City
    im=Image.new("RGB",(w,h),(190,220,242)); d=ImageDraw.Draw(im)
    d.rectangle((0,330,w,h),fill=(90,125,145))
    import random
    random.seed(7)
    for x in range(15,w,70):
        bh=random.randint(100,260); col=random.choice([(90,110,135),(120,135,155),(75,95,120)])
        d.rectangle((x,330-bh,x+48,330),fill=col)
        for wx in range(x+8,x+43,13):
            for wy in range(345-bh,315,28): d.rectangle((wx,wy,wx+5,wy+10),fill=(245,220,145))
    im.save(samples/"city.png")
    # Flower
    im=Image.new("RGB",(w,h),(185,215,175)); d=ImageDraw.Draw(im)
    for cx,cy,r in [(170,170,48),(390,145,58),(500,285,35)]:
        for a in range(0,360,45):
            import math
            px=cx+int(np.cos(np.deg2rad(a))*r*.72); py=cy+int(np.sin(np.deg2rad(a))*r*.72)
            d.ellipse((px-r*.38,py-r*.38,px+r*.38,py+r*.38),fill=(255,220,75))
        d.ellipse((cx-r*.28,cy-r*.28,cx+r*.28,cy+r*.28),fill=(120,75,35))
    d.rectangle((0,350,w,420),fill=(65,125,65))
    im.save(samples/"flower.png")
    # Texture
    arr=np.random.default_rng(4).normal(128,35,(h,w)).clip(0,255).astype("uint8")
    Image.fromarray(arr).convert("RGB").save(samples/"texture.png")

def read_image(path):
    im = Image.open(path).convert("RGB")
    im.thumbnail((1200, 1200))
    return np.asarray(im, dtype=np.float32)

def save_array(arr, name):
    arr = np.clip(arr, 0, 255).astype(np.uint8)
    path = RESULT_DIR / name
    Image.fromarray(arr).save(path, quality=94)
    return "/static/results/" + name

def add_noise(img, noise_type, amount):
    rng = np.random.default_rng(42)
    if noise_type == "gaussian":
        return np.clip(img + rng.normal(0, amount * 255, img.shape), 0, 255)
    if noise_type == "saltpepper":
        out = img.copy()
        p = float(amount)
        mask = rng.random(img.shape[:2])
        out[mask < p/2] = 0
        out[mask > 1-p/2] = 255
        return out
    return img.copy()

def frequency_filter(img, method, d0, order=2):
    # Process each RGB channel independently; DFT -> centered spectrum -> mask -> inverse DFT.
    h, w, _ = img.shape
    yy, xx = np.ogrid[:h, :w]
    dist = np.sqrt((yy - h//2)**2 + (xx - w//2)**2)
    d0 = max(float(d0), 1.0)
    if method == "ideal":
        mask = (dist <= d0).astype(np.float32)
    elif method == "butterworth":
        mask = 1.0 / (1.0 + (dist / d0) ** (2 * max(int(order), 1)))
    else:
        mask = np.exp(-(dist**2) / (2 * d0**2))
    channels=[]
    spectra=[]
    for c in range(3):
        f=np.fft.fftshift(np.fft.fft2(img[:,:,c]))
        filtered=f*mask
        back=np.real(np.fft.ifft2(np.fft.ifftshift(filtered)))
        channels.append(back)
        spectra.append(np.log1p(np.abs(f)))
    result=np.stack(channels,axis=2)
    spectrum=np.mean(np.stack(spectra,axis=2),axis=2)
    spectrum=(spectrum-spectrum.min())/(spectrum.max()-spectrum.min()+1e-8)*255
    mask_img=mask*255
    return np.clip(result,0,255), spectrum, mask_img

def mean_filter(img, kernel):
    # Equivalent to a normalized box/mean kernel, implemented with Pillow for portability.
    pil=Image.fromarray(np.clip(img,0,255).astype(np.uint8))
    # Pillow BoxBlur radius approximates a local mean; use OpenCV when installed for exact k x k.
    try:
        import cv2
        return cv2.blur(np.asarray(pil), (kernel,kernel)).astype(np.float32)
    except Exception:
        return np.asarray(pil.filter(ImageFilter.BoxBlur(kernel//2)), dtype=np.float32)

def metrics(reference, candidate):
    a=np.asarray(reference,dtype=np.float64)
    b=np.asarray(candidate,dtype=np.float64)
    mse=float(np.mean((a-b)**2))
    psnr=99.0 if mse < 1e-12 else 10*np.log10((255.0**2)/mse)
    # Local-window SSIM (Gaussian-weighted), computed on luminance.
    # This is closer to the standard SSIM formulation than a single global statistic.
    gray_a=np.mean(a,axis=2).astype(np.float32)
    gray_b=np.mean(b,axis=2).astype(np.float32)
    gray=np.mean(b,axis=2)
    try:
        import cv2
        mu_a=cv2.GaussianBlur(gray_a,(11,11),1.5)
        mu_b=cv2.GaussianBlur(gray_b,(11,11),1.5)
        sigma_a2=cv2.GaussianBlur(gray_a*gray_a,(11,11),1.5)-mu_a*mu_a
        sigma_b2=cv2.GaussianBlur(gray_b*gray_b,(11,11),1.5)-mu_b*mu_b
        sigma_ab=cv2.GaussianBlur(gray_a*gray_b,(11,11),1.5)-mu_a*mu_b
        c1=(0.01*255)**2; c2=(0.03*255)**2
        ssim_map=((2*mu_a*mu_b+c1)*(2*sigma_ab+c2))/((mu_a*mu_a+mu_b*mu_b+c1)*(sigma_a2+sigma_b2+c2)+1e-12)
        ssim=float(np.mean(ssim_map))
        lap=float(cv2.Laplacian(gray.astype(np.float32),cv2.CV_32F).var())
    except Exception:
        mu_a=float(gray_a.mean()); mu_b=float(gray_b.mean())
        var_a=float(gray_a.var()); var_b=float(gray_b.var())
        cov=float(np.mean((gray_a-mu_a)*(gray_b-mu_b)))
        c1=(0.01*255)**2; c2=(0.03*255)**2
        ssim=float(((2*mu_a*mu_b+c1)*(2*cov+c2))/((mu_a**2+mu_b**2+c1)*(var_a+var_b+c2)+1e-12))
        lap=float(np.var(np.diff(gray,axis=0))) if gray.shape[0] > 1 else 0
    std=float(np.std(gray))
    return {"std":round(std,3),"laplacian":round(lap,3),"psnr":round(float(psnr),3),"ssim":round(float(ssim),4)}

def run_method(reference, source, method, d0=40, order=2, kernel=3):
    if method in ("ideal","gaussian","butterworth"):
        output, spectrum, mask = frequency_filter(source, method, d0, order)
        spectrum_url=save_array(spectrum, f"{uuid.uuid4().hex}_spectrum.png")
        mask_url=save_array(mask, f"{uuid.uuid4().hex}_mask.png")
    else:
        output=mean_filter(source, int(kernel))
        spectrum_url=mask_url=None
    image_url=save_array(output, f"{uuid.uuid4().hex}_result.png")
    return {"image":image_url,"spectrum":spectrum_url,"mask":mask_url,"metrics":metrics(reference,output)}

@app.route("/")
def index():
    create_samples()
    return render_template("index.html")

@app.route("/api/upload", methods=["POST"])
def upload():
    f=request.files.get("image")
    if not f or not f.filename:
        return jsonify(error="Bạn chưa chọn ảnh."),400
    if not allowed_file(f.filename):
        return jsonify(error="Định dạng không hỗ trợ. Hãy chọn PNG, JPG, JPEG, WEBP hoặc BMP."),400
    name=f"{uuid.uuid4().hex}_{secure_filename(f.filename)}"
    path=UPLOAD_DIR/name
    f.save(path)
    try:
        arr=read_image(path)
    except Exception:
        path.unlink(missing_ok=True)
        return jsonify(error="Không thể đọc tệp ảnh."),400
    return jsonify(image="/static/uploads/"+name, width=int(arr.shape[1]), height=int(arr.shape[0]), filename=f.filename)

@app.route("/api/sample/<name>")
def sample(name):
    create_samples()
    if name not in {"landscape.png","city.png","flower.png","texture.png"}:
        return jsonify(error="Ảnh mẫu không tồn tại."),404
    arr=read_image(BASE/"static"/"samples"/name)
    return jsonify(image="/static/samples/"+name,width=int(arr.shape[1]),height=int(arr.shape[0]),filename=name)

@app.route("/api/process", methods=["POST"])
def process():
    data=request.get_json(force=True)
    src=data.get("image","")
    if not src.startswith("/static/"):
        return jsonify(error="Nguồn ảnh không hợp lệ."),400
    path=BASE/src.lstrip("/")
    if not path.exists():
        return jsonify(error="Không tìm thấy ảnh đầu vào."),404
    try:
        clean=read_image(path)
        noise_type=data.get("noise","none")
        amount=float(data.get("noise_amount",0.05))
        noisy=add_noise(clean,noise_type,amount) if noise_type!="none" else clean.copy()
        method=data.get("method","gaussian")
        if method not in {"ideal","gaussian","butterworth","mean"}: method="gaussian"
        d0=float(data.get("d0",40)); order=int(data.get("order",2)); kernel=int(data.get("kernel",3))
        if kernel not in (3,5): kernel=3
        noisy_url=save_array(noisy,f"{uuid.uuid4().hex}_input.png") if noise_type!="none" else src
        result=run_method(clean,noisy,method,d0,order,kernel)
        original_metrics=metrics(clean,clean)
        record={"id":uuid.uuid4().hex[:10],"time":datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
                "filename":data.get("filename","Ảnh đầu vào"),"method":method,"d0":d0,"order":order,"kernel":kernel,
                "metrics":result["metrics"],"image":result["image"]}
        hist=load_history(); hist.insert(0,record); save_history(hist)
        return jsonify(ok=True,original=src,input=noisy_url,output=result["image"],spectrum=result["spectrum"],mask=result["mask"],
                       metrics=result["metrics"],original_metrics=original_metrics,record=record,
                       dimensions={"width":int(clean.shape[1]),"height":int(clean.shape[0])})
    except Exception as e:
        app.logger.exception("Processing failed")
        return jsonify(error=f"Không xử lý được ảnh: {str(e)}"),500

@app.route("/api/batch", methods=["POST"])
def batch():
    data=request.get_json(force=True)
    src=data.get("image","")
    if not src.startswith("/static/") or not (BASE/src.lstrip("/")).exists():
        return jsonify(error="Vui lòng tải ảnh hoặc chọn ảnh mẫu trước."),400
    clean=read_image(BASE/src.lstrip("/"))
    noise_type=data.get("noise","none"); amount=float(data.get("noise_amount",0.05))
    source=add_noise(clean,noise_type,amount) if noise_type!="none" else clean.copy()
    rows=[]
    for method in ["ideal","gaussian","butterworth"]:
        for d0 in [20,40,60,80]:
            out,_,_=frequency_filter(source,method,d0,2)
            rows.append({"method":method,"parameter":f"D₀={d0}","metrics":metrics(clean,out),"image":save_array(out,f"{uuid.uuid4().hex}_batch.png")})
    for k in [3,5]:
        out=mean_filter(source,k)
        rows.append({"method":"mean","parameter":f"{k}×{k}","metrics":metrics(clean,out),"image":save_array(out,f"{uuid.uuid4().hex}_batch.png")})
    hist=load_history()
    batch_id=uuid.uuid4().hex[:10]
    hist.insert(0,{"id":batch_id,"time":datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
                   "filename":data.get("filename","Ảnh đầu vào"),"method":"Thử nghiệm hàng loạt",
                   "d0":"20, 40, 60, 80","metrics":rows[0]["metrics"],"image":None})
    save_history(hist)
    return jsonify(ok=True,rows=rows,batch_id=batch_id)

@app.route("/api/history")
def history():
    return jsonify(items=load_history())

@app.route("/api/history/<record_id>", methods=["DELETE"])
def delete_history(record_id):
    items=[x for x in load_history() if x.get("id")!=record_id]
    save_history(items)
    return jsonify(ok=True)

@app.route("/export/csv")
def export_csv():
    rows=load_history()
    output=io.StringIO()
    writer=csv.writer(output)
    writer.writerow(["Thời gian","Tên ảnh","Phương pháp","D0","Độ lệch chuẩn","Độ sắc nét Laplacian","PSNR (dB)","SSIM"])
    for r in rows:
        m=r.get("metrics",{})
        writer.writerow([r.get("time"),r.get("filename"),r.get("method"),r.get("d0"),
                         m.get("std"),m.get("laplacian"),m.get("psnr"),m.get("ssim")])
    resp=make_response("\ufeff"+output.getvalue())
    resp.headers["Content-Type"]="text/csv; charset=utf-8"
    resp.headers["Content-Disposition"]="attachment; filename=ImageLab_history.csv"
    return resp

@app.route("/static/results/<path:filename>")
def result_file(filename):
    return send_from_directory(RESULT_DIR,filename)

if __name__ == "__main__":
    create_samples()
    app.run(host="127.0.0.1",port=5000,debug=True)
