#include <Arduino.h>
#include <esp_heap_caps.h>
#include <math.h>
#include <stdio.h>
#include <string.h>

#include "ble_hid/ble_keyboard.h"
#include "camera/camera_manager.h"
#include "config/board_config.h"
#include "config/gesture_config.h"
#include "decision/gesture_decision.h"
#include "gesture_recognition/gesture_classifier.h"
#include "gesture_recognition/landmark_classifier.h"
#include "preprocessing/image_processing.h"
#include "telemetry/telemetry.h"

namespace {

Telemetry g_telemetry;
CameraManager g_camera;
BleKeyboard g_keyboard;
GestureDecision g_decision;
GestureClassifier g_classifier;
LandmarkClassifier g_landmarks;
PreparedFrame g_prepared;

bool g_preview = true;
bool g_swap = false;
bool g_saw_frame = false;
uint32_t g_last_status_ms = 0;
uint32_t g_last_preview_ms = 0;
bool g_want_frame = false;
HandWindow g_hand = {};
uint32_t g_hand_ms = 0;
float g_landmark_features[42];
bool g_landmarks_ready = false;
uint32_t g_landmark_seq = 0;
uint32_t g_decided_seq = 0;
uint32_t g_landmark_ms = 0;
const char* g_active_model = "none";

Classification idleGesture() {
  Classification result = {};
  result.id = kGestureNone;
  result.confidence = 1.0f;
  result.model_ready = true;
  result.scores[kGestureNone] = 1.0f;
  return result;
}

float featX(const float* features, int index) { return features[index * 2]; }

float featDist(const float* features, int a, int b) {
  const float dx = featX(features, a) - featX(features, b);
  const float dy = features[a * 2 + 1] - features[b * 2 + 1];
  return sqrtf(dx * dx + dy * dy);
}

float fromWrist(const float* features, int index) { return featDist(features, index, 0); }

bool fingerExtended(const float* features, int tip, int pip, int mcp) {
  return fromWrist(features, tip) > fromWrist(features, pip) * 1.12f &&
         featDist(features, tip, mcp) > featDist(features, pip, mcp);
}

// Index up is one finger. Index down is that finger reaching down, not a thumbs-down.
// Open palm is a spread hand with the thumb out.
// Thumb left and thumb right need the thumb stretched sideways. A tucked fist does not.
bool poseMatchesHand(GestureId id, const float* features) {
  const bool index = fingerExtended(features, 8, 6, 5);
  const bool middle = fingerExtended(features, 12, 10, 9);
  const bool ring = fingerExtended(features, 16, 14, 13);
  const bool pinky = fingerExtended(features, 20, 18, 17);
  const bool thumb = fingerExtended(features, 4, 3, 2);
  const bool folded = !index && !middle && !ring && !pinky;
  const float thumb_x = featX(features, 4);
  if (id == kGestureFist) return false;
  if (id == kGestureThumbLeft) return folded && thumb && thumb_x <= -0.50f;
  if (id == kGestureThumbRight) return folded && thumb && thumb_x >= 0.50f;
  if (id == kGesturePointUp) return index && !middle && !ring && !pinky;
  if (id == kGesturePointDown) {
    // Index down reaches the index well past its knuckle. Recorded index-down
    // frames drop at least about 0.7; a fist, including thumbs down, stays near 0.1.
    const float index_drop = features[8 * 2 + 1] - features[5 * 2 + 1];
    return index_drop >= 0.35f;
  }
  if (id == kGestureOpenPalm) {
    if (!(index && middle && ring && pinky && thumb)) return false;
    const int tips[4] = {8, 12, 16, 20};
    float closest = 1.0f;
    for (int i = 0; i < 3; ++i) {
      const float gap = fabsf(featX(features, tips[i]) - featX(features, tips[i + 1]));
      if (gap < closest) closest = gap;
    }
    return closest >= 0.07f;
  }
  return true;
}

void setLed(bool on) {
  const bool level = TOUCHLESS_LED_ACTIVE_HIGH ? on : !on;
  digitalWrite(TOUCHLESS_LED_GPIO, level ? HIGH : LOW);
}

void blink(int count, int on_ms, int off_ms) {
  for (int i = 0; i < count; ++i) {
    setLed(true);
    delay(on_ms);
    setLed(false);
    delay(off_ms);
  }
}

GestureId gestureFromName(const char* name) {
  for (int i = 0; i < kGestureCount; ++i) {
    if (strcmp(kBindings[i].name, name) == 0) return kBindings[i].id;
  }
  return kGestureCount;
}

uint8_t hidFromTestKey(const char* key) {
  if (strcmp(key, "up") == 0) return kHidArrowUp;
  if (strcmp(key, "down") == 0) return kHidArrowDown;
  if (strcmp(key, "left") == 0) return kHidArrowLeft;
  if (strcmp(key, "right") == 0) return kHidArrowRight;
  if (strcmp(key, "l") == 0) return kHidKeyL;
  if (strcmp(key, "m") == 0) return kHidKeyM;
  if (strcmp(key, "space") == 0) return kHidSpace;
  return 0;
}

const char* testKeyName(const char* key) {
  if (strcmp(key, "up") == 0) return "ArrowUp";
  if (strcmp(key, "down") == 0) return "ArrowDown";
  if (strcmp(key, "left") == 0) return "ArrowLeft";
  if (strcmp(key, "right") == 0) return "ArrowRight";
  if (strcmp(key, "l") == 0) return "KeyL";
  if (strcmp(key, "m") == 0) return "KeyM";
  if (strcmp(key, "space") == 0) return "Space";
  return "";
}

void publishStatus() {
  StatusReport report = {};
  report.camera_ok = g_camera.ok();
  report.sensor_name = g_camera.sensorName();
  report.sensor_pid = g_camera.sensorPid();
  report.frame_w = g_camera.frameWidth();
  report.frame_h = g_camera.frameHeight();
  report.ble_state = g_keyboard.state();
  // Either on-device model satisfies "no laptop inference" for the closed loop.
  report.model_ready = g_classifier.ready() || g_landmarks.ready();
  report.model_domain = g_active_model;
  report.model_checksum = g_classifier.ready() ? g_classifier.checksum() : g_landmarks.checksum();
  report.keys_suspended = g_decision.suspended();
  report.preview_on = g_preview;
  report.heap_free = ESP.getFreeHeap();
  report.psram_free = ESP.getFreePsram();
  report.sketch_size = ESP.getSketchSize();
  report.threshold = g_decision.threshold();
  report.neutral_floor = g_decision.neutralFloor();
  report.cooldown_ms = g_decision.cooldownMs();
  report.capture_failures = g_camera.captureFailures();
  g_telemetry.status(report);
}

void handle(const DeviceCommand& command) {
  switch (command.type) {
    case DeviceCommand::kFrame:
      g_want_frame = true;
      g_telemetry.ack("frame", g_camera.ok(), g_camera.ok() ? "queued" : "camera_off");
      break;
    case DeviceCommand::kKeyTest: {
      const uint8_t hid = hidFromTestKey(command.key);
      if (hid == 0) {
        g_telemetry.ack("keytest", false, "unknown_key");
        break;
      }
      if (!g_keyboard.connected()) {
        g_telemetry.ack("keytest", false, "no_ble");
        break;
      }
      const bool sent = g_keyboard.tap(hid);
      g_telemetry.ack("keytest", sent, sent ? "sent" : "failed");
      if (sent) g_telemetry.keyEvent("manual", testKeyName(command.key), "MANUAL");
      break;
    }
    case DeviceCommand::kSet:
      if (strcmp(command.name, "threshold") == 0) g_decision.setThreshold(command.number);
      else if (strcmp(command.name, "neutral_floor") == 0) g_decision.setNeutralFloor(command.number);
      else if (strcmp(command.name, "cooldown_ms") == 0) g_decision.setCooldownMs((uint32_t)command.number);
      else if (strcmp(command.name, "preview") == 0) g_preview = command.number >= 0.5f;
      else {
        g_telemetry.ack("set", false, "unknown");
        break;
      }
      g_telemetry.ack("set", true, command.name);
      break;
    case DeviceCommand::kGesture: {
      const GestureId id = gestureFromName(command.name);
      if (id >= kGestureNone) {
        g_telemetry.ack("gesture", false, "unknown");
        break;
      }
      g_decision.setEnabled(id, command.flag != 0);
      g_telemetry.ack("gesture", true, command.name);
      break;
    }
    case DeviceCommand::kOrient:
      g_swap = command.swap != 0;
      g_camera.setOrientation(command.vflip != 0, command.hmirror != 0);
      g_telemetry.ack("orient", true, "ok");
      break;
    case DeviceCommand::kForget:
      g_keyboard.forget();
      g_telemetry.ack("forget", true, "bonds_cleared");
      break;
    case DeviceCommand::kStatus:
      publishStatus();
      g_telemetry.ack("status", true, "ok");
      break;
    case DeviceCommand::kSuspend:
      g_decision.setSuspended(command.number >= 0.5f);
      g_telemetry.ack("suspend", true, g_decision.suspended() ? "paused" : "live");
      break;
    case DeviceCommand::kCrop:
      g_hand.present = command.flag != 0;
      g_hand.x = command.crop_x;
      g_hand.y = command.crop_y;
      g_hand.w = command.crop_w;
      g_hand.h = command.crop_h;
      g_hand_ms = millis();
      break;
    case DeviceCommand::kLandmarks:
      g_hand.present = command.flag != 0;
      g_landmark_seq++;
      g_landmarks_ready = command.flag != 0 && command.landmark_count == 42;
      if (g_landmarks_ready) {
        memcpy(g_landmark_features, command.landmarks, sizeof(g_landmark_features));
        g_landmark_ms = millis();
      }
      break;
    case DeviceCommand::kNone:
      break;
  }
}

void runVision() {
  CameraSnapshot snapshot = {};
  if (!g_camera.capture(&snapshot)) {
    g_telemetry.log("error", "Camera capture returned no frame.");
    return;
  }
  const uint32_t started = micros();
  const uint32_t now_preview = millis();
  const bool send_color = snapshot.layout == kPixelsJpeg && g_preview &&
                          (uint32_t)(now_preview - g_last_preview_ms) > 30;
  uint8_t* jpeg_copy = nullptr;
  size_t jpeg_len = 0;
  int jpeg_w = 0;
  int jpeg_h = 0;
  if (send_color && snapshot.length >= 32 && snapshot.length <= 100000) {
    jpeg_copy = (uint8_t*)heap_caps_malloc(snapshot.length, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    if (jpeg_copy != nullptr) {
      memcpy(jpeg_copy, snapshot.data, snapshot.length);
      jpeg_len = snapshot.length;
      jpeg_w = snapshot.width;
      jpeg_h = snapshot.height;
    }
  }
  const bool hand_now = g_hand.present && (uint32_t)(millis() - g_hand_ms) < 700;
  HandWindow window = g_hand;
  window.present = hand_now;
  const bool prepared = prepareModelInput(snapshot.data, snapshot.width, snapshot.height, snapshot.length,
                                          snapshot.layout, g_swap, &window, &g_prepared);
  g_camera.release();
  if (jpeg_copy != nullptr) {
    g_telemetry.frameJpeg(jpeg_copy, jpeg_len, jpeg_w, jpeg_h);
    free(jpeg_copy);
    jpeg_copy = nullptr;
    g_last_preview_ms = millis();
  }
  if (!prepared) {
    g_telemetry.log("error", "Could not scale this frame to the model input.");
    return;
  }
  if (!g_saw_frame) {
    uint32_t checksum = 0;
    for (int i = 0; i < TOUCHLESS_MODEL_INPUT * TOUCHLESS_MODEL_INPUT; ++i) checksum += g_prepared.preview[i];
    char message[96];
    snprintf(message, sizeof(message), "Camera frame %dx%d scaled to %d checksum %lu", snapshot.width, snapshot.height,
             TOUCHLESS_MODEL_INPUT, (unsigned long)checksum);
    g_telemetry.log("info", message);
    g_saw_frame = true;
    setLed(true);
  }

  const uint32_t infer_started = micros();
  Classification result = {};
  // The learned model on the board picks the pose. Finger rules do not replace it.
  // No hand in frame stays idle so an empty picture cannot become a key.
  const bool bridge_recent = g_hand_ms != 0 && (uint32_t)(millis() - g_hand_ms) < 1000;
  const bool landmark_now = g_landmarks_ready && (uint32_t)(millis() - g_landmark_ms) < 700;
  if (landmark_now && g_landmarks.ready()) {
    result = g_landmarks.classify(g_landmark_features);
    if (!poseMatchesHand(result.id, g_landmark_features)) {
      result = idleGesture();
      g_active_model = "unrecognized";
    } else {
      g_active_model = g_landmarks.domain();
    }
  } else if (bridge_recent && !hand_now) {
    result = idleGesture();
    g_active_model = "no_hand";
  } else if (g_classifier.ready()) {
    result = g_classifier.classify(g_prepared.model);
    g_active_model = g_classifier.domain();
  } else {
    result.id = kGestureNone;
    result.confidence = 1.0f;
    result.model_ready = false;
    result.scores[kGestureNone] = 1.0f;
    g_active_model = "none";
  }
  if (result.id == kGestureFist) {
    result = idleGesture();
    g_active_model = "unrecognized";
  }
  const uint32_t inference_us = micros() - infer_started;
  DecisionOutcome outcome = {false, "waiting"};
  if (g_landmark_seq != g_decided_seq) {
    g_decided_seq = g_landmark_seq;
    outcome = g_decision.update(result.id, result.confidence, millis(), g_keyboard.connected());
  }

  bool fired = false;
  const char* key_name = "";
  if (outcome.send_key && result.id < kGestureCount && kBindings[result.id].sends_key) {
    const GestureBinding& binding = kBindings[result.id];
    fired = g_keyboard.tap(binding.hid);
    key_name = binding.key_name;
    if (fired) {
      g_telemetry.keyEvent("gesture", key_name, binding.name);
      setLed(true);
    }
  }

  InferenceReport report = {};
  report.gesture = result.model_ready ? result.id : kGestureNone;
  report.confidence = result.confidence;
  report.scores = result.scores;
  report.inference_us = inference_us;
  report.e2e_us = fired ? (micros() - started) : 0;
  report.fired = fired;
  report.decision = outcome.reason;
  report.key_name = key_name;
  g_telemetry.inference(report);

  if (g_want_frame) {
    g_telemetry.frame(g_prepared.preview, g_prepared.width, g_prepared.height);
    g_want_frame = false;
  }
  setLed(false);
}

}  // namespace

void setup() {
  Serial.setTxBufferSize(16384);
  Serial.begin(TOUCHLESS_BAUD);
  delay(400);
  pinMode(TOUCHLESS_LED_GPIO, OUTPUT);
  setLed(false);
  g_telemetry.begin();
  g_decision.reset();
  g_telemetry.boot();

  if (!g_camera.begin()) {
    g_telemetry.log("error", g_camera.error());
    blink(6, 80, 80);
  } else {
    char message[96];
    snprintf(message, sizeof(message), "Camera ready, sensor %s pid 0x%04X", g_camera.sensorName(),
             g_camera.sensorPid());
    g_telemetry.log("info", message);
    blink(2, 120, 120);
  }

  g_keyboard.begin();
  const bool cnn_ok = g_classifier.begin();
  const bool landmark_ok = g_landmarks.begin();
  g_decision.setModelReady(cnn_ok || landmark_ok);
  if (cnn_ok) {
    g_active_model = g_classifier.domain();
    g_telemetry.log("info", "On-device CNN gesture model is ready (standalone closed loop).");
  }
  if (landmark_ok) {
    g_telemetry.log("info", "Landmark gesture model is ready (optional bridge assist).");
  }
  if (!cnn_ok && !landmark_ok) {
    g_telemetry.log("info", "No trained on-device model. Keys stay off until you train and reflash.");
  }
  g_telemetry.log("info", "Bluetooth keyboard is advertising as Touchless Keys.");
  publishStatus();
}

void loop() {
  g_keyboard.service();
  DeviceCommand command = {};
  while (g_telemetry.poll(&command)) handle(command);

  if (g_camera.ok()) {
    static uint32_t last_vision_ms = 0;
    if ((uint32_t)(millis() - last_vision_ms) >= 20) {
      runVision();
      last_vision_ms = millis();
    }
  } else if (g_want_frame) {
    g_want_frame = false;
  } else {
    setLed(((millis() / 150) % 2) == 0);
    delay(40);
  }

  if ((uint32_t)(millis() - g_last_status_ms) > 1000) {
    publishStatus();
    g_last_status_ms = millis();
  }
}
