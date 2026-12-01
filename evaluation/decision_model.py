"""Decision rules mirrored by firmware/src/decision/gesture_decision.cpp."""

POINT_UP = 0
THUMBS_UP = 2
NO_GESTURE = 7
POINT_UP_FIRE = 0.35
THUMBS_UP_FIRE = 0.32


class DecisionModel:
    def __init__(self):
        self.threshold = 0.45
        self.neutral_floor = 0.22
        self.cooldown_ms = 700
        self.enabled = [True] * (NO_GESTURE + 1)
        self.saw_neutral = True
        self.has_fired = False
        self.model_ready = False
        self.suspended = False
        self.last_fired = None
        self.last_fire_ms = 0

    def set_threshold(self, value):
        self.threshold = float(value)
        self._sanitize()

    def set_neutral_floor(self, value):
        self.neutral_floor = float(value)
        self._sanitize()

    def set_cooldown_ms(self, value):
        self.cooldown_ms = int(value)
        self._sanitize()

    def _sanitize(self):
        self.threshold = min(0.95, max(0.40, self.threshold))
        self.neutral_floor = min(self.threshold - 0.05, max(0.05, self.neutral_floor))
        self.cooldown_ms = min(3000, max(200, int(self.cooldown_ms)))

    def update(self, gesture, confidence, now_ms, ble_connected):
        if self.suspended:
            return False, "suspended"
        if not self.model_ready:
            return False, "untrained"
        neutral = gesture == NO_GESTURE or confidence < self.neutral_floor
        if neutral:
            self.saw_neutral = True
            return False, "neutral" if gesture == NO_GESTURE else "uncertain"
        if gesture == THUMBS_UP:
            need = THUMBS_UP_FIRE
        elif gesture == POINT_UP:
            need = POINT_UP_FIRE
        else:
            need = self.threshold
        if confidence < need:
            return False, "low_confidence"
        if gesture >= NO_GESTURE:
            return False, "neutral"
        if not self.enabled[gesture]:
            return False, "disabled"
        if (not self.saw_neutral) and self.last_fired == gesture:
            return False, "hold"
        if self.has_fired and (now_ms - self.last_fire_ms) < self.cooldown_ms:
            return False, "cooldown"
        if not ble_connected:
            return False, "no_ble"
        self.last_fired = gesture
        self.saw_neutral = False
        self.has_fired = True
        self.last_fire_ms = now_ms
        return True, "ok"
