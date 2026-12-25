from collections import deque


class History:
    def __init__(self):
        self.recent = deque(maxlen=10)
        self.skills = {}
        self.total = self.hits = self.right = self.wrong = 0

    def features(self, skill):
        n, hits = self.skills.get(skill, (0, 0))
        overall = self.hits / self.total if self.total else 0.5
        return [sum(self.recent) / len(self.recent) if self.recent else overall,
                hits / n if n else overall, n, self.total, overall,
                self.right, self.wrong]

    def observe(self, skill, correct):
        n, hits = self.skills.get(skill, (0, 0))
        self.skills[skill] = n + 1, hits + correct
        self.total += 1
        self.hits += correct
        self.recent.append(correct)
        self.right = self.right + 1 if correct else 0
        self.wrong = 0 if correct else self.wrong + 1
