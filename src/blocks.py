
class Block:
    def __init__(self, block_id, color, shape, position):
        self.block_id = block_id
        self.color = color

        # Shape is a list of relative grid coordinates
        self.shape = shape

        # Top-left position on the board
        self.x, self.y = position

    def get_cells(self):
        """Return all board coordinates occupied by this block."""
        return [
            (self.x + dx, self.y + dy)
            for dx, dy in self.shape
        ]

    def move_to(self, x, y):
        self.x = x
        self.y = y

    def __repr__(self):
        return (
            f"Block(id={self.block_id}, "
            f"position=({self.x}, {self.y}), "
            f"cells={self.get_cells()})"
        )


# Some example shapes for testing

SHAPES = {
    "square": [
        (0, 0), (1, 0),
        (0, 1), (1, 1)
    ],

    "horizontal": [
        (0, 0), (1, 0)
    ],

    "vertical": [
        (0, 0), (0, 1)
    ],

    "L_shape": [
        (0, 0),
        (0, 1),
        (1, 1)
    ],

    "single": [
        (0, 0)
    ]
}
