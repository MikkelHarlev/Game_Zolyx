"""A keyboard-controlled territory game using only Python's standard library."""

import tkinter as tk
from collections import deque
from dataclasses import dataclass
from random import Random


COLS, ROWS = 48, 28
TARGET = 75
PLAYABLE_CELLS = (COLS - 2) * (ROWS - 2)
START = (COLS // 2, 0)
ARROWS = {"Left": (-1, 0), "Right": (1, 0), "Up": (0, -1), "Down": (0, 1)}
GHOST_COLORS = ("#ff779d", "#74e1fc", "#d1a5ff")


@dataclass
class Ghost:
    position: tuple[int, int]
    dx: int
    dy: int


class Game:
    def __init__(self, random=None):
        random = Random() if random is None else random
        self.claimed = {
            (x, y)
            for y in range(ROWS)
            for x in range(COLS)
            if x in (0, COLS - 1) or y in (0, ROWS - 1)
        }
        self.border_size = len(self.claimed)
        self.trail = set()
        self.player = START
        self.anchor = START
        self.lives = 3
        self.result = ""
        positions = random.sample(
            [(x, y) for y in range(5, ROWS - 2) for x in range(2, COLS - 2)], 3
        )
        self.ghosts = [
            Ghost(position, random.choice((-1, 1)), random.choice((-1, 1)))
            for position in positions
        ]

    @property
    def percent(self):
        return 100 * (len(self.claimed) - self.border_size) // PLAYABLE_CELLS

    def move_player(self, direction):
        dx, dy = direction
        x, y = self.player
        destination = (x + dx, y + dy)
        if not (0 <= destination[0] < COLS and 0 <= destination[1] < ROWS):
            return

        self.player = destination
        if destination in self.trail or any(ghost.position == destination for ghost in self.ghosts):
            self.lose_life()
        elif destination in self.claimed:
            if destination == self.anchor and len(self.trail) == 1:
                self.trail.clear()
            self.anchor = destination
            if self.trail:
                self.close_trail()
        else:
            self.trail.add(destination)

    def close_trail(self):
        self.claimed.update(self.trail)
        self.trail.clear()
        # A region stays open if a ghost can reach it without crossing a wall.
        reachable = {ghost.position for ghost in self.ghosts}
        queue = deque(reachable)
        while queue:
            x, y = queue.popleft()
            for dx, dy in ARROWS.values():
                neighbor = (x + dx, y + dy)
                if neighbor not in self.claimed and neighbor not in reachable:
                    reachable.add(neighbor)
                    queue.append(neighbor)

        self.claimed.update(
            (x, y) for y in range(1, ROWS - 1) for x in range(1, COLS - 1)
            if (x, y) not in reachable
        )
        if self.percent >= TARGET:
            self.result = "BANEN ER KLARET"

    def move_ghosts(self):
        for ghost in self.ghosts:
            x, y = ghost.position
            if (x + ghost.dx, y) in self.claimed:
                ghost.dx *= -1
            if (x, y + ghost.dy) in self.claimed:
                ghost.dy *= -1

            horizontal = (x + ghost.dx, y)
            vertical = (x, y + ghost.dy)
            diagonal = (x + ghost.dx, y + ghost.dy)
            can_move_x = horizontal not in self.claimed
            can_move_y = vertical not in self.claimed

            if can_move_x and can_move_y and diagonal not in self.claimed:
                ghost.position = diagonal
            elif can_move_x:
                ghost.position = horizontal
                if can_move_y:
                    ghost.dy *= -1
            elif can_move_y:
                ghost.position = vertical

        if any(ghost.position == self.player or ghost.position in self.trail for ghost in self.ghosts):
            self.lose_life()

    def lose_life(self):
        self.lives -= 1
        self.trail.clear()
        self.player = self.anchor
        if self.lives == 0:
            self.result = "SPILLET ER SLUT"


CELL = 16
LEFT, TOP = 24, 115
FIELD_WIDTH, FIELD_HEIGHT = COLS * CELL, ROWS * CELL
WIDTH, HEIGHT = FIELD_WIDTH + 2 * LEFT, TOP + FIELD_HEIGHT + 60
BACKGROUND = "#121422"
FIELD = "#1a1d31"
GRID = "#22263c"
CLAIMED = "#384e84"
CLAIMED_EDGE = "#556da7"
TRAIL = "#fbc86b"
WHITE = "#f3f1ff"
MUTED = "#b6b9d5"
FONT = "Courier New"

GHOST_PIXELS = (
    ("..##...", ".####..", "#####..", "#o##o#.", "######.", ".#####.", "...###.", ".....##"),
    ("..##...", ".####..", "######.", "#o##o#.", "######.", ".#####.", "..####.", "...##.."),
)


class Arcade:
    def __init__(self, root):
        self.root = root
        root.title("Zolyx Poke")
        root.resizable(False, False)
        self.canvas = tk.Canvas(root, width=WIDTH, height=HEIGHT, bg=BACKGROUND, highlightthickness=0)
        self.canvas.pack()
        self.keys = []
        self.reset()
        root.bind("<KeyPress>", self.key_down)
        root.bind("<KeyRelease>", self.key_up)
        root.bind("<FocusOut>", self.clear_keys)
        self.tick()

    def reset(self):
        self.game = Game()
        self.keys.clear()
        self.started = False
        self.paused = False
        self.pending_direction = None
        self.recovering = 0
        self.ghost_frame = 0
        self.board_dirty = True

    def key_down(self, event):
        key = event.keysym
        if key in self.keys:
            return
        self.keys.append(key)
        if key == "Escape":
            self.root.destroy()
        elif key.lower() == "r" or (key == "Return" and self.game.result):
            self.reset()
        elif key.lower() == "p" and self.started and not self.game.result:
            self.paused = not self.paused
        elif key in ARROWS and not self.paused:
            self.started = True
            self.pending_direction = ARROWS[key]

    def key_up(self, event):
        if event.keysym in self.keys:
            self.keys.remove(event.keysym)

    def clear_keys(self, _event):
        self.keys.clear()
        self.pending_direction = None
        if self.started and not self.game.result:
            self.paused = True

    def tick(self):
        game = self.game
        if self.started and not self.paused and not game.result:
            if self.recovering:
                self.recovering -= 1
            else:
                previous_lives, previous_claimed = game.lives, len(game.claimed)
                direction = self.pending_direction
                self.pending_direction = None
                if direction is None:
                    direction = next((ARROWS[key] for key in reversed(self.keys) if key in ARROWS), None)
                if direction is not None:
                    game.move_player(direction)
                self.ghost_frame += 1
                if game.lives == previous_lives and not game.result and self.ghost_frame % 2 == 0:
                    game.move_ghosts()
                if game.lives < previous_lives:
                    self.recovering = 13
                self.board_dirty |= len(game.claimed) != previous_claimed

        if self.board_dirty:
            self.draw_board()
            self.board_dirty = False
        self.draw_frame()
        self.root.after(50, self.tick)

    def label(self, x, y, text, size, color=WHITE, anchor="w", bold=False):
        weight = "bold" if bold else "normal"
        self.canvas.create_text(x, y, text=text, fill=color, anchor=anchor,
                                font=(FONT, -size, weight), tags="frame")

    def draw_board(self):
        canvas = self.canvas
        canvas.delete("board")
        canvas.create_rectangle(LEFT, TOP, LEFT + FIELD_WIDTH, TOP + FIELD_HEIGHT,
                                fill=FIELD, width=0, tags="board")
        for x in range(LEFT, LEFT + FIELD_WIDTH, CELL * 4):
            canvas.create_line(x, TOP, x, TOP + FIELD_HEIGHT, fill=GRID, tags="board")
        for y in range(TOP, TOP + FIELD_HEIGHT, CELL * 4):
            canvas.create_line(LEFT, y, LEFT + FIELD_WIDTH, y, fill=GRID, tags="board")

        claimed = self.game.claimed
        for y in range(ROWS):
            for x in range(COLS):
                if (x, y) in claimed:
                    px, py = LEFT + x * CELL, TOP + y * CELL
                    canvas.create_rectangle(px, py, px + CELL, py + CELL,
                                            fill=CLAIMED, width=0, tags="board")
                    if (x, y - 1) not in claimed or (x, y + 1) not in claimed:
                        canvas.create_rectangle(px + 2, py + 7, px + CELL - 2, py + 9,
                                                fill=CLAIMED_EDGE, width=0, tags="board")
        canvas.tag_lower("board")

    def draw_frame(self):
        canvas, game = self.canvas, self.game
        canvas.delete("frame")
        self.label(LEFT, 32, "ZOLYX POKE", 30, bold=True)
        self.label(WIDTH - LEFT, 32, f"LIV  {'◆' * game.lives}{'◇' * (3 - game.lives)}", 21, TRAIL, "e")
        self.label(LEFT, 73, f"FELT  {game.percent:02d} %", 18, bold=True)
        self.label(WIDTH - LEFT, 73, f"MÅL  {TARGET} %", 16, MUTED, "e")
        canvas.create_rectangle(LEFT, 93, WIDTH - LEFT, 99, fill=GRID, width=0, tags="frame")
        progress_width = FIELD_WIDTH * min(game.percent, TARGET) / TARGET
        if progress_width:
            canvas.create_rectangle(LEFT, 93, LEFT + progress_width, 99, fill=TRAIL, width=0, tags="frame")

        for x, y in game.trail:
            px, py = LEFT + x * CELL, TOP + y * CELL
            canvas.create_rectangle(px, py, px + CELL, py + CELL, fill=TRAIL, width=0, tags="frame")
        for ghost, color in zip(game.ghosts, GHOST_COLORS):
            self.draw_ghost(ghost, color)

        x, y = game.player
        px, py = LEFT + x * CELL + CELL // 2, TOP + y * CELL + CELL // 2
        canvas.create_polygon(px, py - 7, px + 7, py, px, py + 7, px - 7, py,
                              fill=WHITE, outline=BACKGROUND, width=2, tags="frame")

        footer = TOP + FIELD_HEIGHT + 29
        self.label(LEFT, footer, "PILETASTER  Bevæg og tegn", 15, MUTED)
        self.label(WIDTH - LEFT, footer, "P  Pause    R  Nyt spil", 15, MUTED, "e")
        if game.result:
            self.overlay(game.result, "Tryk Enter for at spille igen")
        elif self.paused:
            self.overlay("PAUSE", "Tryk P for at fortsætte")
        elif not self.started:
            self.overlay("FYLD 75 % AF BANEN", "Luk stregen på kanten eller et udfyldt felt",
                         "Tryk på en piletast for at starte")
        elif self.recovering:
            self.label(WIDTH // 2, TOP + 34, "LIV MISTET", 19, TRAIL, "center", True)

    def draw_ghost(self, ghost, color):
        x, y = ghost.position
        px, py = LEFT + x * CELL + 1, TOP + y * CELL
        for row, pixels in enumerate(GHOST_PIXELS[self.ghost_frame // 3 % 2]):
            for col, pixel in enumerate(pixels if ghost.dx > 0 else pixels[::-1]):
                if pixel != ".":
                    sx, sy = px + 2 * col, py + 2 * row
                    self.canvas.create_rectangle(sx, sy, sx + 2, sy + 2, width=0,
                                                 fill=color if pixel == "#" else BACKGROUND, tags="frame")

    def overlay(self, title, text, prompt=""):
        x, y = WIDTH // 2, TOP + FIELD_HEIGHT // 2
        self.canvas.create_rectangle(x - 252, y - 69, x + 252, y + 69, fill=BACKGROUND,
                                     outline=CLAIMED_EDGE, width=2, tags="frame")
        self.label(x, y - 31, title, 28, TRAIL, "center", True)
        self.label(x, y + 5, text, 16, WHITE, "center")
        if prompt:
            self.label(x, y + 36, prompt, 15, MUTED, "center")


def main():
    root = tk.Tk()
    Arcade(root)
    root.mainloop()


if __name__ == "__main__":
    main()
