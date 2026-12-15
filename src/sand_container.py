
import random


class SandContainer:
    def __init__(self, container_id, color, position):
        self.container_id = container_id
        self.color = tuple(color)
        self.x, self.y = position

    def move_to(self, x, y):
        self.x = x
        self.y = y

    def get_position(self):
        return self.x, self.y
