# Conveyor-Based Waste Segregation Robot

Real-time metal/plastic waste sorting prototype combining a hybrid **YOLOv8 + HSV** vision pipeline with an **Arduino Uno-controlled conveyor and servo sorting flap**. Validated at TRL-4 (integrated lab prototype, end-to-end detection → decision → actuation).

## What it does

- Captures a fixed 240×240 px region of interest from a webcam feed above the conveyor
- Runs a two-stage hybrid classifier: **YOLOv8** for shape-aware object classification, validated against **HSV colour-space** analysis (metal = low saturation/grey; plastic = green hue band)
- Requires the same classification to hold for **8 consecutive frames** before triggering a sort, eliminating single-frame misclassifications from motion blur or glare
- Sends serial commands to an Arduino Uno, which actuates a two-motor conveyor (via L298N driver) and an MG996R servo sorting flap
- Enforces a **6-second cooldown** after each sort to prevent double-triggering on the same object
- Confirms every command with a serial ACK handshake (9600 baud)

## Tech stack

**Host (Python):** OpenCV, YOLOv8 (Ultralytics), NumPy, PySerial
**Embedded (Arduino, Embedded C++):** Servo library, PWM motor control via L298N, serial command parsing

## System architecture

```
Webcam → 240×240 px centre ROI → Edge-density filter (discard empty belt)
       → YOLOv8 classification → HSV validation → 8-frame confirmation buffer
       → Serial command → Arduino Uno → Conveyor motors / Sorting servo
```

## Hardware

| Component | Role |
|---|---|
| Arduino Uno | Receives serial commands, drives motors/servo |
| L298N Motor Driver | Dual DC motor control (conveyor belt, 12V) |
| MG996R Servo | Sorting flap actuator (10° neutral, 100° deflect) |
| LM2596 Buck Converter | Steps 12V down to 5V for servo/relay |
| Single-Channel Relay | Safety cutoff |
| USB Webcam | 640×480 capture, mounted above conveyor zone |

![Circuit diagram](images/circuit-diagram.jpg)
*12V power architecture — Arduino Uno, L298N, LM2596, relay, servo, dual DC motors*

## Results

- Consistent detection of steel objects (spoon, scissors, tin, coins) and green-hued plastic packaging in controlled lab lighting
- 8-frame confirmation buffer reliably eliminated single-frame false positives
- Stable serial ACK loop — every command confirmed within a 3-second deadline
- Theoretical max throughput ≈ 10 items/min, bounded by the 6-second cooldown window

## Known limitations

- HSV layer is tuned for green-hued plastics; a custom-trained YOLOv8 model would remove this colour dependence
- Binary classifier only (metal vs. plastic) — no multi-class waste streams yet
- Single-object detection; overlapping objects produce undefined behaviour
- Conveyor must stop fully for metal sorting, capping throughput vs. a continuous-belt design

## Future work

- Train a custom YOLOv8 model on a waste-specific dataset (e.g. TrashNet) for colour-independent classification
- Extend to additional waste classes (paper, glass, e-waste) with corresponding actuation channels
- Add object tracking (DeepSORT/ByteTrack) for sorting without stopping the belt
- Migrate inference to edge hardware (Raspberry Pi / Jetson) for standalone operation
- MQTT/HTTP telemetry dashboard for sorting stats and jam/fault alerts

## Repo contents

- [`detection.py`](detection.py) — vision pipeline + decision logic (host side)
- [`conveyor_control.ino`](conveyor_control.ino) — Arduino firmware
- [`docs_final_report.pdf`](docs_final_report.pdf) — full project report
- [`images/`](images) — circuit diagram

## Team

Kabilan V ([@your-github-username](https://github.com/your-github-username)), Rithin R
Machine Vision course project, Dept. of Mechatronics Engineering, VIT Chennai — 2025–26
