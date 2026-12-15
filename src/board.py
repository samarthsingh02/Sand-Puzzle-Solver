
class Board:
    def __init__(self, width=7, height=11):
        self.width = width
        self.height = height
        self.containers = []

        # Every cell is playable initially
        self.playable_cells = {
            (x, y)
            for y in range(height)
            for x in range(width)
        }

        # Static obstacles
        self.walls = set()

        # Movable blocks
        self.blocks = []

    def is_inside(self, x, y):
        return (
            0 <= x < self.width
            and 0 <= y < self.height
            and (x, y) in self.playable_cells
        )

    def is_occupied(self, x, y, ignore_block=None):
        if (x, y) in self.walls:
            return True

        for block in self.blocks:
            if block is ignore_block:
                continue

            if (x, y) in block.get_cells():
                return True

        return False

    def can_place(self, block, new_x, new_y):
        for dx, dy in block.shape:
            x = new_x + dx
            y = new_y + dy

            if not self.is_inside(x, y):
                return False

            if self.is_occupied(x, y, ignore_block=block):
                return False

        return True

    def add_block(self, block):
        if self.can_place(block, block.x, block.y):
            self.blocks.append(block)
            return True

        return False

    def add_wall(self, x, y):
        if not self.is_inside(x, y):
            return False

        if self.is_occupied(x, y):
            return False

        self.walls.add((x, y))
        return True

    def remove_wall(self, x, y):
        if (x, y) in self.walls:
            self.walls.remove((x, y))
            return True

        return False

    def toggle_cell(self, x, y):
        if not (0 <= x < self.width and 0 <= y < self.height):
            return False

        cell = (x, y)

        if cell in self.walls:
            return False

        if self.is_occupied(x, y):
            return False

        if cell in self.playable_cells:
            self.playable_cells.remove(cell)
        else:
            self.playable_cells.add(cell)

        return True

    def reset(self):
        self.blocks.clear()
        self.walls.clear()
        self.playable_cells = {
            (x, y)
            for y in range(self.height)
            for x in range(self.width)
        }
        self.containers.clear()

    def add_container(self, container):
        x, y = container.get_position()

        if not self.is_inside(x, y):
            return False

        if any(c.get_position() == (x, y) for c in self.containers):
            return False

        self.containers.append(container)
        return True

    def remove_container(self, container):
        if container in self.containers:
            self.containers.remove(container)
            return True

        return False
