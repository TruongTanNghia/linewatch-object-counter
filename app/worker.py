"""Background video inference and live tracking."""

import time
from pathlib import Path

import cv2
import torch
from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage
from ultralytics import YOLO
import supervision as sv

from .counter import LineCounter
from .speed_estimator import TrackSpeedEstimator


class VideoWorker(QThread):
    frame_ready = Signal(QImage, dict)
    status = Signal(str)
    failed = Signal(str)
    finished_cleanly = Signal()

    def __init__(self, source, model_path, line_ratio=0.5, horizontal=True,
                 confidence=0.35, parent=None):
        super().__init__(parent)
        self.source = source
        self.model_path = model_path
        self.line_ratio = line_ratio
        self.horizontal = horizontal
        self.confidence = confidence
        self.stop_requested = False
        self.paused = False
        self.counter = LineCounter()
        self.speed_estimator = TrackSpeedEstimator()

    def stop(self):
        self.stop_requested = True
        self.paused = False

    def pause(self, value):
        self.paused = value

    def reset_counts(self):
        self.counter.reset()

    def run(self):
        cap = None
        try:
            self.status.emit("Đang tải model và BoT-SORT + Re-ID…")
            cv2.setNumThreads(1)
            if torch.cuda.is_available():
                torch.cuda.set_device(0)
                torch.backends.cudnn.benchmark = True
                torch.backends.cuda.matmul.allow_tf32 = True
            model = YOLO(self.model_path)
            tracker = str(Path(__file__).with_name("botsort_reid.yaml"))
            device = 0 if torch.cuda.is_available() else "cpu"
            if device == 0:
                gpu_name = torch.cuda.get_device_name(0)
                self.status.emit(f"GPU: {gpu_name} · CUDA FP16 · BoT-SORT Re-ID")
                backend = f"CUDA FP16 · {gpu_name}"
            else:
                self.status.emit("GPU CUDA không khả dụng · đang chạy CPU")
                backend = "CPU · CUDA không khả dụng"
            cap = cv2.VideoCapture(self.source)
            if not cap.isOpened():
                raise RuntimeError(f"Không mở được nguồn video: {self.source}")
            if not isinstance(self.source, str):
                cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            source_fps = min(max(cap.get(cv2.CAP_PROP_FPS) or 25.0, 1.0), 60.0)
            frame_index = 0
            last_time = time.perf_counter()
            smooth_fps = 0.0
            last_seen = {}
            while not self.stop_requested:
                if self.paused:
                    self.msleep(30)
                    continue
                ok, frame = cap.read()
                if not ok:
                    if isinstance(self.source, str):
                        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                        self.counter.reset()
                        self.speed_estimator.reset()
                        last_seen.clear()
                        frame_index = 0
                        continue
                    break

                height, width = frame.shape[:2]
                line = int((height if self.horizontal else width) * self.line_ratio)
                result = model.track(
                    source=frame, persist=True, tracker=tracker, conf=self.confidence,
                    device=device, half=(device == 0), imgsz=640, max_det=150,
                    verbose=False,
                )[0]
                detections = sv.Detections.from_ultralytics(result)
                timestamp = (time.monotonic() if not isinstance(self.source, str)
                             else frame_index / source_fps)
                speed_by_id = self.speed_estimator.update(detections, timestamp)
                centers = detections.get_anchors_coordinates(anchor=sv.Position.CENTER)
                # Draw the guide after inference so it cannot affect detections,
                # and before boxes so it stays visually underneath them.
                if self.horizontal:
                    cv2.line(frame, (0, line), (width, line), (15, 20, 25), 8, cv2.LINE_AA)
                    cv2.line(frame, (0, line), (width, line), (255, 170, 60), 4, cv2.LINE_AA)
                    cv2.putText(frame, "COUNTING LINE", (14, max(30, line - 14)),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (15, 20, 25), 5, cv2.LINE_AA)
                    cv2.putText(frame, "COUNTING LINE", (14, max(30, line - 14)),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2, cv2.LINE_AA)
                else:
                    cv2.line(frame, (line, 0), (line, height), (15, 20, 25), 8, cv2.LINE_AA)
                    cv2.line(frame, (line, 0), (line, height), (255, 170, 60), 4, cv2.LINE_AA)
                visible = set()
                labels = []
                if detections.tracker_id is not None:
                    boxes = detections.xyxy
                    ids = detections.tracker_id
                    clss = detections.class_id
                    scores = detections.confidence
                    for box, track_id, cls, score, center in zip(
                        boxes, ids, clss, scores, centers, strict=True
                    ):
                        track_id = int(track_id)
                        x1, y1, x2, y2 = map(int, box)
                        cx, cy = map(int, center)
                        visible.add(track_id)
                        last_seen[track_id] = frame_index
                        coordinate = cy if self.horizontal else cx
                        crossing = self.counter.update(track_id, coordinate, line)
                        speed = speed_by_id.get(track_id)
                        color = (70, 225, 130)
                        box_thickness = max(2, round(height / 420))
                        cv2.rectangle(frame, (x1, y1), (x2, y2), (18, 24, 20),
                                      box_thickness + 3, cv2.LINE_AA)
                        cv2.rectangle(frame, (x1, y1), (x2, y2), color,
                                      box_thickness, cv2.LINE_AA)
                        cv2.circle(frame, (cx, cy), max(7, round(height / 100)),
                                   (20, 25, 20), -1, cv2.LINE_AA)
                        cv2.circle(frame, (cx, cy), max(5, round(height / 150)),
                                   (0, 225, 255), -1, cv2.LINE_AA)
                        name = model.names.get(int(cls), str(cls))
                        speed_label = "đang đo" if speed is None else f"{speed:.0f} px/s"
                        labels.append((score, x1, y1, x2, y2,
                                       f"ID {track_id}  {name}  {speed_label}"))
                        if crossing:
                            cv2.putText(frame, "CROSSED", (cx + 10, cy - 10),
                                        cv2.FONT_HERSHEY_SIMPLEX, 0.75,
                                        (0, 170, 255), 2, cv2.LINE_AA)

                # Draw opaque, high-contrast tags. Skip tags that would cover
                # another tag in a crowd; keep all object boxes visible.
                font_scale = min(1.0, max(0.68, height / 1000))
                font_thickness = max(2, round(height / 500))
                occupied = []
                object_boxes = [(item[1], item[2], item[3], item[4]) for item in labels]
                for _, x1, y1, x2, y2, label in sorted(labels, reverse=True):
                    (text_w, text_h), baseline = cv2.getTextSize(
                        label, cv2.FONT_HERSHEY_SIMPLEX, font_scale, font_thickness
                    )
                    tag_w, tag_h = text_w + 18, text_h + baseline + 12
                    left = min(max(0, x1), max(0, width - tag_w))
                    candidates = [
                        (left, y1 - tag_h - 3),
                        (left, min(height - tag_h, y2 + 3)),
                    ]
                    tag = next((rect for rect in candidates
                                if rect[1] >= 0
                                and not any(
                                    (bx1, by1, bx2, by2) != (x1, y1, x2, y2)
                                    and rect[0] < bx2 and rect[0] + tag_w > bx1
                                    and rect[1] < by2 and rect[1] + tag_h > by1
                                    for bx1, by1, bx2, by2 in object_boxes
                                )
                                and not any(rect[0] < ox2 and rect[0] + tag_w > ox1
                                            and rect[1] < oy2 and rect[1] + tag_h > oy1
                                            for ox1, oy1, ox2, oy2 in occupied)), None)
                    if tag is None:
                        continue
                    tx, ty = tag
                    cv2.rectangle(frame, (tx, ty), (tx + tag_w, ty + tag_h),
                                  (20, 27, 24), -1, cv2.LINE_AA)
                    cv2.rectangle(frame, (tx, ty), (tx + 4, ty + tag_h),
                                  (70, 225, 130), -1, cv2.LINE_AA)
                    cv2.putText(frame, label, (tx + 10, ty + text_h + 5),
                                cv2.FONT_HERSHEY_SIMPLEX, font_scale, (255, 255, 255),
                                font_thickness, cv2.LINE_AA)
                    occupied.append((tx, ty, tx + tag_w, ty + tag_h))

                # Forget a disappeared ID only after a long occlusion window.
                stale = [tid for tid, seen in last_seen.items()
                         if frame_index - seen > int(source_fps * 12)]
                for tid in stale:
                    del last_seen[tid]
                    self.counter.sides.pop(tid, None)
                    self.speed_estimator.forget(tid)

                valid_speeds = [speed for speed in speed_by_id.values() if speed is not None]

                now = time.perf_counter()
                instant = 1.0 / max(now - last_time, 1e-6)
                smooth_fps = instant if not smooth_fps else 0.15 * instant + 0.85 * smooth_fps
                last_time = now
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                image = QImage(rgb.data, width, height, rgb.strides[0],
                               QImage.Format.Format_RGB888).copy()
                self.frame_ready.emit(image, {
                    "fps": round(smooth_fps, 1), "total": self.counter.total,
                    "positive": self.counter.positive, "negative": self.counter.negative,
                    "tracks": len(visible), "frame": frame_index,
                    "duration": frame_index / source_fps, "backend": backend,
                    "max_speed": max(valid_speeds, default=None),
                    "mean_speed": (sum(valid_speeds) / len(valid_speeds)
                                   if valid_speeds else None),
                })
                frame_index += 1
            self.finished_cleanly.emit()
        except Exception as exc:
            self.failed.emit(f"{type(exc).__name__}: {exc}")
        finally:
            if cap is not None:
                cap.release()
