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

    @staticmethod
    def _cells_touch(cells_a, cells_b):
        """Return True when two shapes share an edge (not just a corner)."""
        for x, y in cells_a:
            if (
                (x + 1, y) in cells_b
                or (x - 1, y) in cells_b
                or (x, y + 1) in cells_b
                or (x, y - 1) in cells_b
            ):
                return True
        return False

    @staticmethod
    def _set_container_cells(container, cells):
        min_x = min(x for x, y in cells)
        min_y = min(y for x, y in cells)
        container.x = min_x
        container.y = min_y
        container.shape = {
            (x - min_x, y - min_y)
            for x, y in cells
        }

    def add_container(self, container):
        if not self.can_place_container(
            container, container.x, container.y
        ):
            return False

        self.containers.append(container)
        merged_cells = set(container.get_cells())

        # Adjacent containers of the same colour become one object.
        # Repeat because one merge can connect to another container.
        changed = True
        while changed:
            changed = False
            for other in list(self.containers):
                if other is container or other.color != container.color:
                    continue

                other_cells = other.get_cells()
                if self._cells_touch(merged_cells, other_cells):
                    merged_cells.update(other_cells)
                    self.containers.remove(other)
                    changed = True

        self._set_container_cells(container, merged_cells)
        return True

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
