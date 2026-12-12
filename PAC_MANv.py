import math
import os
import random
import sys
import numpy as np
import pygame

# ==========================================
# CONFIGURACIÓN GENERAL Y PALETA NEÓN
# ==========================================
TILE_SIZE = 28
# El récord se guarda en un archivo junto a este código
RECORD_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pacman_record.txt")
LEVEL_CLEAR_TIME = 2.5     # segundos de pausa entre niveles
CORNER_TOLERANCE = 0.35    # cuánto "tarde" puedes apretar una flecha y aun así doblar
FPS = 60
HUD_HEIGHT = 56

# '#' = muro neón
# '.' = punto normal
# 'o' = superpunto (power pellet)
# 'P' = posición inicial de Pac-Man
# 'G' = posición inicial de los 4 fantasmas
# '-' = puerta de la jaula de fantasmas
# ' ' = pasillo / túnel
# Todos los pasillos son de UNA casilla de ancho (sin zonas dobles)
RAW_MAP = [
    "############################",
    "#o...........##...........o#",
    "#.####.#####.##.#####.####.#",
    "#.####.#####.##.#####.####.#",
    "#..........................#",
    "#.####.##.########.##.####.#",
    "#......##....##....##......#",
    "######.#####.##.#####.######",
    "     #.##          ##.#     ",
    "     #.## ###--### ##.#     ",
    "######.## #      # ##.######",
    "      .   # GGGG #   .      ",
    "######.## #      # ##.######",
    "     #.## ######## ##.#     ",
    "     #.##          ##.#     ",
    "######.##.########.##.######",
    "#............##............#",
    "#.####.#####.##.#####.####.#",
    "#o..##........P.......##..o#",
    "###.##.##.########.##.##.###",
    "#......##....##....##......#",
    "#.##########.##.##########.#",
    "#..........................#",
    "############################",
]

COLS = max(len(row) for row in RAW_MAP)
ROWS = len(RAW_MAP)
WIDTH = COLS * TILE_SIZE
HEIGHT = ROWS * TILE_SIZE + HUD_HEIGHT

# Paleta vibrante
BG_COLOR = (7, 8, 18)
WALL_CORE = (32, 105, 255)
WALL_GLOW = (0, 235, 255)
DOOR_COLOR = (255, 120, 210)
PELLET_COLOR = (255, 232, 145)
POWER_COLOR = (255, 65, 195)
PACMAN_COLOR = (255, 235, 0)
SCARED_BLUE = (28, 65, 255)
SCARED_WHITE = (242, 248, 255)
TEXT_COLOR = (245, 248, 255)
ACCENT_PINK = (255, 55, 165)
ACCENT_CYAN = (0, 245, 212)

GHOST_COLORS = [
    (255, 45, 85),    # Blinky - rojo coral neón
    (255, 115, 215),  # Pinky - rosa vibrante
    (0, 240, 255),    # Inky - cian eléctrico
    (255, 155, 20),   # Clyde - naranja brillante
]

DIRS = {
    "LEFT": (-1, 0),
    "RIGHT": (1, 0),
    "UP": (0, -1),
    "DOWN": (0, 1),
    "NONE": (0, 0),
}

OPPOSITE = {
    "LEFT": "RIGHT",
    "RIGHT": "LEFT",
    "UP": "DOWN",
    "DOWN": "UP",
    "NONE": "NONE",
}


def dist_to_next_center(col, row, dx, dy):
    """Distancia que falta para llegar al centro de la PRÓXIMA celda
    en la dirección (dx, dy). Devuelve 0 si ya está en un centro."""
    if dx > 0:
        d = math.ceil(col) - col
    elif dx < 0:
        d = col - math.floor(col)
    elif dy > 0:
        d = math.ceil(row) - row
    elif dy < 0:
        d = row - math.floor(row)
    else:
        d = 0.0
    return d if d > 1e-6 else 0.0



# ==========================================
# SÍNTESIS DE SONIDO ESTILO ARCADE ORIGINAL
# ==========================================
class ArcadeSoundEngine:
    def __init__(self, sample_rate=22050):
        self.sample_rate = sample_rate
        self.enabled = False
        self.muted = False
        self.waka_toggle = False
        self.sounds = {}

        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=sample_rate, size=-16, channels=2, buffer=512)
            init_info = pygame.mixer.get_init()
            if init_info:
                self.sample_rate = init_info[0]
                self.channels = init_info[2]
            else:
                self.channels = 2
            self.enabled = True
            self._build_sounds()
        except Exception as exc:
            print(f"[Aviso de audio] No se pudo inicializar pygame.mixer: {exc}")
            self.enabled = False

    def _tone(self, freq, duration, wave="square", volume=0.22, slide_to=None):
        n_samples = max(1, int(self.sample_rate * duration))
        if freq <= 0:
            mono = np.zeros(n_samples, dtype=np.float64)
        else:
            if slide_to is not None and slide_to > 0:
                freqs = np.geomspace(max(20.0, freq), max(20.0, slide_to), n_samples)
            else:
                freqs = np.full(n_samples, freq, dtype=np.float64)
            phase = 2.0 * np.pi * np.cumsum(freqs) / self.sample_rate

            if wave == "square":
                mono = np.sign(np.sin(phase))
            elif wave == "triangle":
                mono = 2.0 * np.abs(2.0 * ((phase / (2.0 * np.pi)) % 1.0) - 1.0) - 1.0
            else:
                mono = np.sin(phase)

            fade_len = min(n_samples, int(self.sample_rate * 0.01))
            if fade_len > 0:
                mono[-fade_len:] *= np.linspace(1.0, 0.0, fade_len)

        samples_int16 = np.clip(mono * volume * 32767.0, -32767, 32767).astype(np.int16)
        if self.channels == 2:
            stereo = np.column_stack((samples_int16, samples_int16))
            return pygame.sndarray.make_sound(stereo)
        return pygame.sndarray.make_sound(samples_int16)

    def _concat(self, sound_list):
        valid = [pygame.sndarray.array(s) for s in sound_list if s is not None]
        if not valid:
            return None
        combined = np.concatenate(valid, axis=0).astype(np.int16)
        return pygame.sndarray.make_sound(combined)

    def _build_sounds(self):
        self.sounds["waka_a"] = self._tone(270, 0.06, wave="triangle", volume=0.28, slide_to=540)
        self.sounds["waka_b"] = self._tone(540, 0.06, wave="triangle", volume=0.28, slide_to=250)

        self.sounds["power"] = self._concat([
            self._tone(220, 0.06, wave="square", volume=0.20, slide_to=440),
            self._tone(440, 0.06, wave="square", volume=0.20, slide_to=220),
            self._tone(330, 0.08, wave="square", volume=0.20, slide_to=660),
        ])

        self.sounds["eat_ghost"] = self._concat([
            self._tone(392.00, 0.05, wave="square", volume=0.24, slide_to=783.99),
            self._tone(783.99, 0.07, wave="square", volume=0.24, slide_to=1174.66),
        ])

        melody = [
            (493.88, 0.11), (987.77, 0.11), (739.99, 0.11), (622.25, 0.11),
            (987.77, 0.07), (739.99, 0.16), (0.0, 0.03),
            (523.25, 0.11), (1046.50, 0.11), (783.99, 0.11), (659.25, 0.11),
            (1046.50, 0.07), (783.99, 0.16), (0.0, 0.03),
            (493.88, 0.11), (987.77, 0.11), (739.99, 0.11), (622.25, 0.11),
            (587.33, 0.09), (622.25, 0.09), (659.25, 0.09), (0.0, 0.03),
            (659.25, 0.09), (698.46, 0.09), (739.99, 0.09), (0.0, 0.03),
            (739.99, 0.09), (783.99, 0.09), (880.00, 0.09),
            (987.77, 0.24),
        ]
        self.sounds["intro"] = self._concat([
            self._tone(freq, dur, wave="square", volume=0.18) for freq, dur in melody
        ])

        death_notes = [
            (987.77, 0.055), (932.33, 0.055), (880.00, 0.055), (830.61, 0.055),
            (783.99, 0.055), (739.99, 0.055), (698.46, 0.055), (659.25, 0.055),
            (622.25, 0.055), (587.33, 0.055), (554.37, 0.055), (523.25, 0.14),
        ]
        self.sounds["death"] = self._concat([
            self._tone(freq, dur, wave="square", volume=0.22) for freq, dur in death_notes
        ])

        self.sounds["win"] = self._concat([
            self._tone(523.25, 0.10, wave="square", volume=0.22),
            self._tone(659.25, 0.10, wave="square", volume=0.22),
            self._tone(783.99, 0.10, wave="square", volume=0.22),
            self._tone(1046.50, 0.26, wave="square", volume=0.24),
        ])

    def play(self, key):
        if not self.enabled or self.muted or key not in self.sounds or self.sounds[key] is None:
            return
        try:
            self.sounds[key].play()
        except Exception:
            pass

    def play_waka(self):
        self.play("waka_a" if self.waka_toggle else "waka_b")
        self.waka_toggle = not self.waka_toggle


# ==========================================
# PARTÍCULAS Y TEXTOS FLOTANTES
# ==========================================
class Particle:
    def __init__(self, x, y, color, vx, vy, life=0.35, radius=3.2):
        self.x = x
        self.y = y
        self.color = color
        self.vx = vx
        self.vy = vy
        self.life = life
        self.max_life = life
        self.radius = radius

    def update(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.life -= dt

    def draw(self, surf):
        if self.life <= 0:
            return
        ratio = max(0.0, self.life / self.max_life)
        r = max(1, int(self.radius * ratio))
        pygame.draw.circle(surf, self.color, (int(self.x), int(self.y)), r)


class FloatingText:
    def __init__(self, x, y, text, color, duration=0.85):
        self.x = x
        self.y = y
        self.text = text
        self.color = color
        self.duration = duration
        self.timer = duration

    def update(self, dt):
        self.y -= 30 * dt
        self.timer -= dt

    def draw(self, surf, font):
        if self.timer <= 0:
            return
        lbl = font.render(self.text, True, self.color)
        rect = lbl.get_rect(center=(int(self.x), int(self.y)))
        surf.blit(lbl, rect)


# ==========================================
# PAC-MAN (MOVIMIENTO POR CENTROS DE CELDA)
# ==========================================
class PacMan:
    def __init__(self, col, row):
        self.start_col = col
        self.start_row = row
        self.reset()

    def reset(self):
        self.col = float(self.start_col)
        self.row = float(self.start_row)
        self.dir = "LEFT"
        self.next_dir = "LEFT"
        self.speed = 7.6
        self.mouth_phase = 0.0
        self.alive = True
        self.death_anim = 0.0

    def pixel_pos(self):
        return (
            int((self.col + 0.5) * TILE_SIZE),
            int((self.row + 0.5) * TILE_SIZE) + HUD_HEIGHT,
        )

    def _is_walkable(self, c, r, grid):
        if c < 0 or c >= COLS:
            return True
        if r < 0 or r >= ROWS:
            return False
        return grid[r][c] not in ("#", "-")

    def update(self, dt, grid):
        if not self.alive:
            self.death_anim = min(1.0, self.death_anim + dt * 1.35)
            return

        remaining = self.speed * dt
        moving = False

        # Giro con tolerancia: si apretaste la flecha un poquito tarde
        # (ya pasaste el centro de la esquina), Pac-Man vuelve al centro y dobla.
        if self.next_dir not in ("NONE", self.dir, OPPOSITE.get(self.dir)) and self.dir != "NONE":
            ic, ir = int(round(self.col)), int(round(self.row))
            off = abs(self.col - ic) + abs(self.row - ir)
            ndx, ndy = DIRS[self.next_dir]
            if 0 < off <= CORNER_TOLERANCE and self._is_walkable(ic + ndx, ir + ndy, grid):
                self.col, self.row = float(ic), float(ir)
                self.dir = self.next_dir

        # Giro inmediato si se pide el sentido opuesto (en cualquier punto)
        if self.next_dir != "NONE" and self.next_dir == OPPOSITE.get(self.dir):
            self.dir = self.next_dir

        while remaining > 1e-6:
            dx, dy = DIRS[self.dir]
            dist = dist_to_next_center(self.col, self.row, dx, dy)

            # Entre dos celdas: avanzar hasta el próximo centro
            if self.dir != "NONE" and dist > 0:
                step = min(remaining, dist)
                self.col += dx * step
                self.row += dy * step
                remaining -= step
                moving = True
                if step >= dist - 1e-9:
                    self.col = float(round(self.col))
                    self.row = float(round(self.row))
                continue

            # Estamos en el centro exacto de una celda
            self.col = float(round(self.col))
            self.row = float(round(self.row))
            ic, ir = int(self.col), int(self.row)

            # Intentar tomar la dirección deseada por el jugador
            if self.next_dir != "NONE":
                ndx, ndy = DIRS[self.next_dir]
                if self._is_walkable(ic + ndx, ir + ndy, grid):
                    self.dir = self.next_dir

            dx, dy = DIRS[self.dir]
            # Si la dirección actual está bloqueada, detener en el centro
            if self.dir == "NONE" or not self._is_walkable(ic + dx, ir + dy, grid):
                self.dir = "NONE"
                break

            # Salir del centro hacia la siguiente celda
            step = min(remaining, 1.0)
            self.col += dx * step
            self.row += dy * step
            remaining -= step
            moving = True
            if step >= 1.0 - 1e-9:
                self.col = float(round(self.col))
                self.row = float(round(self.row))

        # Envolver túneles laterales
        if self.col < -0.5:
            self.col += COLS
        elif self.col > COLS - 0.5:
            self.col -= COLS

        if moving:
            self.mouth_phase += dt * 16.0
        else:
            self.mouth_phase = 0.0

    def draw(self, surf):
        cx, cy = self.pixel_pos()
        radius = int(TILE_SIZE * 0.46)

        if not self.alive:
            sweep = max(0.0, 1.0 - self.death_anim) * math.pi
            if sweep > 0.02:
                start_a = -math.pi / 2 - sweep / 2
                end_a = -math.pi / 2 + sweep / 2
                pts = [(cx, cy)]
                steps = 24
                for i in range(steps + 1):
                    a = start_a + (end_a - start_a) * (i / steps)
                    pts.append((cx + math.cos(a) * radius, cy + math.sin(a) * radius))
                pygame.draw.polygon(surf, PACMAN_COLOR, pts)
            return

        halo = pygame.Surface((radius * 3, radius * 3), pygame.SRCALPHA)
        pygame.draw.circle(halo, (*PACMAN_COLOR, 34), (int(radius * 1.5), int(radius * 1.5)), int(radius * 1.35))
        surf.blit(halo, (cx - int(radius * 1.5), cy - int(radius * 1.5)))

        angle_map = {
            "RIGHT": 0.0,
            "DOWN": math.pi / 2,
            "LEFT": math.pi,
            "UP": -math.pi / 2,
            "NONE": 0.0,
        }
        base_angle = angle_map[self.dir]
        mouth_open = (math.sin(self.mouth_phase) * 0.5 + 0.5) * 0.28 * math.pi

        start_angle = base_angle + mouth_open
        end_angle = base_angle + 2.0 * math.pi - mouth_open

        pts = [(cx, cy)]
        steps = 28
        for i in range(steps + 1):
            a = start_angle + (end_angle - start_angle) * (i / steps)
            pts.append((cx + math.cos(a) * radius, cy + math.sin(a) * radius))

        pygame.draw.polygon(surf, PACMAN_COLOR, pts)


# ==========================================
# FANTASMAS (SALIDA DE JAULA + IA)
# ==========================================
class Ghost:
    def __init__(self, idx, col, row, color, exit_pos):
        self.idx = idx
        self.start_col = col
        self.start_row = row
        self.color = color
        self.exit_pos = exit_pos
        self.speed_mult = 1.0   # sube con cada nivel
        self.reset()

    def reset(self):
        self.col = float(self.start_col)
        self.row = float(self.start_row)
        self.dir = "UP" if self.idx % 2 == 0 else "LEFT"
        self.scared = False
        self.eaten = False
        self.exiting = True
        self.release_delay = self.idx * 0.7
        self.bob_phase = self.idx * 1.4

    def pixel_pos(self):
        bob = math.sin(self.bob_phase) * 1.8
        return (
            int((self.col + 0.5) * TILE_SIZE),
            int((self.row + 0.5) * TILE_SIZE + bob) + HUD_HEIGHT,
        )

    def _is_walkable(self, c, r, grid, allow_door=False):
        if c < 0 or c >= COLS:
            return True
        if r < 0 or r >= ROWS:
            return False
        cell = grid[r][c]
        if cell == "#":
            return False
        if cell == "-":
            return allow_door
        return True

    def _choose_dir(self, ic, ir, target, grid, allow_door, flee=False):
        # Primero intentar direcciones sin retroceder
        candidates = []
        for d in ("UP", "LEFT", "DOWN", "RIGHT"):
            if d == OPPOSITE.get(self.dir):
                continue
            dx, dy = DIRS[d]
            if self._is_walkable(ic + dx, ir + dy, grid, allow_door):
                candidates.append(d)

        # Si no hay alternativa sin retroceder, permitir retroceder
        if not candidates:
            for d in ("UP", "LEFT", "DOWN", "RIGHT"):
                dx, dy = DIRS[d]
                if self._is_walkable(ic + dx, ir + dy, grid, allow_door):
                    candidates.append(d)

        if not candidates:
            return "NONE"

        if flee:
            candidates.sort(
                key=lambda d: (ic + DIRS[d][0] - target[0]) ** 2 + (ir + DIRS[d][1] - target[1]) ** 2,
                reverse=True,
            )
            return candidates[0] if random.random() < 0.75 else random.choice(candidates)

        return min(
            candidates,
            key=lambda d: (ic + DIRS[d][0] - target[0]) ** 2 + (ir + DIRS[d][1] - target[1]) ** 2,
        )

    def update(self, dt, grid, pacman, scared_timer):
        self.bob_phase += dt * 8.5

        if self.release_delay > 0:
            self.release_delay = max(0.0, self.release_delay - dt)
            return

        self.scared = scared_timer > 0 and not self.eaten

        if self.eaten:
            speed = 10.0
        elif self.scared:
            speed = 4.6
        else:
            speed = (6.2 + self.idx * 0.25) * self.speed_mult

        remaining = speed * dt

        while remaining > 1e-6:
            dx, dy = DIRS[self.dir]
            dist = dist_to_next_center(self.col, self.row, dx, dy)

            # Entre dos celdas: avanzar hasta el próximo centro
            if self.dir != "NONE" and dist > 0:
                step = min(remaining, dist)
                self.col += dx * step
                self.row += dy * step
                remaining -= step
                if step >= dist - 1e-9:
                    self.col = float(round(self.col))
                    self.row = float(round(self.row))
                continue

            # En el centro de una celda: decidir hacia dónde ir
            self.col = float(round(self.col))
            self.row = float(round(self.row))
            ic, ir = int(self.col), int(self.row)

            if self.exiting and not self.eaten and ir <= self.exit_pos[1] and abs(ic - self.exit_pos[0]) <= 1:
                self.exiting = False
                self.dir = random.choice(["LEFT", "RIGHT"])

            if self.eaten and abs(ic - self.start_col) <= 1 and abs(ir - self.start_row) <= 1:
                self.eaten = False
                self.scared = False
                self.exiting = True

            # La puerta solo se puede cruzar al salir de la jaula o al volver a ella
            allow_door = self.exiting or self.eaten

            flee = False
            if self.exiting and not self.eaten:
                target = self.exit_pos
            elif self.eaten:
                target = (self.start_col, self.start_row)
            elif self.scared:
                target = (int(round(pacman.col)), int(round(pacman.row)))
                flee = True
            else:
                if self.idx == 0:
                    target = (int(round(pacman.col)), int(round(pacman.row)))
                elif self.idx == 1:
                    pdx, pdy = DIRS[pacman.dir]
                    target = (int(round(pacman.col)) + pdx * 4, int(round(pacman.row)) + pdy * 4)
                elif self.idx == 2:
                    target = (COLS - 2 - int(round(pacman.col)), ROWS - 2 - int(round(pacman.row)))
                else:
                    dist = math.hypot(ic - pacman.col, ir - pacman.row)
                    target = (int(round(pacman.col)), int(round(pacman.row))) if dist > 6 else (1, ROWS - 2)

            new_dir = self._choose_dir(ic, ir, target, grid, allow_door, flee=flee)
            if new_dir == "NONE":
                break
            self.dir = new_dir
            dx, dy = DIRS[self.dir]

            step = min(remaining, 1.0)
            self.col += dx * step
            self.row += dy * step
            remaining -= step
            if step >= 1.0 - 1e-9:
                self.col = float(round(self.col))
                self.row = float(round(self.row))

        if self.col < -0.5:
            self.col += COLS
        elif self.col > COLS - 0.5:
            self.col -= COLS

    def draw(self, surf, scared_timer):
        cx, cy = self.pixel_pos()
        r = int(TILE_SIZE * 0.45)

        if self.eaten:
            body_color = None
        elif self.scared:
            flashing = scared_timer < 2.2 and int(scared_timer * 10) % 2 == 0
            body_color = SCARED_WHITE if flashing else SCARED_BLUE
        else:
            body_color = self.color

        if body_color is not None:
            pygame.draw.circle(surf, body_color, (cx, cy - 2), r)
            pygame.draw.rect(surf, body_color, (cx - r, cy - 2, r * 2, r))

            wave_shift = math.sin(self.bob_phase * 1.4) * 1.8
            num_waves = 3
            w_width = (r * 2) / num_waves
            for i in range(num_waves):
                wx = cx - r + w_width * (i + 0.5)
                wy = cy + r - 2 + (wave_shift if i % 2 == 0 else -wave_shift)
                pygame.draw.circle(surf, body_color, (int(wx), int(wy)), int(w_width * 0.55))

        dx, dy = DIRS[self.dir]
        for side in (-1, 1):
            ex = cx + side * int(r * 0.36)
            ey = cy - int(r * 0.15)
            pygame.draw.circle(surf, (255, 255, 255), (ex, ey), int(r * 0.25))
            px = ex + dx * int(r * 0.11)
            py = ey + dy * int(r * 0.11)
            pupil_color = (255, 50, 120) if self.scared else (15, 20, 45)
            pygame.draw.circle(surf, pupil_color, (px, py), int(r * 0.12))


# ==========================================
# CONTROLADOR DEL JUEGO
# ==========================================
class PacManGame:
    def __init__(self):
        pygame.mixer.pre_init(frequency=22050, size=-16, channels=2, buffer=512)
        pygame.init()
        pygame.display.set_caption("PAC-MAN NEÓN — Edición Retro")
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.sound = ArcadeSoundEngine()

        self.font_hud = pygame.font.SysFont("menlo,consolas,couriernew", 19, bold=True)
        self.font_big = pygame.font.SysFont("menlo,consolas,couriernew", 40, bold=True)
        self.font_sub = pygame.font.SysFont("menlo,consolas,couriernew", 18, bold=True)
        self.font_pop = pygame.font.SysFont("menlo,consolas,couriernew", 15, bold=True)

        self.high_score = self.load_record()
        self.level = 1
        self.level_timer = 0.0
        self.paused = False
        self.state = "START"
        self.respawn_timer = 0.0
        self.init_level(full_reset=True)
        self.sound.play("intro")

    # ---------- Récord guardado en archivo ----------
    def load_record(self):
        try:
            with open(RECORD_FILE, "r", encoding="utf-8") as f:
                return int(f.read().strip() or 0)
        except (OSError, ValueError):
            return 0

    def save_record(self):
        try:
            with open(RECORD_FILE, "w", encoding="utf-8") as f:
                f.write(str(self.high_score))
        except OSError as exc:
            print(f"[Aviso] No se pudo guardar el récord: {exc}")

    def quit_game(self):
        self.save_record()
        pygame.quit()
        sys.exit()

    def scared_duration(self):
        # El susto dura menos en cada nivel (mínimo 2,5 s)
        return max(2.5, 7.5 - 1.0 * (self.level - 1))

    def init_level(self, full_reset=False):
        self.grid = [list(row.ljust(COLS, " ")) for row in RAW_MAP]
        self.pellets = set()
        self.power_pellets = set()
        ghost_spawns = []
        pac_spawn = (14, 18)
        door_cells = []

        for r in range(ROWS):
            for c in range(COLS):
                ch = self.grid[r][c]
                if ch == ".":
                    self.pellets.add((c, r))
                elif ch == "o":
                    self.power_pellets.add((c, r))
                elif ch == "P":
                    pac_spawn = (c, r)
                    self.grid[r][c] = " "
                elif ch == "G":
                    ghost_spawns.append((c, r))
                    self.grid[r][c] = " "
                elif ch == "-":
                    door_cells.append((c, r))

        if door_cells:
            avg_c = int(round(sum(c for c, _ in door_cells) / len(door_cells)))
            top_r = min(r for _, r in door_cells) - 1
            exit_pos = (avg_c, top_r)
        else:
            exit_pos = (13, 8)

        if full_reset:
            self.score = 0
            self.lives = 3
            self.level = 1

        self.pacman = PacMan(*pac_spawn)
        self.ghosts = [
            Ghost(i, gx, gy, GHOST_COLORS[i % len(GHOST_COLORS)], exit_pos)
            for i, (gx, gy) in enumerate(ghost_spawns[:4])
        ]
        # Dificultad: fantasmas 8% más rápidos por nivel (máximo +40%)
        for gh in self.ghosts:
            gh.speed_mult = min(1.4, 1.0 + 0.08 * (self.level - 1))
        self.scared_timer = 0.0
        self.ghost_combo = 0
        self.respawn_timer = 0.0
        self.particles = []
        self.popups = []
        self.anim_time = 0.0

    def spawn_burst(self, x, y, color, count=10):
        for _ in range(count):
            ang = random.uniform(0, 2 * math.pi)
            spd = random.uniform(35, 130)
            self.particles.append(
                Particle(x, y, color, math.cos(ang) * spd, math.sin(ang) * spd, life=0.38, radius=3.5)
            )

    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.quit_game()

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    self.quit_game()

                if event.key == pygame.K_p and self.state == "PLAYING":
                    self.paused = not self.paused

                if event.key == pygame.K_m:
                    self.sound.muted = not self.sound.muted

                if self.state in ("START", "GAME_OVER"):
                    if event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                        self.init_level(full_reset=True)
                        self.state = "PLAYING"
                        self.sound.play("intro")

                elif self.state == "PLAYING" and not self.paused:
                    if event.key in (pygame.K_LEFT, pygame.K_a):
                        self.pacman.next_dir = "LEFT"
                    elif event.key in (pygame.K_RIGHT, pygame.K_d):
                        self.pacman.next_dir = "RIGHT"
                    elif event.key in (pygame.K_UP, pygame.K_w):
                        self.pacman.next_dir = "UP"
                    elif event.key in (pygame.K_DOWN, pygame.K_s):
                        self.pacman.next_dir = "DOWN"

    def update(self, dt):
        self.anim_time += dt

        for p in self.particles:
            p.update(dt)
        self.particles = [p for p in self.particles if p.life > 0]

        for pop in self.popups:
            pop.update(dt)
        self.popups = [pop for pop in self.popups if pop.timer > 0]

        if self.paused:
            return

        if self.state == "LEVEL_CLEAR":
            self.level_timer = max(0.0, self.level_timer - dt)
            if self.level_timer == 0:
                self.level += 1
                self.init_level(full_reset=False)
                self.state = "PLAYING"
                self.sound.play("intro")
            return

        if self.state != "PLAYING":
            if not self.pacman.alive and self.pacman.death_anim < 1.0:
                self.pacman.update(dt, self.grid)
            return

        # Pausa no bloqueante tras perder una vida
        if self.respawn_timer > 0:
            self.respawn_timer = max(0.0, self.respawn_timer - dt)
            self.pacman.update(dt, self.grid)
            if self.respawn_timer == 0:
                if self.lives <= 0:
                    self.state = "GAME_OVER"
                    self.save_record()
                else:
                    self.pacman.reset()
                    for gh in self.ghosts:
                        gh.reset()
                    self.scared_timer = 0.0
            return

        if self.scared_timer > 0:
            self.scared_timer = max(0.0, self.scared_timer - dt)
            if self.scared_timer == 0:
                self.ghost_combo = 0

        self.pacman.update(dt, self.grid)

        cell = (int(round(self.pacman.col)), int(round(self.pacman.row)))
        if cell in self.pellets:
            self.pellets.remove(cell)
            self.score += 10
            self.high_score = max(self.high_score, self.score)
            self.sound.play_waka()
            px, py = self.pacman.pixel_pos()
            self.spawn_burst(px, py, PELLET_COLOR, count=5)

        if cell in self.power_pellets:
            self.power_pellets.remove(cell)
            self.score += 50
            self.high_score = max(self.high_score, self.score)
            self.scared_timer = self.scared_duration()
            self.ghost_combo = 0
            for g in self.ghosts:
                if not g.eaten and not g.exiting and g.release_delay <= 0:
                    g.dir = OPPOSITE.get(g.dir, g.dir)
            self.sound.play("power")
            px, py = self.pacman.pixel_pos()
            self.spawn_burst(px, py, POWER_COLOR, count=16)
            self.popups.append(FloatingText(px, py - 10, "POWER!", ACCENT_CYAN, 0.9))

        if not self.pellets and not self.power_pellets:
            self.state = "LEVEL_CLEAR"
            self.level_timer = LEVEL_CLEAR_TIME
            self.save_record()
            self.sound.play("win")
            return

        px, py = self.pacman.pixel_pos()
        for g in self.ghosts:
            g.update(dt, self.grid, self.pacman, self.scared_timer)
            gx, gy = g.pixel_pos()
            if math.hypot(px - gx, py - gy) < TILE_SIZE * 0.65:
                if g.scared and not g.eaten:
                    g.eaten = True
                    g.scared = False
                    self.ghost_combo += 1
                    pts = 200 * (2 ** (self.ghost_combo - 1))
                    self.score += pts
                    self.high_score = max(self.high_score, self.score)
                    self.sound.play("eat_ghost")
                    self.spawn_burst(gx, gy, g.color, count=18)
                    self.popups.append(FloatingText(gx, gy - 8, f"+{pts}", ACCENT_CYAN, 0.95))
                elif not g.eaten:
                    self.lives -= 1
                    self.pacman.alive = False
                    self.respawn_timer = 0.85
                    self.sound.play("death")
                    self.spawn_burst(px, py, PACMAN_COLOR, count=24)
                    break

    def draw_maze(self):
        pulse = 0.75 + 0.25 * math.sin(self.anim_time * 3.2)
        glow_col = tuple(min(255, int(c * pulse)) for c in WALL_GLOW)

        for r in range(ROWS):
            for c in range(COLS):
                ch = self.grid[r][c]
                x = c * TILE_SIZE
                y = r * TILE_SIZE + HUD_HEIGHT
                if ch == "#":
                    rect = pygame.Rect(x + 2, y + 2, TILE_SIZE - 4, TILE_SIZE - 4)
                    pygame.draw.rect(self.screen, glow_col, rect, width=2, border_radius=6)
                    inner = pygame.Rect(x + 5, y + 5, TILE_SIZE - 10, TILE_SIZE - 10)
                    pygame.draw.rect(self.screen, WALL_CORE, inner, width=1, border_radius=4)
                elif ch == "-":
                    pygame.draw.line(
                        self.screen,
                        DOOR_COLOR,
                        (x, y + TILE_SIZE // 2),
                        (x + TILE_SIZE, y + TILE_SIZE // 2),
                        4,
                    )

        for c, r in self.pellets:
            cx = c * TILE_SIZE + TILE_SIZE // 2
            cy = r * TILE_SIZE + TILE_SIZE // 2 + HUD_HEIGHT
            pygame.draw.circle(self.screen, PELLET_COLOR, (cx, cy), 3)

        power_r = 6 + int(2.2 * math.sin(self.anim_time * 8.0))
        for c, r in self.power_pellets:
            cx = c * TILE_SIZE + TILE_SIZE // 2
            cy = r * TILE_SIZE + TILE_SIZE // 2 + HUD_HEIGHT
            pygame.draw.circle(self.screen, POWER_COLOR, (cx, cy), max(4, power_r))

    def draw_hud(self):
        pygame.draw.rect(self.screen, (14, 17, 36), (0, 0, WIDTH, HUD_HEIGHT))
        pygame.draw.line(self.screen, WALL_GLOW, (0, HUD_HEIGHT - 1), (WIDTH, HUD_HEIGHT - 1), 2)

        score_surf = self.font_hud.render(f"PUNTOS: {self.score:05d}", True, TEXT_COLOR)
        high_surf = self.font_hud.render(f"RÉCORD: {self.high_score:05d}", True, ACCENT_CYAN)
        audio_label = "OFF" if (not self.sound.enabled or self.sound.muted) else "ON"
        audio_surf = self.font_pop.render(f"SND:{audio_label} [M]", True, PACMAN_COLOR)

        self.screen.blit(score_surf, (14, 16))
        self.screen.blit(high_surf, (WIDTH // 2 - high_surf.get_width() // 2 - 20, 16))
        self.screen.blit(audio_surf, (WIDTH // 2 + 125, 19))
        level_surf = self.font_pop.render(f"NIVEL {self.level}", True, ACCENT_PINK)
        self.screen.blit(level_surf, (14, 37))

        for i in range(max(0, self.lives)):
            lx = WIDTH - 20 - i * 24
            ly = HUD_HEIGHT // 2
            pygame.draw.circle(self.screen, PACMAN_COLOR, (lx, ly), 8)
            pygame.draw.polygon(
                self.screen,
                (14, 17, 36),
                [(lx, ly), (lx - 9, ly - 4), (lx - 9, ly + 4)],
            )

    def draw_overlay(self, title, subtitle, title_color):
        veil = pygame.Surface((WIDTH, HEIGHT - HUD_HEIGHT), pygame.SRCALPHA)
        veil.fill((6, 8, 18, 185))
        self.screen.blit(veil, (0, HUD_HEIGHT))

        t_surf = self.font_big.render(title, True, title_color)
        s_surf = self.font_sub.render(subtitle, True, TEXT_COLOR)
        c_surf = self.font_pop.render("Flechas/WASD mover · P pausa · M sonido · ESC salir", True, ACCENT_CYAN)

        cy = HUD_HEIGHT + (HEIGHT - HUD_HEIGHT) // 2
        self.screen.blit(t_surf, t_surf.get_rect(center=(WIDTH // 2, cy - 42)))
        self.screen.blit(s_surf, s_surf.get_rect(center=(WIDTH // 2, cy + 8)))
        self.screen.blit(c_surf, c_surf.get_rect(center=(WIDTH // 2, cy + 46)))

    def draw(self):
        self.screen.fill(BG_COLOR)
        self.draw_hud()
        self.draw_maze()

        for g in self.ghosts:
            g.draw(self.screen, self.scared_timer)

        self.pacman.draw(self.screen)

        for p in self.particles:
            p.draw(self.screen)

        for pop in self.popups:
            pop.draw(self.screen, self.font_pop)

        if self.state == "START":
            self.draw_overlay("PAC-MAN NEÓN", "Presiona ENTER o ESPACIO para jugar", PACMAN_COLOR)
        elif self.state == "GAME_OVER":
            self.draw_overlay("GAME OVER", "Presiona ENTER o ESPACIO para reintentar", ACCENT_PINK)
        elif self.state == "LEVEL_CLEAR":
            self.draw_overlay(f"¡NIVEL {self.level} SUPERADO!", f"Prepárate para el nivel {self.level + 1}...", ACCENT_CYAN)

        if self.paused:
            self.draw_overlay("PAUSA", "Presiona P para continuar", PACMAN_COLOR)

        pygame.display.flip()

    def run(self):
        while True:
            dt = min(0.05, self.clock.tick(FPS) / 1000.0)
            self.handle_events()
            self.update(dt)
            self.draw()


if __name__ == "__main__":
    PacManGame().run()