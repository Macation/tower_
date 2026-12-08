"""Receive three airborne camera streams over the LQ3 IP link (Python standard library only)."""

import argparse
import http.client
import json
import logging
import queue
import signal
import threading
import time
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROLES = ("visible", "infrared", "ultraviolet")
DEFAULT_AIR = "http://192.168.1.202:8090"
MAX_IMAGE_BYTES = 4 * 1024 * 1024
MAX_STATUS_BYTES = 64 * 1024
LOG = logging.getLogger("ground")
DEFAULT_MODEL = HERE / "models-insplad-preview.json"


def air_address(value):
    if "://" not in value:
        value = "http://" + value
    parsed = urllib.parse.urlsplit(value)
    if (parsed.scheme != "http" or not parsed.hostname or parsed.username or parsed.password
            or parsed.path not in {"", "/"} or parsed.query or parsed.fragment):
        raise ValueError("Air address must be http://IP:PORT")
    port = parsed.port or 8090
    if not 1 <= port <= 65535:
        raise ValueError("Invalid air port")
    return parsed.hostname, port


def request(air, path, timeout=2):
    # A direct socket deliberately bypasses desktop HTTP proxy settings for the LQ3 LAN.
    connection = http.client.HTTPConnection(*air, timeout=timeout)
    try:
        connection.request("GET", path, headers={"Connection": "close"})
        return connection, connection.getresponse()
    except Exception:
        connection.close()
        raise


def read_status(air):
    connection, response = request(air, "/api/status")
    try:
        if response.status != 200:
            raise ValueError("Air status HTTP " + str(response.status))
        body = response.read(MAX_STATUS_BYTES + 1)
        if len(body) > MAX_STATUS_BYTES:
            raise ValueError("Air status is too large")
        status = json.loads(body)
        if (not isinstance(status, dict) or not isinstance(status.get("cameras"), dict)
                or set(status["cameras"]) != set(ROLES)
                or not isinstance(status.get("preview_fps"), (int, float))):
            raise ValueError("Unsupported air status")
        for camera in status["cameras"].values():
            if (not isinstance(camera, dict) or camera.get("state") not in {"live", "waiting", "disabled"}
                    or not isinstance(camera.get("frames"), int) or not isinstance(camera.get("message"), str)):
                raise ValueError("Invalid air camera status")
        return status
    finally:
        connection.close()


def read_jpeg(response):
    """Read one bounded MJPEG part; forwarding bytes avoids decoding on the ground."""
    boundary = response.readline(4097)
    if not boundary:
        raise EOFError("Air stream ended")
    if boundary != b"--frame\r\n":
        raise ValueError("Invalid MJPEG boundary")
    headers = {}
    for _ in range(24):
        line = response.readline(4097)
        if line == b"\r\n":
            break
        if not line or len(line) > 4096:
            raise ValueError("Invalid MJPEG headers")
        key, separator, value = line.partition(b":")
        if not separator:
            raise ValueError("Invalid MJPEG header")
        headers[key.strip().lower()] = value.strip().lower()
    else:
        raise ValueError("Too many MJPEG headers")
    count = int(headers.get(b"content-length", b"0"))
    if headers.get(b"content-type") != b"image/jpeg" or not 1 <= count <= MAX_IMAGE_BYTES:
        raise ValueError("Invalid MJPEG image size or type")
    jpeg = response.read(count)
    if len(jpeg) != count or response.read(2) != b"\r\n" or not jpeg.startswith(b"\xff\xd8"):
        raise ValueError("Incomplete JPEG frame")
    return jpeg


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class VisibleDetector:
    """Run the optional pilot model on frames already passing through the visible proxy."""

    def __init__(self, model_path):
        self.model_path = Path(model_path)
        self.pending = queue.Queue(maxsize=1)
        self.lock = threading.Lock()
        self.last_queued = 0.0
        self.result = {"state": "loading", "model": self.model_path.stem, "boxes": []}
        threading.Thread(target=self.run, name="visible-detector", daemon=True).start()

    def feed(self, jpeg):
        now = time.monotonic()
        with self.lock:
            if now - self.last_queued < 0.5:
                return
            self.last_queued = now
        try:
            self.pending.put_nowait((jpeg, now))
        except queue.Full:
            try:
                self.pending.get_nowait()
            except queue.Empty:
                pass
            self.pending.put_nowait((jpeg, now))

    def latest(self):
        with self.lock:
            result = dict(self.result)
        if "sample_mono" in result:
            result["age_ms"] = round((time.monotonic() - result.pop("sample_mono")) * 1000)
        return result

    def run(self):
        try:
            import cv2
            import numpy as np
            if self.model_path.suffix.lower() == ".json":
                from insplad_vision import VisibleModels
                model = VisibleModels(self.model_path)
                model_name = "InsPLAD original"
            else:
                import torch
                from ultralytics import YOLO
                model = YOLO(str(self.model_path))
                device = 0 if torch.cuda.is_available() else "cpu"
                model_name = "insulator_pilot_v2"
            while True:
                jpeg, sampled = self.pending.get()
                image = cv2.imdecode(np.frombuffer(jpeg, dtype=np.uint8), cv2.IMREAD_COLOR)
                if image is None:
                    continue
                boxes = []
                if self.model_path.suffix.lower() == ".json":
                    for item in model.inspect(image)["assets"]:
                        boxes.append({"xyxy": item["bbox_xyxy"], "confidence": item["confidence"],
                                      "label": item["asset"]})
                else:
                    result = model.predict(image, imgsz=640, conf=0.35, device=device, verbose=False)[0]
                    for bounds, score, class_id in zip(result.boxes.xyxy, result.boxes.conf, result.boxes.cls):
                        if model.names[int(class_id)] != "insulator_string":
                            continue
                        boxes.append({"xyxy": [round(float(value), 1) for value in bounds],
                                      "confidence": round(float(score), 3), "label": "insulator_string"})
                with self.lock:
                    self.result = {"state": "live", "model": model_name,
                                   "width": image.shape[1], "height": image.shape[0],
                                   "boxes": boxes, "sample_mono": sampled}
        except Exception as error:
            LOG.exception("Visible pilot detector stopped")
            with self.lock:
                self.result = {"state": "error", "model": "insulator_pilot_v2",
                               "message": str(error), "boxes": []}


def handler_for(air, stop, detector=None):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *_):
            pass

        def handle(self):
            try:
                super().handle()
            except (ConnectionResetError, BrokenPipeError):
                pass

        def reply(self, code, content_type, body):
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            self.connection.settimeout(5)
            try:
                self.route()
            except (OSError, EOFError, ValueError, http.client.HTTPException):
                # Once streaming headers are sent, close rather than append an HTTP error to MJPEG.
                self.close_connection = True

        def route(self):
            parsed = urllib.parse.urlsplit(self.path)
            if parsed.path == "/":
                return self.reply(200, "text/html; charset=utf-8", (HERE / "web/index.html").read_bytes())
            if parsed.path == "/api/status":
                try:
                    status = read_status(air)
                    status["link"] = {"connected": True, "message": "地面端已连接天空端 · LQ3 网络图传"}
                except (OSError, ValueError, http.client.HTTPException):
                    status = {"preview_fps": 0, "cameras": {
                        role: {"state": "waiting", "frames": 0,
                               "message": "天空端连接中断，请检查 LQ3 链路、网线和天空端服务"}
                        for role in ROLES}, "link": {"connected": False,
                            "message": "天空端连接中断，正在重试…"}}
                return self.reply(200, "application/json; charset=utf-8",
                                  json.dumps(status, ensure_ascii=False).encode())
            if parsed.path == "/api/detections/visible":
                result = detector.latest() if detector else {"state": "disabled", "boxes": []}
                return self.reply(200, "application/json; charset=utf-8", json.dumps(result).encode())
            parts = parsed.path.strip("/").split("/")
            if len(parts) != 2 or parts[0] not in {"stream", "snapshot"} or parts[1] not in ROLES:
                return self.reply(404, "text/plain; charset=utf-8", b"Not found")
            mode = "color" if parts[1] == "infrared" and urllib.parse.parse_qs(parsed.query).get("mode") == ["color"] else "default"
            path = "/" + "/".join(parts) + "?mode=" + mode
            try:
                connection, response = request(air, path, timeout=5)
            except (OSError, http.client.HTTPException):
                return self.reply(503, "text/plain; charset=utf-8", "天空端暂不可达".encode())
            try:
                if response.status != 200:
                    return self.reply(503, "text/plain; charset=utf-8", "相机暂无实时画面".encode())
                if parts[0] == "snapshot":
                    image = response.read(MAX_IMAGE_BYTES + 1)
                    if len(image) > MAX_IMAGE_BYTES or not image.startswith(b"\xff\xd8"):
                        raise ValueError("Invalid snapshot")
                    if parts[1] == "visible" and detector:
                        detector.feed(image)
                    return self.reply(200, "image/jpeg", image)
                if response.getheader("Content-Type") != "multipart/x-mixed-replace; boundary=frame":
                    raise ValueError("Unsupported airborne stream")
                self.send_response(200)
                self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Connection", "close")
                self.end_headers()
                self.close_connection = True
                while not stop.is_set():
                    jpeg = read_jpeg(response)
                    if parts[1] == "visible" and detector:
                        detector.feed(jpeg)
                    self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: " +
                                     str(len(jpeg)).encode() + b"\r\n\r\n" + jpeg + b"\r\n")
                    self.wfile.flush()
            finally:
                connection.close()

    return Handler


def check_link(air):
    started = time.monotonic()
    status = read_status(air)
    print("天空端服务已连接：%.0f ms" % ((time.monotonic() - started) * 1000), flush=True)
    complete = True
    for role in ROLES:
        camera = status["cameras"][role]
        if camera["state"] != "live":
            print(role + ": " + camera["message"], flush=True)
            complete = False
            continue
        connection, response = request(air, "/snapshot/" + role, timeout=5)
        try:
            image = response.read(MAX_IMAGE_BYTES + 1)
            if response.status != 200 or len(image) > MAX_IMAGE_BYTES or not image.startswith(b"\xff\xd8"):
                raise ValueError(role + ": 未收到有效图像")
            print(role + ": 已收到 JPEG，" + str(len(image)) + " bytes", flush=True)
        finally:
            connection.close()
    return complete


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--air", default=DEFAULT_AIR, help="Sky-side IP or http://IP:PORT")
    parser.add_argument("--host", default="127.0.0.1", help="Local ground receiver listen address")
    parser.add_argument("--port", type=int, default=8091)
    parser.add_argument("--open-browser", action="store_true")
    parser.add_argument("--check", action="store_true", help="Check sky status and receive one image per camera")
    parser.add_argument("--detector-model", default=str(DEFAULT_MODEL),
                        help="Optional InsPLAD .json config or pilot .pt weight; missing file disables detection")
    args = parser.parse_args()
    try:
        air = air_address(args.air)
    except ValueError as error:
        parser.error(str(error))
    if not 1 <= args.port <= 65535:
        parser.error("--port must be in 1..65535")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if args.check:
        try:
            return 0 if check_link(air) else 1
        except (OSError, ValueError, http.client.HTTPException) as error:
            LOG.error("天空端检查失败：%s", error)
            return 1
    stop = threading.Event()
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    model_path = Path(args.detector_model)
    detector = VisibleDetector(model_path) if args.detector_model and model_path.is_file() else None
    if detector:
        LOG.info("Visible pilot detector: %s", model_path)
    with Server((args.host, args.port), handler_for(air, stop, detector)) as server:
        server.timeout = 0.5
        url = "http://%s:%d" % (args.host, args.port)
        LOG.info("地面接收页面：%s；天空端：%s:%d", url, *air)
        if args.open_browser:
            webbrowser.open(url)
        while not stop.is_set():
            server.handle_request()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
