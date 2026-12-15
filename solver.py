"""Search engine for the Sand Puzzle Solver.

A* uses static target-path distances plus obstacle-aware guidance. The
obstacle guidance only changes search order; it never removes legal states.
BFS remains available as a reference algorithm.
"""

from collections import deque
from heapq import heappop, heappush
from itertools import count
from threading import Event
from time import monotonic


class Solver:
    DIRECTIONS = ((0, -1), (0, 1), (-1, 0), (1, 0))

    def __init__(self, board):
        self.board = board
        self.blocks = list(board.blocks)
        self.block_ids = [b.block_id for b in self.blocks]
        self.shapes = [tuple(b.shape) for b in self.blocks]

        fixed_cells = set(board.walls)
        for container in board.containers:
            fixed_cells.update(container.get_cells())
        for y in range(board.height):
            for x in range(board.width):
                if (x, y) not in board.playable_cells:
                    fixed_cells.add((x, y))

        self.fixed_mask = 0
        for x, y in fixed_cells:
            if 0 <= x < board.width and 0 <= y < board.height:
                self.fixed_mask |= 1 << (y * board.width + x)

        self.position_masks = []
        self.valid_positions = []
        self.neighbours = []
        self._build_position_masks()

    def _build_position_masks(self):
        width, height = self.board.width, self.board.height
        for shape in self.shapes:
            masks = {}
            for y in range(height):
                for x in range(width):
                    mask = 0
                    valid = True
                    for dx, dy in shape:
                        cx, cy = x + dx, y + dy
                        if not (0 <= cx < width and 0 <= cy < height):
                            valid = False
                            break
                        if (cx, cy) not in self.board.playable_cells:
                            valid = False
                            break
                        bit = 1 << (cy * width + cx)
                        if self.fixed_mask & bit:
                            valid = False
                            break
                        mask |= bit
                    if valid:
                        masks[(x, y)] = mask

            positions = set(masks)
            adjacent = {}
            for x, y in positions:
                adjacent[(x, y)] = tuple(
                    (x + dx, y + dy)
                    for dx, dy in self.DIRECTIONS
                    if (x + dx, y + dy) in positions
                )
            self.position_masks.append(masks)
            self.valid_positions.append(positions)
            self.neighbours.append(adjacent)

    def _target_index(self, target_block):
        if isinstance(target_block, int):
            return next((i for i, b in enumerate(self.blocks)
                         if b.block_id == target_block), None)
        return next((i for i, b in enumerate(self.blocks)
                     if b is target_block), None)

    def _valid_move(self, state, block_index, new_position, occupied_mask):
        new_mask = self.position_masks[block_index].get(new_position)
        if new_mask is None:
            return False
        own_mask = self.position_masks[block_index][state[block_index]]
        return (new_mask & (occupied_mask ^ own_mask)) == 0

    def _build_target_distances(self, target_index, destination):
        """Shortest target-anchor distances with movable blocks ignored.

        This is a relaxed version of the puzzle. If the target cannot reach
        the destination even with every other block removed, no solution is
        possible in the real puzzle.
        """
        distances = {destination: 0}
        queue = deque([destination])
        adjacent = self.neighbours[target_index]
        while queue:
            position = queue.popleft()
            next_distance = distances[position] + 1
            for neighbour in adjacent[position]:
                if neighbour not in distances:
                    distances[neighbour] = next_distance
                    queue.append(neighbour)
        return distances

    def _path_obstacle_guidance(self, state, target_index, distances):
        """Describe blockers on the next steps of shortest static target paths.

        Returns (blocker_count, blocked_cell_count). This is deliberately a
        tie-break/search-order signal, not a pruning rule, so it cannot make
        a valid puzzle appear impossible.
        """
        target_position = state[target_index]
        current_distance = distances.get(target_position)
        if current_distance is None or current_distance == 0:
            return 0, 0

        occupied_by_block = [
            self.position_masks[i][position]
            for i, position in enumerate(state)
        ]
        candidates = []
        for next_position in self.neighbours[target_index][target_position]:
            if distances.get(next_position) != current_distance - 1:
                continue
            target_next_mask = self.position_masks[target_index][next_position]
            blockers = 0
            blocked_cells = 0
            for i, other_mask in enumerate(occupied_by_block):
                if i == target_index:
                    continue
                overlap = target_next_mask & other_mask
                if overlap:
                    blockers += 1
                    blocked_cells += overlap.bit_count()
            candidates.append((blockers, blocked_cells))

        return min(candidates) if candidates else (0, 0)

    def solve(self, target_block, destination, max_states=None,
              algorithm="astar", cancel_event=None, progress_callback=None):
        """Compatibility API: return a move list, or None if not solved."""
        result = self.solve_detailed(
            target_block, destination, max_states=max_states,
            algorithm=algorithm, cancel_event=cancel_event,
            progress_callback=progress_callback
        )
        return result["moves"] if result["status"] == "solved" else None

    def solve_detailed(self, target_block, destination, max_states=None,
                       algorithm="astar", cancel_event=None,
                       progress_callback=None, progress_interval=5000):
        """Search until solved, exhausted, cancelled, or an optional cap hit.

        max_states=None means no artificial state-count limit. Status values:
        solved, no_solution, limit_reached, cancelled.
        """
        algorithm = algorithm.lower()
        if algorithm not in ("astar", "bfs"):
            raise ValueError("algorithm must be 'astar' or 'bfs'.")
        if max_states is not None and max_states < 1:
            raise ValueError("max_states must be positive or None.")

        target_index = self._target_index(target_block)
        if target_index is None:
            raise ValueError("Target block was not found.")
        destination = tuple(destination)
        if destination not in self.valid_positions[target_index]:
            raise ValueError("The target block cannot fit at that destination.")

        start_state = tuple((b.x, b.y) for b in self.blocks)
        started = monotonic()
        stats = {
            "algorithm": algorithm, "explored": 0, "discovered": 1,
            "frontier": 1, "elapsed": 0.0, "states_per_second": 0.0,
            "target_distance": 0, "path_blockers": 0,
            "blocked_cells": 0,
        }

        if start_state[target_index] == destination:
            stats["target_distance"] = 0
            return self._finish("solved", [], stats, started, 0)

        distances = self._build_target_distances(target_index, destination)
        if start_state[target_index] not in distances:
            # Sound early rejection: fixed board geometry alone blocks every
            # possible route, even if all other movable blocks disappeared.
            return self._finish("no_solution", None, stats, started, 0)

        def guidance(state):
            distance = distances[state[target_index]]
            blockers, blocked_cells = self._path_obstacle_guidance(
                state, target_index, distances
            )
            return distance, blockers, blocked_cells

        start_h, start_blockers, start_blocked_cells = guidance(start_state)
        stats.update({
            "target_distance": start_h,
            "path_blockers": start_blockers,
            "blocked_cells": start_blocked_cells,
        })

        parents = {start_state: None}
        g_score = {start_state: 0}
        serial = count()

        if algorithm == "bfs":
            frontier = deque([start_state])
            frontier_size = lambda: len(frontier)
            pop_state = lambda: frontier.popleft()
            push_state = lambda state, _priority: frontier.append(state)
        else:
            frontier = []
            heappush(frontier, (start_h, start_blockers, start_blocked_cells,
                                0, next(serial), start_state))
            frontier_size = lambda: len(frontier)

            def pop_state():
                while frontier:
                    _, _, _, queued_cost, _, queued_state = heappop(frontier)
                    if queued_cost == g_score.get(queued_state):
                        return queued_state
                return None

            def push_state(state, priority, blockers=0, blocked_cells=0):
                # Guidance is calculated by the caller exactly once per
                # improved state, then passed here for heap ordering.
                heappush(frontier, (priority, blockers, blocked_cells,
                                    g_score[state], next(serial), state))

        goal_state = None
        while frontier:
            if cancel_event is not None and cancel_event.is_set():
                return self._finish("cancelled", None, stats, started, frontier_size())

            state = pop_state()
            if state is None:
                break
            current_cost = g_score[state]
            stats["explored"] += 1

            if state[target_index] == destination:
                goal_state = state
                break

            occupied_mask = 0
            for i, position in enumerate(state):
                occupied_mask |= self.position_masks[i][position]

            for block_index, (x, y) in enumerate(state):
                for new_position in self.neighbours[block_index][(x, y)]:
                    if not self._valid_move(state, block_index, new_position,
                                            occupied_mask):
                        continue

                    next_state_list = list(state)
                    next_state_list[block_index] = new_position
                    next_state = tuple(next_state_list)
                    tentative_cost = current_cost + 1
                    if tentative_cost >= g_score.get(next_state, float("inf")):
                        continue

                    move = (self.block_ids[block_index], (x, y), new_position)
                    g_score[next_state] = tentative_cost
                    parents[next_state] = (state, move)

                    if algorithm == "astar":
                        h, blockers, blocked_cells = guidance(next_state)
                        # Primary key remains the admissible A* score. The
                        # obstacle terms only break ties between equally
                        # promising states; they never prune a state.
                        push_state(next_state, tentative_cost + h,
                                   blockers, blocked_cells)
                    else:
                        push_state(next_state, 0)

            stats["discovered"] = len(g_score)
            stats["frontier"] = frontier_size()

            if max_states is not None and len(g_score) >= max_states:
                return self._finish("limit_reached", None, stats, started,
                                    frontier_size())

            if progress_callback and stats["explored"] % progress_interval == 0:
                elapsed = monotonic() - started
                stats["elapsed"] = elapsed
                stats["states_per_second"] = stats["explored"] / max(elapsed, 1e-9)
                h, blockers, blocked_cells = guidance(state)
                stats["target_distance"] = h
                stats["path_blockers"] = blockers
                stats["blocked_cells"] = blocked_cells
                progress_callback(dict(stats))

        if goal_state is None:
            return self._finish("no_solution", None, stats, started, 0)

        final_distance, final_blockers, final_blocked_cells = guidance(goal_state)
        stats["target_distance"] = final_distance
        stats["path_blockers"] = final_blockers
        stats["blocked_cells"] = final_blocked_cells

        moves = []
        current = goal_state
        while parents[current] is not None:
            previous, move = parents[current]
            moves.append(move)
            current = previous
        moves.reverse()
        return self._finish("solved", moves, stats, started, frontier_size())

    @staticmethod
    def _finish(status, moves, stats, started, frontier_count):
        elapsed = monotonic() - started
        stats["elapsed"] = elapsed
        stats["states_per_second"] = stats["explored"] / max(elapsed, 0.001)
        stats["frontier"] = frontier_count
        return {"status": status, "moves": moves, "stats": dict(stats)}
