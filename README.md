# Video Analyzer

A simple full-stack video analysis tool that:

* Ingests local files, MJPEG/HTTP, RTSP, and webcam sources
* Captures periodic frames and runs object detection using Ultralytics YOLO (`yolov8n`)
* Serves live previews (MJPEG) and static frames
* Provides a stream-specific chat interface that answers questions constrained to the latest analysis
* Includes an FFmpeg-based proxy endpoint to handle streams OpenCV cannot open directly

##  Demo Video

[![Video Analyzer Demo](https://img.youtube.com/vi/ZPR5uuBoApw/hqdefault.jpg)](https://www.youtube.com/watch?v=ZPR5uuBoApw)
Direct link: [https://www.youtube.com/watch?v=ZPR5uuBoApw](https://www.youtube.com/watch?v=ZPR5uuBoApw)

## Repository Layout

* `backend/` — FastAPI server that handles capture, YOLO detection, and chat
* `frontend/` — React UI to add streams, view live preview/analysis, and chat

**Quick paths**

* Backend entry: `backend/main.py`
* Frontend entry: `frontend/src/App.js`

## Requirements

* Python 3.10+ (recommended)
* FFmpeg on `PATH` (optional but recommended for RTSP/HTTP camera proxy)
* Node.js (for the frontend dev server)

## Installation

### Backend

```bash
python -m pip install -r backend/requirements.txt
```

> The project expects a small Ultralytics YOLO model file `yolov8n.pt` in `backend/`.
> The `requirements.txt` pins the main packages used.

### Frontend

```bash
cd frontend
npm install
```

Start the React app:

```bash
npm start
```



## Running the Backend

From the repository root:

```bash
cd backend
conda activate venv/
python main.py
```

## Notes

* The chat is experimental; it’s constrained to the latest analysis but may still hallucinate.
* The FFmpeg proxy endpoint is provided to open streams that OpenCV cannot read directly.


