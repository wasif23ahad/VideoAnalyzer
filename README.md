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

Quick links (paths):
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
If you want to install manually:
```
python -m pip install fastapi uvicorn opencv-python ultralytics transformers torch pillow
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
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

Endpoints (summary)
-------------------
- GET /health
	- Simple health check. Returns JSON {"status":"ok"}

- POST /add_stream
	- Body: { "url": "<path-or-url>", "name": "<name>" }
	- Adds a stream, performs an immediate capture + YOLO analysis and starts a background monitor thread that periodically updates the frame and analysis.
	- Returns: created stream object with id, name, analysis and optional debug info

- GET /streams
	- Returns array of stream objects {id,name,analysis,frame_url?}

- GET /frame/{stream_id}
	- Returns the latest saved JPEG frame for the stream (if available)

- GET /probe?src=<url_or_path>
	- Tries multiple candidate URIs (file variants, common camera endpoints) and reports whether a frame could be read. Useful for debugging camera URLs and reachability. Returns {opened: bool, tried: [...], thumbnail_b64?: "..."}

- GET /mjpeg?src=<url>&stream_id=<id>
	- Attempts to open the given source via OpenCV and stream MJPEG multipart frames to the browser. If OpenCV cannot open the live stream, the endpoint will return the last saved frame (if available) so the UI isn't blank.

- GET /ffmpeg_proxy?src=<url>&stream_id=<id>
	- Uses `ffmpeg` (must be installed on the host) to read the source and pipe MJPEG frames to the client. This is more robust for RTSP/HTTP streams that OpenCV cannot open. Open this URL in a browser or point the frontend preview to it.

- POST /chat
	- Body: { "query": "what is in the frame?", "stream_id": 1 }
	- The handler will attempt to answer deterministically from the latest analysis for simple questions (counts, description). For other queries it calls the local conversational model but constrains the prompt and post-filters to avoid hallucinations. If the model is uncertain it falls back to the analysis summary.

- GET/POST /reset
	- Clears all streams and deletes saved frames

Design Notes
------------
- The backend runs a short synchronous analyze on `/add_stream` so a preview and analysis are available immediately after adding a stream. A background thread per stream (daemon) periodically re-captures frames and reruns YOLO to keep analysis current.

- Candidate generation: when trying to open a source the server tries variants (file://, abspath, common HTTP endpoints like /mjpeg, /video). The `/probe` endpoint returns the tried candidates which helps diagnose the correct URL.

- Chat model: the backend uses a local conversational model (transformers). Because small open models can hallucinate, the handler attempts deterministic answers where possible and constrains the LLM prompt to the analysis otherwise.

Troubleshooting
---------------
- If the MJPEG endpoint is blank:
	1. Use `/probe` on the same source to see which candidates were tried and whether OpenCV opened a frame.
	2. Try `/ffmpeg_proxy?src=<your_url>` in a browser — this will use ffmpeg and often works where OpenCV fails.
	3. Ensure `ffmpeg` is installed and available on PATH.
	4. If the stream requires authentication, try adding credentials in the URL if your camera supports it (e.g. `http://user:pass@camera-ip/...`) or use the ffmpeg proxy which can handle many auth types.

- If YOLO is not detecting objects or is very slow:
	- Ensure `yolov8n.pt` is present in `backend/` or point `yolo_model = YOLO('path/to/yolov8n.pt')` to the correct file.
	- Use the smaller `yolov8n` model for speed; larger models will be more accurate but slower.

- If chat answers are hallucinating:
	- The backend already constrains and post-filters responses. If needed, tune the `chat_query` logic in `backend/main.py` to be more conservative or to always return the analysis text.

Development tips
----------------
- When testing with IP cameras, first run `/probe?src=...` to find the correct endpoint and verify the server can access the camera.
- For debugging, watch the backend console logs — it prints the candidate URIs it tried and diagnostic messages when a VideoCapture attempt fails.

Security & Notes
----------------
- This project is a demo / local tool. If you deploy externally:
	- Add authentication to the backend.
	- Avoid passing plain credentials in URLs; use secure mechanisms.
	- Consider rate-limiting and resource constraints — running YOLO per stream is CPU/GPU intensive.

What's next / TODO ideas
------------------------
- Add a small frontend UI toggle so the preview tries `/mjpeg` first and falls back to `/ffmpeg_proxy` automatically.
- Implement a server-side ffmpeg proxy that supports authentication and stream rewriting with better frame detection.
- Add unit tests for the probe and analyze functions, plus a smoke test for engine startup.

License
-------
MIT

If you'd like, I can also commit a short `CONTRIBUTING.md` and example `curl` commands for common IP camera models. 


---

Completion summary:
- Created `README.md` describing install, run, endpoints, and troubleshooting for `videoAnalyzer` project. 

What's next (pick one):
- I can update the frontend to auto-fallback from `/mjpeg` to `/ffmpeg_proxy` when MJPEG fails.
- Or I can analyze your `/probe` output and backend logs to tune candidate generation and ffmpeg command for your camera.

Which would you like me to do next?
