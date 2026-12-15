class Board:
    def __init__(self, width=7, height=11):
        self.width = width
        self.height = height
        self.containers = []
        self.playable_cells = {
            (x, y)
            for y in range(height)
            for x in range(width)
        }
        self.walls = set()
        self.blocks = []

    def is_inside(self, x, y):
        return (
            0 <= x < self.width
            and 0 <= y < self.height
            and (x, y) in self.playable_cells
        )

    def is_occupied(self, x, y, ignore_block=None,
                    ignore_container=None):
        if (x, y) in self.walls:
            return True

        for block in self.blocks:
            if block is ignore_block:
                continue
            if (x, y) in block.get_cells():
                return True

        for container in self.containers:
            if container is ignore_container:
                continue
            if (x, y) in container.get_cells():
                return True

        return False

    def can_place(self, block, new_x, new_y):
        for dx, dy in block.shape:
            x, y = new_x + dx, new_y + dy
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

    def can_place_container(self, container, new_x, new_y):
        for dx, dy in container.shape:
            x, y = new_x + dx, new_y + dy
            if not self.is_inside(x, y):
                return False
            if self.is_occupied(
                x, y, ignore_container=container
            ):
                return False
        return True

    def add_container(self, container):
        if self.can_place_container(
            container, container.x, container.y
        ):
            self.containers.append(container)
            return True
        return False

    def remove_container(self, container):
        if container in self.containers:
            self.containers.remove(container)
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
        if cell in self.walls or self.is_occupied(x, y):
            return False

        if cell in self.playable_cells:
            self.playable_cells.remove(cell)
        else:
            self.playable_cells.add(cell)
        return True

    def reset(self):
        self.blocks.clear()
        self.walls.clear()
        self.containers.clear()
        self.playable_cells = {
            (x, y)
            for y in range(self.height)
            for x in range(self.width)
        }
