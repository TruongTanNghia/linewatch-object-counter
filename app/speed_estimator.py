"""Per-track image-plane speed estimation built on Supervision detections."""

from collections import defaultdict, deque

import numpy as np
import supervision as sv


class TrackSpeedEstimator:
    """Estimate smoothed centroid speed in pixels per second.

    Image-plane speed is useful for relative motion, but needs camera
    calibration and a ground-plane transform to represent m/s or km/h.
    """

    def __init__(self, window_seconds=0.75, minimum_duration=0.35, deadzone_px=3.0):
        self.window_seconds = window_seconds
        self.minimum_duration = minimum_duration
        self.deadzone_px = deadzone_px
        self.history = defaultdict(deque)
        self.speeds = {}

    def reset(self):
        self.history.clear()
        self.speeds.clear()

    def forget(self, tracker_id):
        self.history.pop(tracker_id, None)
        self.speeds.pop(tracker_id, None)

    def update(self, detections: sv.Detections, timestamp: float) -> dict[int, float | None]:
        """Update from one frame and return smoothed px/s per track ID."""
        if detections.tracker_id is None or len(detections) == 0:
            return {}

        centers = detections.get_anchors_coordinates(anchor=sv.Position.CENTER)
        current = {}
        for tracker_id, center in zip(detections.tracker_id, centers, strict=True):
            track_id = int(tracker_id)
            point = np.asarray(center, dtype=np.float32)
            trail = self.history[track_id]
            if trail and timestamp <= trail[-1][0]:
                trail.clear()
            trail.append((timestamp, point))
            while len(trail) > 2 and timestamp - trail[1][0] >= self.window_seconds:
                trail.popleft()

            duration = timestamp - trail[0][0]
            if len(trail) < 2 or duration < self.minimum_duration:
                current[track_id] = None
                continue

            distance = float(np.linalg.norm(trail[-1][1] - trail[0][1]))
            previous = self.speeds.get(track_id)
            if distance < self.deadzone_px:
                smoothed = 0.0
            else:
                speed = distance / duration
                smoothed = speed if previous is None else 0.35 * speed + 0.65 * previous
            self.speeds[track_id] = smoothed
            current[track_id] = smoothed
        return current
