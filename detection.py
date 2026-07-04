import cv2
import numpy as np
import serial
import time

# ══════════════════════════════════════════════════════
#  CONFIG
# ══════════════════════════════════════════════════════
SERIAL_PORT        = "COM7"
BAUD_RATE          = 9600

METAL_THRESHOLD    = 0.45
PLASTIC_THRESHOLD  = 0.25
CONFIRM_FRAMES     = 8
COOLDOWN_SECONDS   = 6.0
SORT_HOLD_SECONDS  = 2.5
# ══════════════════════════════════════════════════════


def connect_serial():
    try:
        ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=2)
        time.sleep(2)
        # Read anything Arduino sent on startup (READY message)
        while ser.in_waiting:
            line = ser.readline().decode(errors="ignore").strip()
            if line:
                print(f"[ARDUINO] {line}")
        print(f"[OK] Arduino connected on {SERIAL_PORT}")
        return ser
    except serial.SerialException as e:
        print(f"[ERROR] Serial: {e}")
        return None


def send_command(ser, cmd):
    """Send command and wait for ACK from Arduino."""
    if not (ser and ser.is_open):
        print(f"[WARN] Serial not open, cannot send: {cmd}")
        return
    ser.write((cmd + "\n").encode())
    print(f"[SERIAL →] {cmd}")
    # Wait up to 3 seconds for ACK
    deadline = time.time() + 3.0
    while time.time() < deadline:
        if ser.in_waiting:
            ack = ser.readline().decode(errors="ignore").strip()
            if ack:
                print(f"[ARDUINO ←] {ack}")
                return
        time.sleep(0.05)
    print(f"[WARN] No ACK received for: {cmd}")


def has_object_in_zone(zone_bgr):
    gray  = cv2.cvtColor(zone_bgr, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(gray, 40, 120)
    return (np.sum(edges > 0) / edges.size) > 0.027


def classify_zone(zone_bgr):
    hsv   = cv2.cvtColor(zone_bgr, cv2.COLOR_BGR2HSV)
    S     = hsv[:, :, 1].astype(float)
    V     = hsv[:, :, 2].astype(float)
    H     = hsv[:, :, 0].astype(float)
    total = S.size

    metal_mask  = (S < 45) & (V > 55) & (V < 245)
    metal_ratio = np.sum(metal_mask) / total

    skin_mask   = ((H < 22) | (H > 160)) & (S > 40) & (S < 180) & (V > 80)
    # Tuned for green plastic (biscuit wrappers, bags)
    green_mask  = (H > 35) & (H < 85) & (S > 50) & (V > 40)
    color_mask  = green_mask
    color_ratio = np.sum(color_mask) / total

    if metal_ratio >= METAL_THRESHOLD and metal_ratio > color_ratio:
        return "metal", metal_ratio
    elif color_ratio >= PLASTIC_THRESHOLD and color_ratio > metal_ratio:
        return "plastic", color_ratio
    return None, 0.0


def draw_zone(frame, zone_rect, label, confirm_count):
    x, y, w, h = zone_rect

    if label == "metal":
        zone_color = (200, 200, 200)
        label_text = "Metal detected"
    elif label == "plastic":
        zone_color = (0, 165, 255)
        label_text = "Plastic detected"
    else:
        zone_color = (80, 80, 80)
        label_text = "Place object here"

    # Zone border
    cv2.rectangle(frame, (x, y), (x+w, y+h), zone_color, 2)

    # Corner accents
    c, t = 20, 3
    for dx, dy in [(0,0),(w,0),(0,h),(w,h)]:
        sx, sy = x+dx, y+dy
        cv2.line(frame, (sx,sy), (sx+(c if dx==0 else -c), sy), zone_color, t)
        cv2.line(frame, (sx,sy), (sx, sy+(c if dy==0 else -c)), zone_color, t)

    # Confirm progress bar
    bar_x, bar_y = x, y+h+8
    filled = int(w * min(confirm_count / CONFIRM_FRAMES, 1.0))
    cv2.rectangle(frame, (bar_x, bar_y), (bar_x+w, bar_y+6), (40,40,40), -1)
    if filled > 0:
        cv2.rectangle(frame, (bar_x, bar_y), (bar_x+filled, bar_y+6), zone_color, -1)

    # Label above zone
    (tw, th), _ = cv2.getTextSize(label_text, cv2.FONT_HERSHEY_SIMPLEX, 0.75, 2)
    cv2.putText(frame, label_text,
                (x + w//2 - tw//2, y - 12),
                cv2.FONT_HERSHEY_SIMPLEX, 0.75, zone_color, 2)


def show_sort_screen(cap, text, color):
    """Black screen with centred text during sort event."""
    ret, f = cap.read()
    overlay = f.copy() if ret else np.zeros((480, 640, 3), dtype=np.uint8)
    cv2.rectangle(overlay, (0,0), (640,480), (0,0,0), -1)
    (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 1.5, 3)
    cv2.putText(overlay, text,
                (320 - tw//2, 255),
                cv2.FONT_HERSHEY_SIMPLEX, 1.5, color, 3)
    cv2.imshow("Waste Segregation", overlay)
    cv2.waitKey(1)


def run():
    # ── Camera ───────────────────────────────────────────────────────────
    print("[INFO] Opening camera...")
    cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
    if not cap.isOpened():
        cap = cv2.VideoCapture(1, cv2.CAP_DSHOW)
        if not cap.isOpened():
            print("[ERROR] No camera found.")
            return
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    print("[OK] Camera opened.")

    # ── Serial ────────────────────────────────────────────────────────────
    ser = connect_serial()

    # ── Window ────────────────────────────────────────────────────────────
    cv2.namedWindow("Waste Segregation", cv2.WINDOW_NORMAL)
    cv2.resizeWindow("Waste Segregation", 640, 480)
    cv2.moveWindow("Waste Segregation", 100, 100)

    # ── Scanning zone ─────────────────────────────────────────────────────
    ZONE_W, ZONE_H = 240, 240
    ZONE_X = (640 - ZONE_W) // 2
    ZONE_Y = (480 - ZONE_H) // 2
    zone_rect = (ZONE_X, ZONE_Y, ZONE_W, ZONE_H)

    # ── Start conveyor ────────────────────────────────────────────────────
    send_command(ser, "START")
    conveyor_running = True

    confirm_count  = 0
    current_label  = None
    last_sort_time = 0          # epoch time of last completed sort
    sorting_active = False      # True while sort screen is showing

    print("\n[INFO] Conveyor running. Place object in the centre box.")
    print("[INFO] Q = quit\n")

    while True:
        ret, frame = cap.read()
        if not ret:
            continue

        now         = time.time()
        in_cooldown = (now - last_sort_time) < COOLDOWN_SECONDS

        # ── Zone analysis (skip during cooldown) ──────────────────────────
        if not in_cooldown:
            zone = frame[ZONE_Y:ZONE_Y+ZONE_H, ZONE_X:ZONE_X+ZONE_W]
            if has_object_in_zone(zone):
                label, conf = classify_zone(zone)
                if label == current_label and label is not None:
                    confirm_count += 1
                else:
                    current_label = label
                    confirm_count  = 1 if label else 0
            else:
                current_label = None
                confirm_count = 0
        else:
            current_label = None
            confirm_count = 0

        # ── Draw UI ───────────────────────────────────────────────────────
        draw_zone(frame, zone_rect, current_label, confirm_count)

        # Top status bar
        cv2.rectangle(frame, (0,0), (640,36), (15,15,15), -1)
        status      = "RUNNING" if conveyor_running else "STOPPED"
        stat_color  = (0, 210, 0) if conveyor_running else (0, 0, 220)
        cv2.putText(frame, f"Conveyor: {status}",
                    (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.7, stat_color, 2)
        if in_cooldown:
            rem = COOLDOWN_SECONDS - (now - last_sort_time)
            cv2.putText(frame, f"Cooldown: {rem:.1f}s",
                        (350, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200,180,0), 2)
        cv2.putText(frame, "Q = quit",
                    (570, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (100,100,100), 1)

        cv2.imshow("Waste Segregation", frame)
        key = cv2.waitKey(1) & 0xFF
        if key == ord('q'):
            break

        # ── Trigger hardware after confirmed detection ─────────────────────
        if confirm_count >= CONFIRM_FRAMES and not in_cooldown and not sorting_active:
            sorting_active = True
            triggered      = current_label
            last_sort_time = now      # ← set BEFORE any blocking calls
            confirm_count  = 0
            current_label  = None

            print(f"\n[DETECTED] {triggered.upper()}")

            if triggered == "metal":
                print("[ACTION] Stopping conveyor → servo actuation")
                send_command(ser, "STOP")
                conveyor_running = False
                show_sort_screen(cap, "Metal detected", (200, 200, 200))
                send_command(ser, "METAL")
                # Wait for servo to finish
                time.sleep(SORT_HOLD_SECONDS)
                send_command(ser, "START")
                conveyor_running = True
                print("[ACTION] Conveyor resumed.\n")

            elif triggered == "plastic":
                print("[ACTION] Plastic — conveyor continues")
                show_sort_screen(cap, "Plastic detected", (0, 165, 255))
                send_command(ser, "RESUME")
                time.sleep(1.0)
                print("[ACTION] Continuing.\n")

            sorting_active = False

    # ── Cleanup ───────────────────────────────────────────────────────────
    send_command(ser, "STOP")
    cap.release()
    cv2.destroyAllWindows()
    if ser:
        ser.close()
    print("[INFO] Exited cleanly.")


if __name__ == "__main__":
    run()
