/*
  Waste Segregation Controller
  ─────────────────────────────
  Commands:
    START  → run conveyor
    STOP   → stop conveyor
    METAL  → actuate servo, then resume conveyor
    RESUME → resume conveyor (plastic path)

  Every command sends back an ACK so Python can confirm receipt.
*/

#include <Servo.h>

// ── Pins ─────────────────────────────────────────────────────────────────────
const int ENA = 5;
const int IN1 = 6;
const int IN2 = 7;
const int ENB = 9;
const int IN3 = 10;
const int IN4 = 11;
const int SERVO_PIN = 3;

// ── Servo angles — TUNE THESE for your physical flap ─────────────────────────
const int SERVO_NEUTRAL = 10;    // resting position
const int SERVO_METAL   = 100;   // deflect to metal bin
const int SERVO_HOLD_MS = 2000;  // ms to hold deflected

// ── Motor speed 0–255 ─────────────────────────────────────────────────────────
const int MOTOR_SPEED = 200;

Servo sortServo;

// ─────────────────────────────────────────────────────────────────────────────

void conveyorStart() {
  // Motor A forward
  digitalWrite(IN1, HIGH);
  digitalWrite(IN2, LOW);
  analogWrite(ENA, MOTOR_SPEED);
  // Motor B forward
  digitalWrite(IN3, HIGH);
  digitalWrite(IN4, LOW);
  analogWrite(ENB, MOTOR_SPEED);
  Serial.println("ACK:RUNNING");
}

void conveyorStop() {
  analogWrite(ENA, 0);
  analogWrite(ENB, 0);
  digitalWrite(IN1, LOW);
  digitalWrite(IN2, LOW);
  digitalWrite(IN3, LOW);
  digitalWrite(IN4, LOW);
  Serial.println("ACK:STOPPED");
}

void servoNeutral() {
  sortServo.attach(SERVO_PIN);
  sortServo.write(SERVO_NEUTRAL);
  delay(400);
  sortServo.detach();   // detach kills jitter / continuous spin on startup
}

void actuateServo() {
  sortServo.attach(SERVO_PIN);
  sortServo.write(SERVO_METAL);
  delay(SERVO_HOLD_MS);
  sortServo.write(SERVO_NEUTRAL);
  delay(400);
  sortServo.detach();
  Serial.println("ACK:SERVO_DONE");
}

// ─────────────────────────────────────────────────────────────────────────────

void setup() {
  Serial.begin(9600);

  pinMode(ENA, OUTPUT); pinMode(IN1, OUTPUT); pinMode(IN2, OUTPUT);
  pinMode(ENB, OUTPUT); pinMode(IN3, OUTPUT); pinMode(IN4, OUTPUT);

  // Park servo at neutral immediately — stops startup spinning
  servoNeutral();

  // Small delay so Python's 2s sleep catches the READY message
  delay(500);
  Serial.println("READY");

  // Auto-start conveyor on power up
  conveyorStart();
}

void loop() {
  if (Serial.available() > 0) {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();

    if (cmd == "START") {
      conveyorStart();

    } else if (cmd == "STOP") {
      conveyorStop();

    } else if (cmd == "METAL") {
      // Conveyor already stopped by Python before this command
      actuateServo();
      conveyorStart();      // resume after sorting

    } else if (cmd == "RESUME") {
      conveyorStart();

    } else {
      Serial.print("ERR:UNKNOWN:");
      Serial.println(cmd);
    }
  }
}
