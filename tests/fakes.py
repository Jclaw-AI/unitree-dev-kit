"""Fake unitree_sdk2py clients for testing the SDK drivers without hardware."""


class FakeSport:
    def __init__(self, fail=None):
        self.calls = []
        self.fail = fail or set()

    def __getattr__(self, name):
        def method(*args):
            self.calls.append((name, args))
            return 1 if name in self.fail else 0
        return method


class FakeLoco:
    def __init__(self):
        self.calls = []

    def SetFsmId(self, fsm_id):
        self.calls.append(("SetFsmId", fsm_id))
        return 0

    def SetVelocity(self, vx, vy, w, duration=1.0):
        self.calls.append(("SetVelocity", (vx, vy, w, duration)))
        return 0

    def SetTaskId(self, task_id):
        self.calls.append(("SetTaskId", task_id))
        return 0
