"""Desktop object line-crossing counter."""

import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QPixmap
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel,
    QMainWindow, QPushButton, QSlider, QVBoxLayout, QWidget,
)

from .worker import VideoWorker

ROOT = Path(__file__).resolve().parents[1]


class Metric(QFrame):
    def __init__(self, caption, value="0", accent="#e8edf6"):
        super().__init__()
        self.setObjectName("metric")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        small = QLabel(caption.upper())
        small.setObjectName("metricCaption")
        self.value = QLabel(value)
        self.value.setObjectName("metricValue")
        self.value.setStyleSheet(f"color: {accent}")
        layout.addWidget(small)
        layout.addWidget(self.value)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Linewatch · Object Counter")
        self.resize(1440, 900)
        self.worker = None
        self.backend = "Đang khởi tạo GPU…"
        self.source = str(ROOT / "videos" / "Videos.mp4")
        self._build_ui()
        self._style()

    def _build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        page = QVBoxLayout(root)
        page.setContentsMargins(26, 22, 26, 22)
        page.setSpacing(16)

        header = QHBoxLayout()
        brand = QVBoxLayout()
        title = QLabel("LINEWATCH")
        title.setObjectName("brand")
        subtitle = QLabel("REAL-TIME OBJECT FLOW")
        subtitle.setObjectName("eyebrow")
        brand.addWidget(title)
        brand.addWidget(subtitle)
        header.addLayout(brand)
        header.addStretch()
        self.state = QLabel("●  READY")
        self.state.setObjectName("state")
        header.addWidget(self.state)
        page.addLayout(header)

        self.video = QLabel("Chọn video hoặc webcam để bắt đầu")
        self.video.setObjectName("video")
        self.video.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.video.setMinimumSize(800, 450)
        page.addWidget(self.video, 1)

        cards = QHBoxLayout()
        self.total = Metric("Total crossings", "0", "#91f2c3")
        self.positive = Metric("Direction A", "0", "#7dd3fc")
        self.negative = Metric("Direction B", "0", "#c4b5fd")
        self.tracks = Metric("Active IDs", "0")
        self.fps = Metric("Processing", "0 FPS")
        self.speed = Metric("Average speed", "— px/s", "#fbbf24")
        for card in (self.total, self.positive, self.negative, self.tracks, self.speed, self.fps):
            cards.addWidget(card)
        page.addLayout(cards)

        controls = QHBoxLayout()
        self.choose = QPushButton("＋  Chọn video")
        self.camera = QPushButton("◉  Webcam")
        self.start = QPushButton("▶  Bắt đầu")
        self.start.setObjectName("primary")
        self.pause = QPushButton("Ⅱ  Tạm dừng")
        self.pause.setEnabled(False)
        self.reset = QPushButton("↺  Xóa số")
        self.reset.setEnabled(False)
        self.orientation = QComboBox()
        self.orientation.addItems(["Vạch ngang", "Vạch dọc"])
        controls.addWidget(self.choose)
        controls.addWidget(self.camera)
        controls.addSpacing(12)
        controls.addWidget(QLabel("VỊ TRÍ VẠCH"))
        self.line = QSlider(Qt.Orientation.Horizontal)
        self.line.setRange(5, 95)
        self.line.setValue(50)
        self.line.setFixedWidth(170)
        controls.addWidget(self.line)
        controls.addWidget(self.orientation)
        controls.addStretch()
        controls.addWidget(self.reset)
        controls.addWidget(self.pause)
        controls.addWidget(self.start)
        page.addLayout(controls)

        footer = QHBoxLayout()
        self.source_label = QLabel(f"NGUỒN  ·  {Path(self.source).name}")
        self.source_label.setObjectName("footer")
        self.message = QLabel("BoT-SORT Re-ID · Đếm theo tâm · Có vùng chống rung quanh vạch")
        self.message.setObjectName("footer")
        footer.addWidget(self.source_label)
        footer.addStretch()
        footer.addWidget(self.message)
        page.addLayout(footer)

        self.choose.clicked.connect(self.choose_video)
        self.camera.clicked.connect(self.use_camera)
        self.start.clicked.connect(self.toggle_start)
        self.pause.clicked.connect(self.toggle_pause)
        self.reset.clicked.connect(self.reset_counts)
        self.line.valueChanged.connect(self.update_line)
        self.orientation.currentIndexChanged.connect(self.update_line)

    def _style(self):
        self.setStyleSheet("""
            QMainWindow, QWidget { background: #101318; color: #e8edf6;
                font-family: 'Segoe UI'; font-size: 13px; }
            QLabel#brand { font-size: 23px; font-weight: 800; letter-spacing: 3px; color: #eff5ff; }
            QLabel#eyebrow, QLabel#metricCaption, QLabel#footer { color: #828c9c; font-size: 10px; letter-spacing: 1.2px; }
            QLabel#state { color: #91f2c3; font-size: 11px; font-weight: 700; }
            QLabel#video { background: #080a0d; border: 1px solid #262d38; border-radius: 12px; color: #596474; }
            QFrame#metric { background: #171b22; border: 1px solid #252b35; border-radius: 10px; }
            QLabel#metricValue { font-size: 25px; font-weight: 700; }
            QPushButton, QComboBox { background: #1a2029; border: 1px solid #303846; border-radius: 7px;
                padding: 10px 14px; color: #dbe3ee; }
            QPushButton:hover, QComboBox:hover { background: #242d39; }
            QPushButton:disabled { color: #5e6673; }
            QPushButton#primary { background: #c6f36b; color: #18200b; border: 0; font-weight: 700; }
            QPushButton#primary:hover { background: #d6ff80; }
            QSlider::groove:horizontal { height: 4px; background: #303846; border-radius: 2px; }
            QSlider::handle:horizontal { background: #c6f36b; width: 13px; margin: -5px 0; border-radius: 7px; }
        """)

    def choose_video(self):
        file, _ = QFileDialog.getOpenFileName(self, "Chọn video", str(ROOT / "videos"),
                                              "Video (*.mp4 *.avi *.mov *.mkv);;Tất cả tệp (*)")
        if file:
            self._set_source(file)

    def use_camera(self):
        self._set_source(0)

    def _set_source(self, source):
        if self.worker and self.worker.isRunning():
            self.stop_worker()
        self.source = source
        self.source_label.setText(f"NGUỒN  ·  {'Webcam' if source == 0 else Path(source).name}")
        self.video.setText("Sẵn sàng · Nhấn Bắt đầu")

    def toggle_start(self):
        if self.worker and self.worker.isRunning():
            return
        self.worker = VideoWorker(self.source, str(ROOT / "Models" / "yolo26s.pt"),
                                  self.line.value() / 100, self.orientation.currentIndex() == 0)
        self.worker.frame_ready.connect(self.show_frame)
        self.worker.status.connect(self.set_status)
        self.worker.failed.connect(self.show_error)
        self.worker.finished_cleanly.connect(self.on_finished)
        self.worker.start()
        self.start.setEnabled(False)
        self.pause.setEnabled(True)
        self.reset.setEnabled(True)
        self.state.setText("●  STARTING")

    def stop_worker(self):
        if self.worker and self.worker.isRunning():
            self.worker.stop()
            self.worker.wait(3000)

    def toggle_pause(self):
        paused = self.pause.text().startswith("Ⅱ")
        self.worker.pause(paused)
        self.pause.setText("▶  Tiếp tục" if paused else "Ⅱ  Tạm dừng")
        self.state.setText("●  PAUSED" if paused else "●  LIVE")

    def reset_counts(self):
        if self.worker:
            self.worker.reset_counts()
            self.total.value.setText("0")
            self.positive.value.setText("0")
            self.negative.value.setText("0")

    def update_line(self):
        if self.worker:
            self.worker.line_ratio = self.line.value() / 100
            self.worker.horizontal = self.orientation.currentIndex() == 0

    def show_frame(self, image, metrics):
        pixmap = QPixmap.fromImage(image)
        self.video.setPixmap(pixmap.scaled(self.video.size(), Qt.AspectRatioMode.KeepAspectRatio,
                                           Qt.TransformationMode.SmoothTransformation))
        self.total.value.setText(str(metrics["total"]))
        self.positive.value.setText(str(metrics["positive"]))
        self.negative.value.setText(str(metrics["negative"]))
        self.tracks.value.setText(str(metrics["tracks"]))
        mean_speed = metrics["mean_speed"]
        self.speed.value.setText("— px/s" if mean_speed is None else f'{mean_speed:.0f} px/s')
        self.fps.value.setText(f'{metrics["fps"]} FPS')
        self.backend = metrics["backend"]
        self.state.setText("●  LIVE")
        self.message.setText(
            f'Vận tốc tâm: px/s · {self.backend} · Frame {metrics["frame"]:,}'
        )

    def set_status(self, text):
        self.message.setText(text)

    def show_error(self, text):
        self.state.setText("●  ERROR")
        self.state.setStyleSheet("color: #ff7a7a")
        self.message.setText(text[:180])
        self.start.setEnabled(True)

    def on_finished(self):
        self.start.setEnabled(True)
        self.pause.setEnabled(False)
        self.pause.setText("Ⅱ  Tạm dừng")
        self.state.setText("●  READY")

    def closeEvent(self, event):
        self.stop_worker()
        event.accept()


def main():
    app = QApplication(sys.argv)
    app.setFont(QFont("Segoe UI", 10))
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
