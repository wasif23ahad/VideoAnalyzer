from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel
from transformers import AutoTokenizer, AutoModelForCausalLM
from ultralytics import YOLO
from PIL import Image
from collections import Counter
import cv2, threading, time, os, base64, io, subprocess, shlex

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # relaxed for local dev
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# LLM + YOLO
tokenizer = AutoTokenizer.from_pretrained("microsoft/DialoGPT-medium")
model = AutoModelForCausalLM.from_pretrained("microsoft/DialoGPT-medium")
yolo_model = YOLO("yolov8n.pt")

class StreamRequest(BaseModel):
    url: str
    name: str

class ChatRequest(BaseModel):
    query: str
    stream_id: int

streams = {}  # id -> {name,url,analysis,frame_path,running,_monitor_thread}

def build_candidates(src):
    c = [src]
    if isinstance(src, str):
        if "://" not in src:
            if not src.startswith("file://"):
                fwd = src.replace("\\", "/")
                c += [f"file://{fwd}", f"file:///{fwd}"]
            try:
                ab = os.path.abspath(src)
                if ab != src:
                    c.append(ab)
            except Exception:
                pass
        elif src.startswith(("http://", "https://")):
            base = src.rstrip("/")
            c += [base, base + "/mjpeg", base + "/video", base + "/stream", base + "/video.cgi"]
    return c

def normalize_source(u: str):
    u = (u or "").strip()
    if u == "0" or u.lower() == "camera":
        return 0
    if u.startswith("file://"):
        p = u[7:]
        while p.startswith("/"):
            p = p[1:]
        return p
    return u

def open_capture(candidates):
    for c in candidates:
        cap = cv2.VideoCapture(c)
        if cap is not None and cap.isOpened():
            # warm up a bit
            for _ in range(3):
                ret, frame = cap.read()
                if ret and frame is not None:
                    return cap, c
                time.sleep(0.2)
        try:
            cap.release()
        except Exception:
            pass
    return None, None

def detect_frame(frame):
    results = yolo_model(frame)
    detected = []
    for res in results:
        for box in res.boxes:
            if float(box.conf) > 0.5:
                cls = int(box.cls)
                detected.append(f"{yolo_model.names[cls]} ({float(box.conf):.2f})")
    return f"Detected objects: {', '.join(detected)}" if detected else "No objects detected in frame"

def save_frame(stream_id, frame):
    path = f"frame_{stream_id}.jpg"
    cv2.imwrite(path, frame)
    streams[stream_id]["frame_path"] = path
    return path

def analyze_stream(stream_id, url):
    cap, _ = open_capture(build_candidates(url))
    if not cap:
        streams[stream_id]["analysis"] = "Failed to open stream"
        return
    ret, frame = cap.read()
    if not ret or frame is None:
        streams[stream_id]["analysis"] = "No frame available"
    else:
        save_frame(stream_id, frame)
        streams[stream_id]["analysis"] = detect_frame(frame)
    try:
        cap.release()
    except Exception:
        pass

def monitor_stream(stream_id, url, interval=5):
    streams[stream_id]["running"] = True
    while streams.get(stream_id, {}).get("running"):
        cap, _ = open_capture(build_candidates(url))
        if cap:
            ret, frame = cap.read()
            if ret and frame is not None:
                save_frame(stream_id, frame)
                streams[stream_id]["analysis"] = detect_frame(frame)
            try:
                cap.release()
            except Exception:
                pass
        time.sleep(interval)

@app.post("/add_stream")
def add_stream(request: StreamRequest):
    src = normalize_source(request.url)
    stream_id = len(streams) + 1
    streams[stream_id] = {"name": request.name, "url": src, "analysis": "Analyzing..."}
    analyze_stream(stream_id, src)

    t = threading.Thread(target=monitor_stream, args=(stream_id, src, 5), daemon=True)
    streams[stream_id]["_monitor_thread"] = t
    t.start()

    created = {
        "id": stream_id,
        "name": streams[stream_id]["name"],
        "analysis": streams[stream_id]["analysis"],
        "url": streams[stream_id]["url"],
    }
    if "frame_path" in streams[stream_id]:
        created["frame_url"] = f"/frame/{stream_id}"
    return created

@app.get("/streams")
def get_streams():
    out = []
    for sid, v in streams.items():
        item = {"id": sid, "name": v.get("name"), "analysis": v.get("analysis")}
        if "frame_path" in v:
            item["frame_url"] = f"/frame/{sid}"
        out.append(item)
    return out

@app.get("/frame/{stream_id}")
def get_frame(stream_id: int):
    v = streams.get(stream_id)
    if not v or "frame_path" not in v:
        raise HTTPException(status_code=404, detail="Frame not found")
    return FileResponse(v["frame_path"], media_type="image/jpeg")

@app.post("/chat")
def chat_query(request: ChatRequest):
    if request.stream_id not in streams:
        raise HTTPException(status_code=404, detail="Stream not found")
    analysis = streams[request.stream_id].get("analysis", "")

    def parse_detected(text):
        if "detected objects" not in text.lower():
            return []
        _, rest = text.split(":", 1)
        return [p.split("(")[0].strip() for p in rest.split(",") if p.strip()]

    q = (request.query or "").strip().lower()
    detected = parse_detected(analysis)

    if "how many" in q or "number of" in q or q.startswith("how many"):
        target = next((obj for obj in ["person", "people", "car", "cat", "dog"] if obj in q), None)
        if target:
            count = sum(1 for d in detected if d.lower().startswith(target.rstrip("s")))
            return {"response": f"Detected {count} {target}(s) in the latest frame."}
        if detected:
            c = Counter([d.lower() for d in detected])
            return {"response": "Counts: " + ", ".join(f"{k}: {v}" for k, v in c.items())}
        return {"response": "No objects detected in the latest analysis."}

    if any(kw in q for kw in ["what", "describe", "tell me about", "summary", "about the video"]):
        return {"response": f"Based on the latest analysis: {analysis}"}

    prompt = (
        "You must answer ONLY from the provided analysis.\n"
        f"Analysis:\n{analysis}\nQUESTION: {request.query}\n"
        "Answer concisely using only information present in the analysis. "
        "If not in the analysis, reply: I don't know based on the analysis."
    )
    try:
        inputs = tokenizer(prompt + tokenizer.eos_token, return_tensors="pt")
        outputs = model.generate(
            inputs.input_ids, max_new_tokens=100, pad_token_id=tokenizer.eos_token_id, do_sample=False
        )
        decoded = tokenizer.decode(outputs[0], skip_special_tokens=True)
        response_text = decoded.replace(prompt, "").strip() or f"Based on the latest analysis: {analysis}"
        low = response_text.lower()
        if any(x in low for x in ["i think", "probably", "maybe", "guess", "wife"]):
            response_text = f"Based on the latest analysis: {analysis}"
        return {"response": response_text}
    except Exception as e:
        return {"response": f"Sorry, I encountered an error: {e}"}

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/reset")
def reset_all():
    for sid, v in list(streams.items()):
        v["running"] = False
        p = v.get("frame_path")
        if p and os.path.exists(p):
            try:
                os.remove(p)
            except Exception:
                pass
    streams.clear()
    return {"status": "ok", "message": "All streams and frames cleared"}

@app.get("/probe")
def probe_source(src: str):
    tried = []
    for c in build_candidates(src):
        tried.append(c)
        cap = cv2.VideoCapture(c)
        opened = cap is not None and cap.isOpened()
        if opened:
            ok, frame = cap.read()
            cap.release()
            if ok and frame is not None:
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                img = Image.fromarray(rgb)
                img.thumbnail((640, 360))
                buf = io.BytesIO()
                img.save(buf, format="JPEG")
                b64 = base64.b64encode(buf.getvalue()).decode("ascii")
                return {"opened": True, "candidate": c, "tried": tried, "thumbnail_b64": b64}
    return {"opened": False, "tried": tried}

@app.get("/ffmpeg_proxy")
def ffmpeg_proxy(src: str | None = None, stream_id: int | None = None):
    if stream_id is not None:
        v = streams.get(stream_id)
        if not v:
            raise HTTPException(status_code=404, detail="Stream id not found")
        src = v.get("url")
    if not src:
        if streams:
            first_id = next(iter(streams))
            src = streams[first_id]["url"]
        else:
            raise HTTPException(status_code=400, detail="No source provided and no streams available")
    cmd = f'ffmpeg -i "{src}" -f mjpeg -q:v 5 -'

    def gen():
        try:
            proc = subprocess.Popen(shlex.split(cmd), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"ffmpeg spawn failed: {e}")
        boundary = b"--frame\r\nContent-Type: image/jpeg\r\n\r\n"
        try:
            while True:
                chunk = proc.stdout.read(1024)
                if not chunk:
                    break
                yield boundary + chunk + b"\r\n"
        finally:
            try:
                proc.kill()
            except Exception:
                pass

    return StreamingResponse(gen(), media_type="multipart/x-mixed-replace; boundary=frame")

@app.get("/mjpeg")
def mjpeg_stream(src: str | None = None, stream_id: int | None = None):
    if stream_id is not None:
        v = streams.get(stream_id)
        if not v:
            raise HTTPException(status_code=404, detail="Stream id not found")
        src = v.get("url")
    if not src:
        if streams:
            first_id = next(iter(streams))
            src = streams[first_id]["url"]
        else:
            raise HTTPException(status_code=400, detail="No source provided and no streams available")

    def frame_generator(source):
        cap, _ = open_capture(build_candidates(source))
        if not cap:
            # fallback: last saved frame for this source
            for sid, v in streams.items():
                if v.get("url") == source and "frame_path" in v and os.path.exists(v["frame_path"]):
                    with open(v["frame_path"], "rb") as f:
                        chunk = f.read()
                    yield (b"--frame\r\nb"
                           b"Content-Type: image/jpeg\r\n\r\n" + chunk + b"\r\n")
            return
        try:
            while True:
                ret, frame = cap.read()
                if not ret:
                    try:
                        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    except Exception:
                        pass
                    continue
                ok, jpg = cv2.imencode(".jpg", frame)
                if not ok:
                    continue
                yield (b"--frame\r\n"
                       b"Content-Type: image/jpeg\r\n\r\n" + jpg.tobytes() + b"\r\n")
        finally:
            try:
                cap.release()
            except Exception:
                pass

    return StreamingResponse(frame_generator(src), media_type="multipart/x-mixed-replace; boundary=frame")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
