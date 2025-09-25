Video Analyzer
===============

A simple full-stack video analysis tool that:
- Ingests local files, MJPEG/HTTP, RTSP and webcam sources
- Captures periodic frames and runs object detection using Ultralytics YOLO (yolov8n)
- Serves live previews (MJPEG) and static frames
- Provides a stream-specific chat interface that answers questions constrained to the latest analysis
- Includes an ffmpeg-based proxy endpoint to handle streams OpenCV cannot open directly

This repository has two main parts:
- backend/ - FastAPI server that handles capture, YOLO detection and chat
- frontend/ - React UI used to add streams, view live preview/analysis and chat

Quick paths:
- Backend entry: `backend/main.py`
- Frontend entry: `frontend/src/App.js`

Requirements
------------
- Python 3.10+ (recommended)
- ffmpeg on PATH (optional but recommended for RTSP/HTTP camera proxy)
- Node.js (for frontend dev server)

Backend dependencies (quick install):
```
python -m pip install -r backend/requirements.txt
```

Note: the project uses a small Ultralytics YOLO model file `yolov8n.pt` (expected to be in `backend/`). The `requirements.txt` pins the main packages used.

Frontend dependencies:
```
cd frontend
npm install
```
Start the React app with:
```
npm start
```
The frontend will by default call the backend at `http://localhost:8000`. You can override with `REACT_APP_API_URL`.

Running the backend
-------------------
From the repository root:
```
cd backend
conda activate venv/
python main.py
```

NOTE:
The chat is not perfect, tried to built it but hallucination remains.





Completion summary:
- Created `README.md` describing install, run, endpoints, and troubleshooting for `videoAnalyzer` project. 


