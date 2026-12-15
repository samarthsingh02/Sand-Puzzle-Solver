class SandContainer:
    def __init__(self, container_id, color, shape, position):
        self.container_id = container_id
        self.color = tuple(color)
        self.shape = set(shape)
        self.x, self.y = position

    def move_to(self, x, y):
        self.x = x
        self.y = y

    def get_position(self):
        return self.x, self.y

    def get_cells(self):
        return {
            (self.x + dx, self.y + dy)
            for dx, dy in self.shape
        }
