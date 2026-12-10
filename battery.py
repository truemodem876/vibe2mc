from collections import deque

class BatteryFilter:
    """Approximate display, raw readings retained separately. Reset on power transitions."""
    def __init__(self):
        self.reset()
    def reset(self):
        self.samples = deque(maxlen=5)
        self.power = None
        self.warned = False
    def update(self, percent, power):
        if not 0 <= percent <= 100:
            raise ValueError('Invalid battery percentage')
        if self.power != power:
            self.samples.clear()
            self.power = power
            if power: self.warned = False
        self.samples.append(percent)
        estimate = round(sum(self.samples)/len(self.samples))
        if estimate >= 15: self.warned = False
        alert = not power and estimate <= 10 and not self.warned
        if alert: self.warned = True
        return estimate, alert
