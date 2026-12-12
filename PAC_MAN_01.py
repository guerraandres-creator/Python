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
# --- Castillo tenebroso ---
BG_COLOR = (10, 6, 24)
FLOOR_COLOR = (30, 22, 64)         # losas del piso (azul noche)
FLOOR_LINE = (16, 10, 40)          # juntas entre losas
STONE_COLOR = (92, 70, 150)        # piedra encantada (violeta)
STONE_TINTS = [                    # variaciones de color de los ladrillos
    (92, 70, 150), (92, 70, 150), (92, 70, 150),
    (70, 82, 168), (128, 66, 150), (60, 100, 150),
]
MORTAR_COLOR = (32, 18, 60)        # mezcla entre ladrillos
STONE_LIGHT = (255, 120, 230)      # borde iluminado de los muros (neón rosado)
MOSS_COLOR = (80, 230, 110)        # musgo brillante
IRON_COLOR = (90, 80, 120)         # reja de hierro de la jaula
TORCH_LIGHT = (255, 140, 40)
TORCH_COLORS = {                   # cada fila de antorchas tiene fuego mágico de un color
    0: (40, 230, 255),    # cian
    7: (255, 70, 210),    # magenta
    15: (120, 255, 80),   # verde
    21: (255, 150, 30),   # naranja
}
FOG_COLORS = [(160, 70, 255), (40, 200, 255), (255, 70, 200), (90, 255, 170)]
WALL_GLOW = (255, 90, 200)
DOOR_COLOR = (180, 90, 255)
PELLET_COLOR = (255, 240, 120)
POWER_COLOR = (255, 65, 195)
PACMAN_COLOR = (255, 215, 90)      # color principal del espíritu guardián
SPIRIT_CORE = (255, 250, 225)      # núcleo luminoso del espíritu
SPIRIT_AURA = (255, 200, 80)       # aura dorada
SHADOW_BODY = (52, 36, 130)        # elementales asustados: se vuelven sombras
SHADOW_FLASH = (235, 230, 255)     # parpadeo de la sombra cuando el poder se acaba
SCARED_BLUE = SHADOW_BODY
SCARED_WHITE = SHADOW_FLASH
TEXT_COLOR = (245, 248, 255)
ACCENT_PINK = (255, 55, 165)
ACCENT_CYAN = (0, 245, 212)

# Los 4 elementales perseguidores (el orden define su forma de cazar)
GHOST_COLORS = [
    (255, 85, 40),    # 0 Fuego   - persigue directo
    (190, 160, 255),  # 1 Viento  - se adelanta a donde vas
    (0, 215, 175),    # 2 Agua    - corta camino por el lado opuesto
    (175, 125, 80),   # 3 Gárgola - patrulla y vuelve a su esquina
]
GHOST_NAMES = ["Fuego", "Viento", "Agua", "Gárgola"]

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
# AYUDAS DE DIBUJO (brillos y ojos)
# ==========================================
def draw_glow(surf, color, center, radius, alpha):
    """Círculo semitransparente para auras y brillos."""
    radius = max(1, int(radius))
    g = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
    pygame.draw.circle(g, (*color[:3], max(0, min(255, int(alpha)))), (radius, radius), radius)
    surf.blit(g, (int(center[0]) - radius, int(center[1]) - radius))


def draw_soft_glow(surf, color, center, radius, alpha, steps=12):
    """Luz suave: más intensa al centro y que se apaga hacia los bordes."""
    radius = max(2, int(radius))
    g = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
    for i in range(steps):
        rr = max(1, int(radius * (1 - i / steps)))
        pygame.draw.circle(g, (*color[:3], max(0, min(255, int(alpha / steps)))), (radius, radius), rr)
    surf.blit(g, (int(center[0]) - radius, int(center[1]) - radius))


def draw_eyes(surf, cx, ey, r, direction, sclera=(255, 255, 255), pupil=(15, 20, 45), spread=0.36, size=0.25):
    dx, dy = DIRS[direction]
    for side in (-1, 1):
        ex = cx + side * int(r * spread)
        pygame.draw.circle(surf, sclera, (ex, ey), max(2, int(r * size)))
        px = ex + dx * int(r * 0.12)
        py = ey + dy * int(r * 0.12)
        pygame.draw.circle(surf, pupil, (px, py), max(1, int(r * size * 0.5)))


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

    def _organ_wave(self, freqs, duration, volume):
        """Nota de órgano: varias armónicas + vibrato suave + entrada y salida lentas."""
        n = max(1, int(self.sample_rate * duration))
        t = np.arange(n) / self.sample_rate
        vib = 1.0 + 0.004 * np.sin(2 * np.pi * 5.5 * t)
        wave = np.zeros(n)
        for f in freqs:
            for h, amp in ((1, 1.0), (2, 0.5), (3, 0.25), (4, 0.12)):
                wave += amp * np.sin(2 * np.pi * f * h * t * vib)
        wave /= max(1, len(freqs)) * 1.9
        env = np.ones(n)
        a = min(n, int(self.sample_rate * 0.04))
        rel = min(n, int(self.sample_rate * 0.12))
        env[:a] = np.linspace(0, 1, a)
        env[-rel:] *= np.linspace(1, 0, rel)
        return wave * env * volume

    def music_wave(self):
        """Música tenebrosa en La menor: acordes de órgano + arpegio (≈ 16 s, se repite)."""
        note = lambda m: 440.0 * 2 ** ((m - 69) / 12)   # número MIDI -> Hz
        chords = [  # (bajo, acorde)
            (45, [57, 60, 64]),   # La menor
            (41, [57, 60, 65]),   # Fa mayor
            (38, [57, 62, 65]),   # Re menor
            (40, [56, 59, 64]),   # Mi mayor (tensión)
        ]
        parts = []
        for _ in range(2):
            for bass, ch in chords:
                pad = self._organ_wave([note(bass), note(bass + 12)] + [note(m) for m in ch], 2.0, 0.55)
                arp_notes = ch + [ch[0] + 12, ch[2], ch[1], ch[0] + 12, ch[2] + 12]
                arp = np.concatenate([self._organ_wave([note(m + 12)], 0.25, 0.35) for m in arp_notes])
                k = min(len(pad), len(arp))
                parts.append(pad[:k] + arp[:k])
        return np.concatenate(parts)

    def start_music(self):
        if not self.enabled:
            return
        try:
            mono = self.music_wave() * 0.25   # volumen de la música (súbelo o bájalo aquí)
            data = np.clip(mono * 32767.0, -32767, 32767).astype(np.int16)
            if self.channels == 2:
                data = np.column_stack((data, data))
            self.music = pygame.sndarray.make_sound(np.ascontiguousarray(data))
            self.music_channel = self.music.play(loops=-1)
            if self.muted and self.music_channel:
                self.music_channel.pause()
        except Exception as exc:
            print(f"[Aviso de audio] Sin música de fondo: {exc}")

    def toggle_mute(self):
        self.muted = not self.muted
        ch = getattr(self, "music_channel", None)
        if ch:
            ch.pause() if self.muted else ch.unpause()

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
        self.anim = 0.0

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
        self.anim += dt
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
        """Espíritu guardián: un orbe dorado con aura y estela de luz."""
        cx, cy = self.pixel_pos()
        r = int(TILE_SIZE * 0.40)

        # Muerte: el espíritu se desvanece hacia arriba
        if not self.alive:
            k = max(0.0, 1.0 - self.death_anim)
            if k > 0.02:
                up = int(self.death_anim * 14)
                draw_glow(surf, SPIRIT_AURA, (cx, cy - up), r * (1.0 + 1.2 * self.death_anim), 90 * k)
                pygame.draw.circle(surf, SPIRIT_CORE, (cx, cy - up), max(1, int(r * k)))
            return

        dx, dy = DIRS[self.dir]
        if self.dir == "NONE":
            dx, dy = 0, -1  # quieto: la estela sube como una llama
            tx, ty = 0, 1
        else:
            tx, ty = -dx, -dy

        # Aura que respira
        pulse = 1.0 + 0.08 * math.sin(self.anim * 5.0)
        draw_glow(surf, SPIRIT_AURA, (cx, cy), r * 1.75 * pulse, 38)
        draw_glow(surf, SPIRIT_AURA, (cx, cy), r * 1.30 * pulse, 60)

        # Estela de luz detrás del espíritu
        for i in range(1, 4):
            wob = math.sin(self.anim * 12.0 + i * 1.7) * 2.2
            ox = cx + tx * r * 0.62 * i + ty * wob
            oy = cy + ty * r * 0.62 * i + tx * wob
            draw_glow(surf, PACMAN_COLOR, (ox, oy), r * (0.78 - 0.19 * i), 170 - 40 * i)

        # Cuerpo y núcleo brillante
        pygame.draw.circle(surf, PACMAN_COLOR, (cx, cy), r)
        pygame.draw.circle(surf, SPIRIT_CORE, (int(cx - r * 0.22), int(cy - r * 0.28)), int(r * 0.48))

        # Cara mirando hacia donde avanza
        fx, fy = int(cx + dx * r * 0.22), int(cy + dy * r * 0.18)
        for side in (-1, 1):
            ex = fx + side * int(r * 0.34)
            pygame.draw.ellipse(surf, (60, 35, 10), (ex - 2, fy - int(r * 0.30), 4, int(r * 0.36)))
        # Boca que se abre al "comer" luz
        m = math.sin(self.mouth_phase) * 0.5 + 0.5
        mh = max(2, int(r * 0.38 * m))
        pygame.draw.ellipse(surf, (120, 50, 20), (fx - int(r * 0.22), fy + int(r * 0.22), int(r * 0.44), mh))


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
        t = self.bob_phase

        # Derrotado: solo sus ojos vuelven flotando a la jaula
        if self.eaten:
            draw_eyes(surf, cx, cy - 2, r, self.dir)
            return

        # Asustado: el elemental se convierte en una sombra temblorosa
        if self.scared:
            flashing = scared_timer < 2.2 and int(scared_timer * 10) % 2 == 0
            self._draw_shadow(surf, cx, cy, r, t, SHADOW_FLASH if flashing else SHADOW_BODY, flashing)
            return

        draw_glow(surf, self.color, (cx, cy), r * 1.45, 45)
        if self.idx == 0:
            self._draw_fire(surf, cx, cy, r, t)
        elif self.idx == 1:
            self._draw_wind(surf, cx, cy, r, t)
        elif self.idx == 2:
            self._draw_water(surf, cx, cy, r, t)
        else:
            self._draw_gargoyle(surf, cx, cy, r, t)

    # --- Fuego: una llama viva que persigue directo ---
    def _flame(self, cx, cy, r, t, s):
        f1 = math.sin(t * 2.3) * r * 0.15
        f2 = math.sin(t * 2.9 + 1.0) * r * 0.20
        f3 = math.sin(t * 2.6 + 2.0) * r * 0.15
        pts = []
        for i in range(9):  # base redondeada
            a = math.pi * i / 8
            pts.append((cx + math.cos(a) * r * s, cy + r * 0.15 + math.sin(a) * r * 0.85 * s))
        pts += [
            (cx - r * s, cy + r * 0.05),
            (cx - r * 0.62 * s, cy - r * 0.95 * s + f1),
            (cx - r * 0.28 * s, cy - r * 0.35 * s),
            (cx + f2 * 0.4, cy - r * 1.45 * s + f2),
            (cx + r * 0.28 * s, cy - r * 0.35 * s),
            (cx + r * 0.62 * s, cy - r * 0.95 * s + f3),
            (cx + r * s, cy + r * 0.05),
        ]
        return pts

    def _draw_fire(self, surf, cx, cy, r, t):
        pygame.draw.polygon(surf, (255, 85, 40), self._flame(cx, cy, r, t, 1.0))
        pygame.draw.polygon(surf, (255, 165, 50), self._flame(cx, cy + r * 0.2, r, t + 0.7, 0.68))
        pygame.draw.polygon(surf, (255, 235, 150), self._flame(cx, cy + r * 0.38, r, t + 1.4, 0.36))
        draw_eyes(surf, cx, cy + 1, r, self.dir, sclera=(255, 245, 210), pupil=(120, 20, 0))

    # --- Viento: un remolino que se adelanta ---
    def _draw_wind(self, surf, cx, cy, r, t):
        light = (235, 225, 255)
        for i in range(3):  # colita de aire
            ox = cx + math.sin(t * 1.5 + i) * r * 0.35
            oy = cy + r * (0.55 + 0.32 * i)
            draw_glow(surf, self.color, (ox, oy), r * (0.5 - 0.13 * i), 200 - 50 * i)
        pygame.draw.circle(surf, self.color, (cx, cy - 2), int(r * 0.82))
        pygame.draw.circle(surf, light, (int(cx - r * 0.25), int(cy - r * 0.35)), int(r * 0.28))
        ring = pygame.Rect(0, 0, int(r * 2.3), int(r * 1.5))
        ring.center = (cx, cy - 1)
        spin = t * 1.6
        for k in (0.0, math.pi):  # remolinos girando
            pygame.draw.arc(surf, light, ring, spin + k, spin + k + 1.5, 2)
        draw_eyes(surf, cx, cy - 2, r, self.dir, pupil=(70, 40, 150))

    # --- Agua: una gota que corta camino ---
    def _draw_water(self, surf, cx, cy, r, t):
        wob = math.sin(t * 1.3) * r * 0.12
        tip = (cx + wob, cy - r * 1.3)
        pygame.draw.polygon(surf, self.color, [tip, (cx - r * 0.78, cy - r * 0.05), (cx + r * 0.78, cy - r * 0.05)])
        pygame.draw.circle(surf, self.color, (cx, int(cy + r * 0.2)), int(r * 0.86))
        pygame.draw.ellipse(surf, (190, 255, 240), (int(cx - r * 0.55), int(cy - r * 0.35), int(r * 0.32), int(r * 0.55)))
        ripple = pygame.Rect(0, 0, int(r * 2.0), int(r * 0.6))
        ripple.center = (cx, int(cy + r * 1.05))
        pygame.draw.arc(surf, (120, 255, 225), ripple, math.pi * 1.1, math.pi * 1.9, 2)
        draw_eyes(surf, cx, int(cy + r * 0.15), r, self.dir, pupil=(0, 70, 80))

    # --- Gárgola: piedra con alas que patrulla ---
    def _draw_gargoyle(self, surf, cx, cy, r, t):
        stone, dark = self.color, (105, 72, 48)
        flap = math.sin(t * 1.8) * r * 0.25
        for side in (-1, 1):  # alas
            pygame.draw.polygon(surf, dark, [
                (cx + side * r * 0.5, cy - r * 0.25),
                (cx + side * r * 1.3, cy - r * 0.75 - flap),
                (cx + side * r * 1.1, cy + r * 0.35),
            ])
            pygame.draw.polygon(surf, stone, [  # cuernos
                (cx + side * r * 0.62, cy - r * 0.55),
                (cx + side * r * 0.82, cy - r * 1.2),
                (cx + side * r * 0.28, cy - r * 0.62),
            ])
        body = pygame.Rect(0, 0, int(r * 1.5), int(r * 1.55))
        body.center = (cx, int(cy + r * 0.05))
        pygame.draw.rect(surf, stone, body, border_radius=5)
        pygame.draw.line(surf, dark, (cx - int(r * 0.4), int(cy + r * 0.45)), (cx - int(r * 0.1), int(cy + r * 0.7)), 1)
        pygame.draw.line(surf, dark, (cx + int(r * 0.45), int(cy + r * 0.3)), (cx + int(r * 0.2), int(cy + r * 0.62)), 1)
        draw_eyes(surf, cx, int(cy - r * 0.12), r, self.dir, sclera=(255, 190, 60), pupil=(80, 20, 0), size=0.22)

    # --- Sombra: forma de un elemental asustado ---
    def _draw_shadow(self, surf, cx, cy, r, t, color, flashing):
        draw_glow(surf, (120, 90, 255), (cx, cy), r * 1.4, 55)
        pygame.draw.circle(surf, color, (cx, cy - 2), r)
        pygame.draw.rect(surf, color, (cx - r, cy - 2, r * 2, r))
        shift = math.sin(t * 1.4) * 1.8
        w = (r * 2) / 3
        for i in range(3):
            wx = cx - r + w * (i + 0.5)
            wy = cy + r - 2 + (shift if i % 2 == 0 else -shift)
            pygame.draw.circle(surf, color, (int(wx), int(wy)), int(w * 0.55))
        face = (90, 60, 200) if flashing else (230, 225, 255)
        for side in (-1, 1):
            pygame.draw.circle(surf, face, (cx + side * int(r * 0.35), cy - int(r * 0.2)), 2)
        zig = [(cx - r * 0.5 + i * r * 0.2, cy + r * 0.3 + (2 if i % 2 else -1)) for i in range(6)]
        pygame.draw.lines(surf, face, False, zig, 1)


# ==========================================
# CONTROLADOR DEL JUEGO
# ==========================================
class PacManGame:
    def __init__(self):
        pygame.mixer.pre_init(frequency=22050, size=-16, channels=2, buffer=512)
        pygame.init()
        pygame.display.set_caption("Guardián del Laberinto")
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.sound = ArcadeSoundEngine()

        self.font_hud = pygame.font.SysFont("menlo,consolas,couriernew", 19, bold=True)
        self.font_big = pygame.font.SysFont("menlo,consolas,couriernew", 40, bold=True)
        self.font_sub = pygame.font.SysFont("menlo,consolas,couriernew", 18, bold=True)
        self.font_pop = pygame.font.SysFont("menlo,consolas,couriernew", 15, bold=True)

        self.high_score = self.load_record()
        self.bats = []
        self.bat_timer = 2.0
        self.level = 1
        self.level_timer = 0.0
        self.paused = False
        self.state = "START"
        self.respawn_timer = 0.0
        self.init_level(full_reset=True)
        self.sound.play("intro")
        self.sound.start_music()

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
        self.build_castle(pac_spawn)

    # ==========================================
    # ESCENARIO: CASTILLO TENEBROSO
    # (se dibuja una sola vez por nivel y luego se reutiliza)
    # ==========================================
    def build_castle(self, pac_spawn):
        # Celdas vacías a las que nadie puede llegar se rellenan con piedra
        seen = {pac_spawn}
        stack = [pac_spawn]
        while stack:
            c, r = stack.pop()
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nc, nr = (c + dx) % COLS, r + dy
                if 0 <= nr < ROWS and (nc, nr) not in seen and self.grid[nr][nc] != "#":
                    seen.add((nc, nr))
                    stack.append((nc, nr))
        self.stone = [[self.grid[r][c] == "#" or (c, r) not in seen for c in range(COLS)] for r in range(ROWS)]
        is_stone = lambda c, r: 0 <= r < ROWS and 0 <= c < COLS and self.stone[r][c]

        bg = pygame.Surface((WIDTH, HEIGHT))
        bg.fill(BG_COLOR)
        T = TILE_SIZE

        # 1) Piso de losas
        for r in range(ROWS):
            for c in range(COLS):
                if self.stone[r][c]:
                    continue
                x, y = c * T, r * T + HUD_HEIGHT
                v = random.Random(c * 131 + r * 977).randint(-5, 5)
                col = tuple(max(0, k + v) for k in FLOOR_COLOR)
                pygame.draw.rect(bg, col, (x, y, T, T))
                pygame.draw.rect(bg, FLOOR_LINE, (x, y, T, T), 1)

        # 2) Muros de ladrillos de piedra (el patrón continúa entre casillas)
        bh, bw = 7, 14  # alto y ancho de cada ladrillo
        for r in range(ROWS):
            for c in range(COLS):
                if not self.stone[r][c]:
                    continue
                x0, y0 = c * T, r * T + HUD_HEIGHT
                pygame.draw.rect(bg, MORTAR_COLOR, (x0, y0, T, T))
                for k in range(T // bh):
                    gr = r * (T // bh) + k            # fila global de ladrillos
                    off = bw // 2 if gr % 2 else 0
                    y = y0 + k * bh
                    bx = ((x0 + off) // bw) * bw - off
                    while bx < x0 + T:
                        left, right = max(bx, x0), min(bx + bw - 1, x0 + T)
                        rnd = random.Random(bx * 7919 + gr * 104729)
                        v = rnd.randint(-14, 14)
                        base = rnd.choice(STONE_TINTS)
                        col = tuple(max(0, min(255, ch + v)) for ch in base)
                        if right > left:
                            pygame.draw.rect(bg, col, (left, y, right - left, bh - 1))
                            if rnd.random() < 0.07:  # musgo
                                for _ in range(3):
                                    mx = rnd.randint(left, max(left, right - 2))
                                    pygame.draw.circle(bg, MOSS_COLOR, (mx, y + bh - 2), rnd.randint(1, 2))
                            elif rnd.random() < 0.05:  # grieta
                                pygame.draw.line(bg, MORTAR_COLOR, (left + 2, y + 1), (min(right, left + 7), y + bh - 2), 1)
                        bx += bw

                # Bordes: luz arriba, sombra abajo, para dar volumen
                if not is_stone(c, r - 1) and r > 0:
                    pygame.draw.line(bg, STONE_LIGHT, (x0, y0), (x0 + T - 1, y0), 2)
                if not is_stone(c - 1, r) and c > 0:
                    pygame.draw.line(bg, (150, 110, 230), (x0, y0), (x0, y0 + T - 1), 1)
                if not is_stone(c + 1, r) and c < COLS - 1:
                    pygame.draw.line(bg, (40, 24, 80), (x0 + T - 1, y0), (x0 + T - 1, y0 + T - 1), 1)
                if r + 1 < ROWS and not self.stone[r + 1][c]:
                    shadow = pygame.Surface((T, 8), pygame.SRCALPHA)
                    for i in range(8):
                        pygame.draw.line(shadow, (0, 0, 0, 110 - i * 14), (0, i), (T, i))
                    bg.blit(shadow, (x0, y0 + T))

        # 3) Antorchas en muros que dan a un pasillo (posiciones simétricas)
        self.torches = []
        for r in range(ROWS - 1):
            for c in (3, 10, 17, 24):
                if self.grid[r][c] == "#" and not self.stone[r + 1][c] and r in (0, 7, 15, 21):
                    self.torches.append((c, r))
        for c, r in self.torches:  # soporte de hierro
            x, y = c * T + T // 2, r * T + HUD_HEIGHT
            pygame.draw.rect(bg, (40, 36, 44), (x - 2, y + T - 12, 5, 11))
            pygame.draw.rect(bg, (95, 70, 45), (x - 3, y + T - 14, 7, 4))

        self.background = bg

        # Niebla de colores (se dibuja una vez y luego solo se desplaza)
        self.fog = []
        rnd = random.Random(42)
        for i in range(9):
            rad = rnd.randint(70, 130)
            spr = pygame.Surface((rad * 2, rad * 2), pygame.SRCALPHA)
            draw_soft_glow(spr, FOG_COLORS[i % len(FOG_COLORS)], (rad, rad), rad, 55, steps=14)
            self.fog.append({
                "sprite": spr, "rad": rad,
                "x0": rnd.uniform(0, WIDTH), "y": rnd.uniform(HUD_HEIGHT, HEIGHT),
                "speed": rnd.uniform(8, 22) * rnd.choice((-1, 1)),
                "drift": rnd.uniform(0, 6.28),
            })

    def draw_fog(self):
        span = WIDTH + 300
        for f in self.fog:
            x = (f["x0"] + f["speed"] * self.anim_time) % span - 150
            y = f["y"] + math.sin(self.anim_time * 0.4 + f["drift"]) * 18
            self.screen.blit(f["sprite"], (int(x - f["rad"]), int(y - f["rad"])))

    # ---------- Murciélagos ----------
    def update_bats(self, dt):
        self.bat_timer -= dt
        if self.bat_timer <= 0:
            self.bat_timer = random.uniform(4.0, 9.0)
            going_right = random.random() < 0.5
            for k in range(random.randint(1, 3)):  # a veces vuelan en grupo
                self.bats.append({
                    "x": -30 - k * 40 if going_right else WIDTH + 30 + k * 40,
                    "y": random.uniform(HUD_HEIGHT + 40, HEIGHT - 40) + k * 18,
                    "vx": random.uniform(110, 170) * (1 if going_right else -1),
                    "phase": random.uniform(0, 6.28),
                })
        for b in self.bats:
            b["x"] += b["vx"] * dt
            b["phase"] += dt * 14
        self.bats = [b for b in self.bats if -150 < b["x"] < WIDTH + 150]

    def draw_bats(self):
        for b in self.bats:
            x, y = b["x"], b["y"] + math.sin(b["phase"] * 0.3) * 10
            flap = math.sin(b["phase"]) * 7
            draw_glow(self.screen, (255, 60, 200), (x, y), 16, 40)
            for side in (-1, 1):
                pygame.draw.polygon(self.screen, (120, 40, 190), [
                    (x + side * 3, y - 2),
                    (x + side * 12, y - 6 - flap),
                    (x + side * 17, y - 1 - flap * 0.5),
                    (x + side * 12, y + 1),
                    (x + side * 8, y + 4),
                ])
            pygame.draw.ellipse(self.screen, (70, 20, 120), (int(x - 4), int(y - 5), 8, 10))
            pygame.draw.polygon(self.screen, (70, 20, 120), [(x - 4, y - 4), (x - 3, y - 8), (x - 1, y - 5)])
            pygame.draw.polygon(self.screen, (70, 20, 120), [(x + 4, y - 4), (x + 3, y - 8), (x + 1, y - 5)])
            pygame.draw.circle(self.screen, (255, 70, 120), (int(x - 2), int(y - 2)), 1)
            pygame.draw.circle(self.screen, (255, 70, 120), (int(x + 2), int(y - 2)), 1)

    def draw_torches(self):
        T = TILE_SIZE
        for i, (c, r) in enumerate(self.torches):
            x, y = c * T + T // 2, r * T + HUD_HEIGHT + T - 15
            fl = math.sin(self.anim_time * 11.0 + i * 2.1) + 0.5 * math.sin(self.anim_time * 17.0 + i)
            col = TORCH_COLORS.get(r, TORCH_LIGHT)
            core = tuple(min(255, k + 150) for k in col)  # centro casi blanco
            draw_soft_glow(self.screen, col, (x, y + 10), 56 + fl * 3, 150)
            h = 10 + fl * 1.5
            pygame.draw.polygon(self.screen, col, [(x - 5, y + 1), (x + fl * 0.8, y - h), (x + 5, y + 1)])
            pygame.draw.polygon(self.screen, core, [(x - 2, y + 1), (x + fl * 0.5, y - h * 0.55), (x + 2, y + 1)])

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
                    self.sound.toggle_mute()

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

        self.update_bats(dt)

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
            self.popups.append(FloatingText(px, py - 10, "¡PODER!", ACCENT_CYAN, 0.9))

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
        self.screen.blit(self.background, (0, 0))
        self.draw_fog()
        self.draw_torches()

        # Reja de hierro con brillo mágico en la puerta de la jaula
        pulse = 0.6 + 0.4 * math.sin(self.anim_time * 3.0)
        for r in range(ROWS):
            for c in range(COLS):
                if self.grid[r][c] == "-":
                    x, y = c * TILE_SIZE, r * TILE_SIZE + HUD_HEIGHT
                    draw_glow(self.screen, DOOR_COLOR, (x + TILE_SIZE // 2, y + TILE_SIZE // 2), 16, 40 * pulse)
                    pygame.draw.line(self.screen, IRON_COLOR, (x, y + 9), (x + TILE_SIZE, y + 9), 3)
                    pygame.draw.line(self.screen, IRON_COLOR, (x, y + 19), (x + TILE_SIZE, y + 19), 3)
                    for bx in range(x + 3, x + TILE_SIZE, 7):
                        pygame.draw.line(self.screen, (105, 100, 115), (bx, y + 4), (bx, y + TILE_SIZE - 4), 2)

        for c, r in self.pellets:
            cx = c * TILE_SIZE + TILE_SIZE // 2
            cy = r * TILE_SIZE + TILE_SIZE // 2 + HUD_HEIGHT
            pygame.draw.circle(self.screen, PELLET_COLOR, (cx, cy), 3)

        power_r = 6 + int(2.2 * math.sin(self.anim_time * 8.0))
        for c, r in self.power_pellets:
            cx = c * TILE_SIZE + TILE_SIZE // 2
            cy = r * TILE_SIZE + TILE_SIZE // 2 + HUD_HEIGHT
            draw_glow(self.screen, POWER_COLOR, (cx, cy), power_r + 5, 60)
            h = max(5, power_r + 1)
            pygame.draw.polygon(self.screen, POWER_COLOR, [(cx, cy - h), (cx + h * 0.7, cy), (cx, cy + h), (cx - h * 0.7, cy)])
            pygame.draw.polygon(self.screen, (255, 200, 240), [(cx, cy - h * 0.5), (cx + h * 0.3, cy), (cx, cy + h * 0.5), (cx - h * 0.3, cy)])

    def draw_hud(self):
        pygame.draw.rect(self.screen, (20, 17, 24), (0, 0, WIDTH, HUD_HEIGHT))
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

        for i in range(max(0, self.lives)):  # vidas = orbes del espíritu
            lx = WIDTH - 20 - i * 24
            ly = HUD_HEIGHT // 2
            draw_glow(self.screen, SPIRIT_AURA, (lx, ly), 11, 50)
            pygame.draw.circle(self.screen, PACMAN_COLOR, (lx, ly), 7)
            pygame.draw.circle(self.screen, SPIRIT_CORE, (lx - 2, ly - 2), 3)

    def draw_overlay(self, title, subtitle, title_color, extra=None):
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
        if extra:
            e_surf = self.font_pop.render(extra, True, ACCENT_PINK)
            self.screen.blit(e_surf, e_surf.get_rect(center=(WIDTH // 2, cy + 76)))

    def draw(self):
        self.screen.fill(BG_COLOR)
        self.draw_maze()
        self.draw_hud()

        self.draw_bats()

        for g in self.ghosts:
            g.draw(self.screen, self.scared_timer)

        self.pacman.draw(self.screen)

        for p in self.particles:
            p.draw(self.screen)

        for pop in self.popups:
            pop.draw(self.screen, self.font_pop)

        if self.state == "START":
            self.draw_overlay("GUARDIÁN DEL LABERINTO", "Presiona ENTER o ESPACIO para jugar", PACMAN_COLOR,
                              "Fuego persigue · Viento se adelanta · Agua corta camino · Gárgola patrulla")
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