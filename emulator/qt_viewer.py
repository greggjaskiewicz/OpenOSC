#!/usr/bin/env python3
"""Native Qt panel for the real ARM firmware running in Renode.

Start Renode with emulator/live.resc on monitor port 12345, then run this app.
Closing or re-opening this window does not reset the emulated machine.
"""
import argparse
import queue
import re
import socket
import sys
import threading
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import Qt, Signal, QObject
from PySide6.QtGui import QImage, QPixmap, QShortcut, QKeySequence
from PySide6.QtWidgets import QApplication, QGridLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

BUTTONS = {name: port for name, port in (
    ("F1", "C"), ("F2", "C"), ("F3", "C"), ("F4", "B"),
    ("Menu", "B"), ("Up", "B"), ("Down", "B"), ("Left", "C"),
    ("Right", "B"), ("Mode", "A"), ("HoldSave", "A"),
    ("AutoRange", "B"), ("Relative", "C"),
)}
FRAME_ADDRESSES = {0x24000000, 0x24025800}


class Monitor:
    def __init__(self, port):
        self.socket = socket.create_connection(("127.0.0.1", port), 10)
        self.socket.settimeout(15)
        self._prompt()

    def _prompt(self):
        response = bytearray()
        while not re.search(rb"\(openosc\)\s*$", response):
            chunk = self.socket.recv(65536)
            if not chunk:
                raise ConnectionError("Renode monitor disconnected")
            response.extend(chunk)
            if len(response) > 2_000_000:
                raise RuntimeError("Renode monitor response exceeded limit")
        return response.decode(errors="replace")

    def command(self, text):
        self.socket.sendall((text + "\n").encode())
        response = self._prompt()
        if "Could not" in response or "Error:" in response:
            raise RuntimeError(response)
        return response


class Signals(QObject):
    frame = Signal(QImage)
    message = Signal(str)


class RenodeWorker:
    def __init__(self, port, signals):
        self.port = port
        self.signals = signals
        self.events = queue.Queue()
        self.running = True
        self.thread = threading.Thread(target=self.loop, daemon=True)
        self.thread.start()

    def key(self, name, down):
        self.events.put((name, down))

    def loop(self):
        try:
            monitor = Monitor(self.port)
            self.signals.message.emit("Connected to running ARM firmware")
            with TemporaryDirectory(prefix="openosc-qt-") as directory:
                frame_path = Path(directory) / "frame.rgb565"
                while self.running:
                    while not self.events.empty():
                        name, down = self.events.get_nowait()
                        action = "Press" if down else "Release"
                        monitor.command(f"sysbus.gpioPort{BUTTONS[name]}.button{name} {action}")
                        monitor.command('emulation RunFor "0:0:0.15"')
                    monitor.command('emulation RunFor "0:0:0.05"')
                    response = monitor.command("sysbus ReadDoubleWord 0x500010AC")
                    values = re.findall(r"0x[0-9a-fA-F]{8}", response)
                    address = int(values[-1], 16) if values else 0x24000000
                    if address not in FRAME_ADDRESSES:
                        address = 0x24000000
                    monitor.command(f"dump_file 0x{address:08X} 153600 @{frame_path}")
                    raw = frame_path.read_bytes()
                    if len(raw) == 153600:
                        self.signals.frame.emit(QImage(raw, 320, 240, 640, QImage.Format.Format_RGB16).copy())
                    threading.Event().wait(0.15)
        except Exception as error:
            self.signals.message.emit(str(error))


class KeyButton(QPushButton):
    def __init__(self, name, label, worker):
        super().__init__(label)
        self.name = name
        self.worker = worker
        self.setMinimumHeight(46)
        self.pressed.connect(lambda: self.worker.key(self.name, True))
        self.released.connect(lambda: self.worker.key(self.name, False))


class Window(QWidget):
    def __init__(self, port):
        super().__init__()
        self.setWindowTitle("OpenOSC — ARM firmware")
        self.signals = Signals()
        self.worker = RenodeWorker(port, self.signals)
        self.screen = QLabel()
        self.screen.setFixedSize(640, 480)
        self.screen.setStyleSheet("background:#050b17;border:3px solid #5d6570;border-radius:8px")
        self.screen.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status = QLabel("Connecting to Renode…")
        self.signals.frame.connect(self.show_frame)
        self.signals.message.connect(self.status.setText)
        layout = QVBoxLayout(self)
        layout.addWidget(self.screen)

        keys = {}
        for names in (("F1", "F2", "F3", "F4"),
                      ("Relative", "AutoRange", "HoldSave", "Mode")):
            row = QHBoxLayout()
            for name in names:
                label = {"Relative": "REL / Power", "AutoRange": "AUTO / RANGE",
                         "HoldSave": "HOLD / SAVE"}.get(name, name)
                keys[name] = KeyButton(name, label, self.worker)
                row.addWidget(keys[name])
            layout.addLayout(row)
        pad = QGridLayout()
        for name, row, col, label in (("Up", 0, 1, "▲"), ("Left", 1, 0, "◀"),
                                      ("Menu", 1, 1, "MENU"), ("Right", 1, 2, "▶"),
                                      ("Down", 2, 1, "▼")):
            keys[name] = KeyButton(name, label, self.worker)
            pad.addWidget(keys[name], row, col)
        layout.addLayout(pad)
        layout.addWidget(self.status)
        for key, name in (("F1", "F1"), ("F2", "F2"), ("F3", "F3"), ("F4", "F4"),
                          ("Up", "Up"), ("Down", "Down"), ("Left", "Left"),
                          ("Right", "Right"), ("Return", "Menu"), ("M", "Mode")):
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.activated.connect(lambda n=name: self.tap(n))
        self.resize(660, 760)

    def show_frame(self, image):
        self.screen.setPixmap(QPixmap.fromImage(image).scaled(
            640, 480, Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.FastTransformation))

    def tap(self, name):
        self.worker.key(name, True)
        threading.Timer(0.1, lambda: self.worker.key(name, False)).start()

    def closeEvent(self, event):
        self.worker.running = False
        super().closeEvent(event)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--monitor-port", type=int, default=12345)
    args = parser.parse_args()
    app = QApplication(sys.argv[:1])
    window = Window(args.monitor_port)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
