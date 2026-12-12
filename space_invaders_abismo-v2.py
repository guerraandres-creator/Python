import json
import math
import os
import random
import struct
import pygame

# ==============================================================================
# SPACE INVADERS: ABISMO CÓSMICO — EDICIÓN DEFINITIVA (PYGAME-CE)
# Incluye:
#   - Pantalla de título y pausa [P]
#   - Aceleración progresiva de la horda según enemigos restantes
#   - Animación de 2 cuadros por especie alienígena
#   - Proyectiles enemigos diferenciados por especie
#   - 4 escudos destructibles con erosión visual
#   - Power-ups cayendo al destruir alienígenas (Disparo Triple, Escudo, Láser)
#   - Jefe "Leviatán Madre" cada 3 oleadas con barra de vida y patrón en abanico
#   - Flash de impacto, sacudida de pantalla y audio dinámico con [M]
#   - Guardado automático de RÉCORD (HIGH SCORE) en JSON
# ==============================================================================

WIDTH, HEIGHT = 920, 720
FPS = 60
SAMPLE_RATE = 44100
RECORD_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "record_abismo.json")


def cargar_record() -> int:
    try:
        if os.path.exists(RECORD_FILE):
            with open(RECORD_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return int(data.get("high_score", 0))
    except (OSError, ValueError, TypeError):
        pass
    return 0


def guardar_record(puntaje: int):
    try:
        actual = cargar_record()
        if puntaje > actual:
            with open(RECORD_FILE, "w", encoding="utf-8") as f:
                json.dump({"high_score": int(puntaje)}, f, indent=2)
    except OSError:
        pass


def generar_tono_onda(freq: float, duracion: float, volumen: float = 0.25, tipo: str = "square") -> bytes:
    """Genera muestras PCM estéreo de 16 bits sin depender de librerías externas."""
    n_samples = int(SAMPLE_RATE * duracion)
    buf = bytearray()
    for i in range(n_samples):
        t = i / SAMPLE_RATE
        env = 1.0
        if i < 200:
            env = i / 200.0
        elif i > n_samples - 400:
            env = max(0.0, (n_samples - i) / 400.0)

        if freq <= 0:
            val = 0.0
        elif tipo == "sine":
            val = math.sin(2.0 * math.pi * freq * t)
        elif tipo == "saw":
            val = 2.0 * ((freq * t) % 1.0) - 1.0
        elif tipo == "noise":
            val = random.uniform(-1.0, 1.0) * math.exp(-6.0 * t)
        else:
            val = 1.0 if math.sin(2.0 * math.pi * freq * t) >= 0 else -1.0

        sample = int(max(-1.0, min(1.0, val * volumen * env)) * 32767)
        buf += struct.pack("<hh", sample, sample)
    return bytes(buf)


def crear_pista_musical(modo_jefe: bool = False) -> pygame.mixer.Sound:
    """Sintetiza un loop musical arcade/synthwave (normal o modo jefe)."""
    if not modo_jefe:
        notas_bajo = [
            (110.00, 0.21), (110.00, 0.21), (130.81, 0.21), (164.81, 0.21),
            (87.31, 0.21),  (87.31, 0.21),  (110.00, 0.21), (130.81, 0.21),
            (73.42, 0.21),  (73.42, 0.21),  (87.31, 0.21),  (110.00, 0.21),
            (82.41, 0.21),  (82.41, 0.21),  (123.47, 0.21), (164.81, 0.21),
        ]
        arpegio = [
            440.00, 523.25, 659.25, 523.25,
            349.23, 440.00, 523.25, 440.00,
            293.66, 349.23, 440.00, 349.23,
            329.63, 415.30, 493.88, 659.25,
        ]
        ganancia_lead = 0.08
    else:
        notas_bajo = [
            (73.42, 0.16), (73.42, 0.16), (110.00, 0.16), (73.42, 0.16),
            (69.30, 0.16), (69.30, 0.16), (103.83, 0.16), (69.30, 0.16),
            (65.41, 0.16), (65.41, 0.16), (98.00, 0.16),  (65.41, 0.16),
            (82.41, 0.16), (123.47, 0.16), (164.81, 0.16), (123.47, 0.16),
        ]
        arpegio = [
            587.33, 622.25, 587.33, 440.00,
            554.37, 587.33, 554.37, 415.30,
            523.25, 554.37, 523.25, 392.00,
            659.25, 622.25, 587.33, 493.88,
        ]
        ganancia_lead = 0.10

    pista = bytearray()
    for (f_bajo, dur), f_arp in zip(notas_bajo, arpegio):
        n_samples = int(SAMPLE_RATE * dur)
        for i in range(n_samples):
            t = i / SAMPLE_RATE
            env_arp = math.exp(-4.8 * t)
            bajo = 2.0 * ((f_bajo * t) % 1.0) - 1.0
            lead = 1.0 if math.sin(2.0 * math.pi * f_arp * t) >= 0 else -1.0
            mezcla = (bajo * 0.15) + (lead * ganancia_lead * env_arp)
            sample = int(max(-1.0, min(1.0, mezcla)) * 32767)
            pista += struct.pack("<hh", sample, sample)
    return pygame.mixer.Sound(buffer=bytes(pista))


def crear_efectos_sonido() -> dict:
    """Crea efectos de sonido sintetizados para disparos, explosiones, power-ups y daño."""
    laser_buf = bytearray()
    dur_laser = 0.11
    n_laser = int(SAMPLE_RATE * dur_laser)
    for i in range(n_laser):
        t = i / SAMPLE_RATE
        freq = 980.0 - (690.0 * (t / dur_laser))
        val = (1.0 if math.sin(2.0 * math.pi * freq * t) >= 0 else -1.0) * (1.0 - t / dur_laser) * 0.20
        s = int(max(-1.0, min(1.0, val)) * 32767)
        laser_buf += struct.pack("<hh", s, s)

    return {
        "laser": pygame.mixer.Sound(buffer=bytes(laser_buf)),
        "explosion": pygame.mixer.Sound(buffer=generar_tono_onda(95, 0.26, 0.30, "noise")),
        "hit": pygame.mixer.Sound(buffer=generar_tono_onda(140, 0.34, 0.35, "saw")),
        "powerup": pygame.mixer.Sound(buffer=generar_tono_onda(660, 0.18, 0.24, "sine")),
    }


def dibujar_alienigena_aterrador(surface: pygame.Surface, rect: pygame.Rect, tipo: int, frame: int, flash: bool = False):
    """Dibuja 3 especies alienígenas aterradoras con animación de 2 cuadros y flash de impacto."""
    cx, cy = rect.centerx, rect.centery
    w, h = rect.width, rect.height
    cuadro = (frame // 14) % 2
    pulso = math.sin(frame * 0.18 + tipo) * 2.5

    if tipo == 0:
        cuerpo_color = (255, 255, 255) if flash else (235, 25, 135)
        borde_color = (255, 255, 255) if flash else (0, 245, 255)
        ojo_color = (255, 255, 80)

        for lado in (-1, 1):
            for idx in range(3):
                offset_y = -6 + idx * 7
                extension = 3 if cuadro == 0 else -3
                onda = math.sin(frame * 0.22 + idx) * 4 * lado + extension * lado
                p1 = (cx + lado * (w * 0.32), cy + offset_y)
                p2 = (cx + lado * (w * 0.52), cy + offset_y - 5 + onda)
                p3 = (cx + lado * (w * 0.57), cy + offset_y + 8 - onda)
                pygame.draw.lines(surface, borde_color, False, [p1, p2, p3], 2)

        cuerpo = pygame.Rect(cx - w * 0.34, cy - h * 0.34, w * 0.68, h * 0.62)
        pygame.draw.ellipse(surface, cuerpo_color, cuerpo)
        pygame.draw.ellipse(surface, borde_color, cuerpo, 2)

        pygame.draw.polygon(surface, (255, 90, 0), [(cx - 12, cy - 10), (cx - 19, cy - 22), (cx - 5, cy - 13)])
        pygame.draw.polygon(surface, (255, 90, 0), [(cx + 12, cy - 10), (cx + 19, cy - 22), (cx + 5, cy - 13)])

        ojos = [(cx - 8, cy - 4, 4), (cx + 8, cy - 4, 4), (cx - 3, cy - 9, 2), (cx + 3, cy - 9, 2)]
        for ox, oy, r in ojos:
            pygame.draw.circle(surface, ojo_color, (ox, oy), r)
            pygame.draw.circle(surface, (20, 0, 20), (ox, oy), max(1, r - 2))

        pygame.draw.arc(surface, (255, 255, 255), (cx - 10, cy + 1, 20, 10), math.pi, 2 * math.pi, 2)
        colmillos_y = 10 if cuadro == 0 else 8
        for fx in (-7, -2, 3, 8):
            pygame.draw.line(surface, (255, 255, 255), (cx + fx, cy + 5), (cx + fx, cy + colmillos_y), 2)

    elif tipo == 1:
        cuerpo_color = (255, 255, 255) if flash else (50, 235, 90)
        segundo_color = (255, 255, 255) if flash else (140, 35, 220)
        ojo_color = (255, 30, 50)

        for idx, tx in enumerate(range(-14, 15, 7)):
            desp = math.sin(frame * 0.25 + idx) * 4 + (2 if cuadro == 0 else -2)
            pygame.draw.line(surface, segundo_color, (cx + tx, cy + 8), (cx + tx + desp, cy + 20), 3)

        puntos = [
            (cx, cy - 18),
            (cx + 18, cy - 8),
            (cx + 15, cy + 9),
            (cx - 15, cy + 9),
            (cx - 18, cy - 8),
        ]
        pygame.draw.polygon(surface, cuerpo_color, puntos)
        pygame.draw.polygon(surface, segundo_color, puntos, 2)

        pygame.draw.circle(surface, ojo_color, (cx - 8, cy - 3), 4)
        pygame.draw.circle(surface, ojo_color, (cx + 8, cy - 3), 4)
        pygame.draw.circle(surface, (255, 220, 0), (cx, cy - 9), 3)
        pygame.draw.circle(surface, (0, 0, 0), (cx - 8, cy - 3), 2)
        pygame.draw.circle(surface, (0, 0, 0), (cx + 8, cy - 3), 2)

        apertura = 4 if cuadro == 0 else 1
        pygame.draw.polygon(
            surface,
            (255, 240, 200),
            [(cx - 11, cy + 6), (cx - 5 - apertura, cy + 15), (cx - 3, cy + 7)],
        )
        pygame.draw.polygon(
            surface,
            (255, 240, 200),
            [(cx + 11, cy + 6), (cx + 5 + apertura, cy + 15), (cx + 3, cy + 7)],
        )

    else:
        cuerpo_color = (255, 255, 255) if flash else (255, 95, 15)
        corona_color = (255, 255, 255) if flash else (255, 220, 30)

        rot_extra = 22 if cuadro == 0 else 0
        for ang_deg in range(0, 360, 45):
            rad = math.radians(ang_deg + frame * 2 + rot_extra)
            r_in = 13
            r_out = 21 + pulso
            p_in = (cx + math.cos(rad) * r_in, cy + math.sin(rad) * r_in)
            p_out = (cx + math.cos(rad) * r_out, cy + math.sin(rad) * r_out)
            pygame.draw.line(surface, corona_color, p_in, p_out, 3)

        pygame.draw.circle(surface, cuerpo_color, (cx, cy), 15)
        pygame.draw.circle(surface, (120, 0, 40), (cx, cy), 15, 2)

        pygame.draw.circle(surface, (255, 255, 255), (cx, cy - 2), 8)
        pygame.draw.ellipse(surface, (210, 0, 0), (cx - 3, cy - 8, 6, 12))
        pygame.draw.ellipse(surface, (0, 0, 0), (cx - 1, cy - 7, 2, 10))

        pygame.draw.rect(surface, (40, 0, 15), (cx - 9, cy + 7, 18, 5))
        for dx in range(-7, 8, 4):
            pygame.draw.line(surface, (255, 255, 255), (cx + dx, cy + 7), (cx + dx, cy + 11), 1)


def dibujar_jefe_leviatán(surface: pygame.Surface, jefe: dict, frame: int):
    """Dibuja al Jefe Leviatán Madre y su barra de vida superior."""
    rect = jefe["rect"]
    cx, cy = rect.centerx, rect.centery
    flash = jefe["flash"] > 0
    pulso = math.sin(frame * 0.2) * 5

    # Tentáculos colosales
    for idx in range(-3, 4):
        base_x = cx + idx * 24
        onda_x = math.sin(frame * 0.16 + idx) * 14
        pygame.draw.line(surface, (255, 255, 255) if flash else (180, 30, 255), (base_x, rect.bottom - 6), (base_x + onda_x, rect.bottom + 24), 5)

    # Cuerpo principal
    cuerpo_col = (255, 255, 255) if flash else (190, 20, 90)
    borde_col = (255, 230, 40)
    pygame.draw.ellipse(surface, cuerpo_col, rect)
    pygame.draw.ellipse(surface, borde_col, rect, 4)

    # Cuernos
    pygame.draw.polygon(surface, (255, 110, 0), [(cx - 48, rect.top + 8), (cx - 72, rect.top - 22), (cx - 24, rect.top + 4)])
    pygame.draw.polygon(surface, (255, 110, 0), [(cx + 48, rect.top + 8), (cx + 72, rect.top - 22), (cx + 24, rect.top + 4)])

    # Múltiples ojos amenazantes
    for ox in (-40, -14, 14, 40):
        pygame.draw.circle(surface, (255, 255, 120), (cx + ox, cy - 4), 8)
        pygame.draw.circle(surface, (220, 0, 30), (cx + ox, cy - 4), 4)

    # Fauces con colmillos
    pygame.draw.rect(surface, (30, 0, 10), (cx - 36, cy + 10 + pulso * 0.2, 72, 12))
    for kx in range(-30, 31, 10):
        pygame.draw.polygon(surface, (255, 255, 255), [(cx + kx - 3, cy + 10), (cx + kx + 3, cy + 10), (cx + kx, cy + 20)])

    # Barra de vida del jefe
    barra_w, barra_h = 340, 14
    bx = WIDTH // 2 - barra_w // 2
    by = 52
    proporcion = max(0.0, jefe["hp"] / jefe["max_hp"])
    pygame.draw.rect(surface, (40, 15, 35), (bx, by, barra_w, barra_h), border_radius=6)
    pygame.draw.rect(surface, (255, 50, 110), (bx, by, int(barra_w * proporcion), barra_h), border_radius=6)
    pygame.draw.rect(surface, (255, 230, 90), (bx, by, barra_w, barra_h), 2, border_radius=6)


def dibujar_nave_jugador(surface: pygame.Surface, rect: pygame.Rect, escudo_activo: bool, invulnerable: bool):
    """Dibuja la nave del jugador, escudo energético si está activo y parpadeo si es invulnerable."""
    if invulnerable and (pygame.time.get_ticks() // 90) % 2 == 0:
        return

    cx, cy = rect.centerx, rect.centery
    pygame.draw.polygon(surface, (255, 140, 0), [(cx - 12, rect.bottom), (cx - 6, rect.bottom + 10), (cx - 2, rect.bottom)])
    pygame.draw.polygon(surface, (255, 140, 0), [(cx + 12, rect.bottom), (cx + 6, rect.bottom + 10), (cx + 2, rect.bottom)])

    puntos = [
        (cx, rect.top),
        (rect.right - 8, cy + 4),
        (rect.right, rect.bottom),
        (cx + 10, rect.bottom - 5),
        (cx - 10, rect.bottom - 5),
        (rect.left, rect.bottom),
        (rect.left + 8, cy + 4),
    ]
    pygame.draw.polygon(surface, (30, 210, 255), puntos)
    pygame.draw.polygon(surface, (220, 250, 255), puntos, 2)
    pygame.draw.ellipse(surface, (15, 35, 70), (cx - 6, cy - 6, 12, 16))

    if escudo_activo:
        pygame.draw.arc(surface, (0, 255, 180), rect.inflate(18, 18), 0, math.pi * 2, 3)


def dibujar_proyectil_enemigo(surface: pygame.Surface, bala: dict, frame: int):
    """Dibuja proyectiles diferenciados por especie o jefe."""
    r = bala["rect"]
    estilo = bala.get("estilo", 0)
    if estilo == 0:
        # Rayo zigzag magenta/cian
        pygame.draw.rect(surface, (255, 40, 160), r, border_radius=2)
        pygame.draw.circle(surface, (0, 255, 255), (r.centerx, r.bottom), 3)
    elif estilo == 1:
        # Espora tóxica verde pulsante
        radio = 5 + int(math.sin(frame * 0.4) * 1.5)
        pygame.draw.circle(surface, (70, 255, 90), r.center, radio)
        pygame.draw.circle(surface, (180, 40, 255), r.center, max(2, radio - 2), 1)
    else:
        # Plasma solar / jefe
        pygame.draw.circle(surface, (255, 180, 20), r.center, 6)
        pygame.draw.circle(surface, (255, 40, 40), r.center, 3)


class Particula:
    def __init__(self, x: float, y: float, color: tuple):
        self.x = x
        self.y = y
        ang = random.uniform(0, 2 * math.pi)
        vel = random.uniform(1.5, 5.8)
        self.vx = math.cos(ang) * vel
        self.vy = math.sin(ang) * vel
        self.vida = random.randint(18, 36)
        self.color = color

    def update(self):
        self.x += self.vx
        self.y += self.vy
        self.vida -= 1

    def draw(self, surface: pygame.Surface):
        if self.vida > 0:
            pygame.draw.circle(surface, self.color, (int(self.x), int(self.y)), max(1, self.vida // 9))


def crear_escudos() -> list:
    """Crea 4 búnkeres destructibles compuestos por bloques pequeños."""
    bloques = []
    centros_x = [165, 365, 565, 765]
    base_y = HEIGHT - 155
    for cx in centros_x:
        for fila in range(4):
            for col in range(7):
                # Hueco inferior central tipo búnker
                if fila >= 2 and 2 <= col <= 4:
                    continue
                bx = cx - 35 + col * 10
                by = base_y + fila * 9
                bloques.append({"rect": pygame.Rect(bx, by, 9, 8), "hp": 2})
    return bloques


def crear_oleada(nivel: int) -> list:
    enemigos = []
    filas = min(6, 4 + (nivel - 1) // 2)
    columnas = 10
    for f in range(filas):
        tipo = f % 3
        for c in range(columnas):
            x = 110 + c * 70
            y = 95 + f * 54
            enemigos.append({"rect": pygame.Rect(x, y, 44, 38), "tipo": tipo, "flash": 0})
    return enemigos


def crear_jefe(nivel: int) -> dict:
    hp_jefe = 35 + (nivel // 3) * 20
    return {
        "rect": pygame.Rect(WIDTH // 2 - 70, 92, 140, 64),
        "hp": hp_jefe,
        "max_hp": hp_jefe,
        "dir": 1,
        "vel": 2.4 + min(2.5, nivel * 0.15),
        "flash": 0,
        "patrones_cd": 55,
    }


def main():
    pygame.mixer.pre_init(SAMPLE_RATE, -16, 2, 512)
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Space Invaders: Abismo Cósmico — Edición Definitiva")
    clock = pygame.time.Clock()

    fuente_hud = pygame.font.SysFont("arial", 20, bold=True)
    fuente_grande = pygame.font.SysFont("arial", 44, bold=True)
    fuente_media = pygame.font.SysFont("arial", 22)
    fuente_peq = pygame.font.SysFont("arial", 17)

    musica_normal = crear_pista_musical(modo_jefe=False)
    musica_jefe = crear_pista_musical(modo_jefe=True)
    sfx = crear_efectos_sonido()

    musica_activa = True
    pista_actual_jefe = False
    musica_normal.play(loops=-1)

    high_score = cargar_record()

    estrellas = [
        [
            random.randint(0, WIDTH),
            random.randint(0, HEIGHT),
            random.uniform(0.4, 2.2),
            random.choice([(255, 255, 255), (140, 220, 255), (255, 180, 240), (255, 240, 160)]),
        ]
        for _ in range(95)
    ]

    def iniciar_partida():
        return {
            "jugador": pygame.Rect(WIDTH // 2 - 26, HEIGHT - 68, 52, 34),
            "balas_jugador": [],
            "balas_enemigas": [],
            "enemigos": crear_oleada(1),
            "jefe": None,
            "escudos": crear_escudos(),
            "powerups": [],
            "dir_enemigos": 1,
            "vel_base_enemigos": 1.5,
            "puntaje": 0,
            "vidas": 3,
            "nivel": 1,
            "cooldown_disparo": 0,
            "invuln_timer": 0,
            "shake_timer": 0,
            "triple_timer": 0,
            "laser_timer": 0,
            "escudo_timer": 0,
            "particulas": [],
            "pausado": False,
            "game_over": False,
            "record_guardado": False,
        }

    pantalla = "titulo"  # "titulo" | "jugando"
    estado = iniciar_partida()
    frame = 0
    running = True

    while running:
        clock.tick(FPS)
        frame += 1

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_m:
                    musica_activa = not musica_activa
                    if musica_activa:
                        (musica_jefe if pista_actual_jefe else musica_normal).play(loops=-1)
                    else:
                        musica_normal.stop()
                        musica_jefe.stop()
                elif pantalla == "titulo" and event.key in (pygame.K_RETURN, pygame.K_SPACE):
                    estado = iniciar_partida()
                    pantalla = "jugando"
                elif pantalla == "jugando":
                    if event.key == pygame.K_p and not estado["game_over"]:
                        estado["pausado"] = not estado["pausado"]
                    elif event.key == pygame.K_r and estado["game_over"]:
                        estado = iniciar_partida()

        # Sincronizar pista musical según si hay jefe activo
        es_jefe_ahora = pantalla == "jugando" and estado["jefe"] is not None
        if es_jefe_ahora != pista_actual_jefe:
            pista_actual_jefe = es_jefe_ahora
            musica_normal.stop()
            musica_jefe.stop()
            if musica_activa:
                (musica_jefe if pista_actual_jefe else musica_normal).play(loops=-1)

        # Fondo estrellado
        for est in estrellas:
            est[1] += est[2]
            if est[1] > HEIGHT:
                est[1] = 0
                est[0] = random.randint(0, WIDTH)

        if pantalla == "jugando" and not estado["pausado"] and not estado["game_over"]:
            keys = pygame.key.get_pressed()

            # Temporizadores de estado
            if estado["invuln_timer"] > 0:
                estado["invuln_timer"] -= 1
            if estado["shake_timer"] > 0:
                estado["shake_timer"] -= 1
            if estado["triple_timer"] > 0:
                estado["triple_timer"] -= 1
            if estado["laser_timer"] > 0:
                estado["laser_timer"] -= 1
            if estado["escudo_timer"] > 0:
                estado["escudo_timer"] -= 1

            # Movimiento jugador
            vel_jugador = 6.8
            if (keys[pygame.K_LEFT] or keys[pygame.K_a]) and estado["jugador"].left > 20:
                estado["jugador"].x -= vel_jugador
            if (keys[pygame.K_RIGHT] or keys[pygame.K_d]) and estado["jugador"].right < WIDTH - 20:
                estado["jugador"].x += vel_jugador

            # Disparo jugador
            if estado["cooldown_disparo"] > 0:
                estado["cooldown_disparo"] -= 1
            if keys[pygame.K_SPACE] and estado["cooldown_disparo"] == 0:
                perforante = estado["laser_timer"] > 0
                color_bala = (255, 230, 40) if perforante else (0, 255, 220)
                jx = estado["jugador"].centerx
                jy = estado["jugador"].top

                if estado["triple_timer"] > 0:
                    angulos = [-0.22, 0.0, 0.22]
                else:
                    angulos = [0.0]

                for ang in angulos:
                    bala_rect = pygame.Rect(jx - 3, jy - 14, 6, 16)
                    estado["balas_jugador"].append({
                        "rect": bala_rect,
                        "vx": math.sin(ang) * 10.5,
                        "vy": -math.cos(ang) * 10.5,
                        "perforante": perforante,
                        "color": color_bala,
                        "golpeados": set(),
                    })

                estado["cooldown_disparo"] = 13
                sfx["laser"].play()

            # Actualizar balas del jugador
            for b in estado["balas_jugador"][:]:
                b["rect"].x += b["vx"]
                b["rect"].y += b["vy"]
                if b["rect"].bottom < 0 or b["rect"].right < 0 or b["rect"].left > WIDTH:
                    estado["balas_jugador"].remove(b)

            # Colisión balas jugador vs escudos
            for b in estado["balas_jugador"][:]:
                for esc in estado["escudos"][:]:
                    if b["rect"].colliderect(esc["rect"]):
                        esc["hp"] -= 1
                        if esc["hp"] <= 0:
                            estado["escudos"].remove(esc)
                        if not b["perforante"] and b in estado["balas_jugador"]:
                            estado["balas_jugador"].remove(b)
                        break

            # Aceleración progresiva de la horda según enemigos restantes
            if estado["enemigos"]:
                total_inicial = 50
                restantes = len(estado["enemigos"])
                factor_aceleracion = 1.0 + (1.0 - min(1.0, restantes / total_inicial)) * 1.85
                vel_actual = (estado["vel_base_enemigos"] + estado["nivel"] * 0.14) * factor_aceleracion

                tocar_borde = False
                for en in estado["enemigos"]:
                    if en["flash"] > 0:
                        en["flash"] -= 1
                    en["rect"].x += estado["dir_enemigos"] * vel_actual
                    if en["rect"].right >= WIDTH - 24 or en["rect"].left <= 24:
                        tocar_borde = True

                if tocar_borde:
                    estado["dir_enemigos"] *= -1
                    for en in estado["enemigos"]:
                        en["rect"].y += 22
                        if en["rect"].bottom >= estado["jugador"].top:
                            estado["game_over"] = True

                # Disparos de alienígenas diferenciados por especie
                prob_disparo = min(0.055, 0.016 + estado["nivel"] * 0.004)
                if random.random() < prob_disparo:
                    tirador = random.choice(estado["enemigos"])
                    estilo = tirador["tipo"]
                    bala_en = {
                        "rect": pygame.Rect(tirador["rect"].centerx - 3, tirador["rect"].bottom, 7, 14),
                        "vx": 0.0,
                        "vy": 5.0 + estado["nivel"] * 0.32,
                        "estilo": estilo,
                        "fase": random.uniform(0, 6.28),
                    }
                    estado["balas_enemigas"].append(bala_en)

            # Lógica del Jefe Leviatán Madre
            jefe = estado["jefe"]
            if jefe is not None:
                if jefe["flash"] > 0:
                    jefe["flash"] -= 1
                jefe["rect"].x += jefe["dir"] * jefe["vel"]
                if jefe["rect"].right >= WIDTH - 30:
                    jefe["rect"].right = WIDTH - 30
                    jefe["dir"] = -1
                elif jefe["rect"].left <= 30:
                    jefe["rect"].left = 30
                    jefe["dir"] = 1

                jefe["patrones_cd"] -= 1
                if jefe["patrones_cd"] <= 0:
                    jefe["patrones_cd"] = 62
                    # Disparo en abanico de 5 proyectiles
                    for ang_deg in (-32, -16, 0, 16, 32):
                        rad = math.radians(90 + ang_deg)
                        vel_p = 4.6
                        estado["balas_enemigas"].append({
                            "rect": pygame.Rect(jefe["rect"].centerx - 4, jefe["rect"].bottom - 4, 8, 12),
                            "vx": math.cos(rad) * vel_p,
                            "vy": math.sin(rad) * vel_p,
                            "estilo": 2,
                            "fase": 0.0,
                        })

                # Colisiones balas jugador vs jefe
                for b in estado["balas_jugador"][:]:
                    if b["rect"].colliderect(jefe["rect"]):
                        if id(en := jefe) not in b["golpeados"]:
                            b["golpeados"].add(id(en))
                            jefe["hp"] -= 2 if b["perforante"] else 1
                            jefe["flash"] = 4
                            estado["puntaje"] += 25
                            if not b["perforante"] and b in estado["balas_jugador"]:
                                estado["balas_jugador"].remove(b)
                            if jefe["hp"] <= 0:
                                estado["puntaje"] += 1000
                                estado["shake_timer"] = 18
                                sfx["explosion"].play()
                                for _ in range(55):
                                    estado["particulas"].append(
                                        Particula(jefe["rect"].centerx, jefe["rect"].centery, random.choice([(255, 50, 130), (255, 220, 40), (0, 245, 255)]))
                                    )
                                estado["jefe"] = None
                                estado["nivel"] += 1
                                estado["enemigos"] = crear_oleada(estado["nivel"])
                                break

            # Colisiones balas jugador vs alienígenas
            colores_explosion = [(255, 40, 150), (60, 255, 110), (255, 140, 20)]
            for b in estado["balas_jugador"][:]:
                for idx_en, en in enumerate(estado["enemigos"][:]):
                    if b["rect"].colliderect(en["rect"]):
                        if idx_en in b["golpeados"]:
                            continue
                        b["golpeados"].add(idx_en)
                        en["flash"] = 3
                        estado["enemigos"].remove(en)
                        estado["puntaje"] += (3 - en["tipo"]) * 50
                        sfx["explosion"].play()
                        col_exp = colores_explosion[en["tipo"]]
                        for _ in range(18):
                            estado["particulas"].append(
                                Particula(en["rect"].centerx, en["rect"].centery, col_exp)
                            )

                        # Probabilidad de soltar power-up (16%)
                        if random.random() < 0.16:
                            tipo_pu = random.choice(["triple", "laser", "escudo"])
                            estado["powerups"].append({
                                "rect": pygame.Rect(en["rect"].centerx - 12, en["rect"].centery, 24, 24),
                                "tipo": tipo_pu,
                                "vy": 3.0,
                            })

                        if not b["perforante"] and b in estado["balas_jugador"]:
                            estado["balas_jugador"].remove(b)
                        break

            # Actualizar power-ups
            for pu in estado["powerups"][:]:
                pu["rect"].y += pu["vy"]
                if pu["rect"].top > HEIGHT:
                    estado["powerups"].remove(pu)
                elif pu["rect"].colliderect(estado["jugador"]):
                    sfx["powerup"].play()
                    if pu["tipo"] == "triple":
                        estado["triple_timer"] = 480
                    elif pu["tipo"] == "laser":
                        estado["laser_timer"] = 420
                    elif pu["tipo"] == "escudo":
                        estado["escudo_timer"] = 540
                    estado["puntaje"] += 100
                    estado["powerups"].remove(pu)

            # Actualizar balas enemigas
            for be in estado["balas_enemigas"][:]:
                be["fase"] += 0.25
                zigzag = math.sin(be["fase"]) * 1.8 if be.get("estilo") == 0 else 0.0
                be["rect"].x += be["vx"] + zigzag
                be["rect"].y += be["vy"]

                if be["rect"].top > HEIGHT or be["rect"].right < 0 or be["rect"].left > WIDTH:
                    estado["balas_enemigas"].remove(be)
                    continue

                # Choque con escudos
                golpeo_escudo = False
                for esc in estado["escudos"][:]:
                    if be["rect"].colliderect(esc["rect"]):
                        esc["hp"] -= 1
                        if esc["hp"] <= 0:
                            estado["escudos"].remove(esc)
                        estado["balas_enemigas"].remove(be)
                        golpeo_escudo = True
                        break
                if golpeo_escudo:
                    continue

                # Choque con jugador
                if be["rect"].colliderect(estado["jugador"]):
                    estado["balas_enemigas"].remove(be)
                    if estado["escudo_timer"] > 0:
                        estado["escudo_timer"] = 0
                        for _ in range(14):
                            estado["particulas"].append(
                                Particula(estado["jugador"].centerx, estado["jugador"].centery, (0, 255, 180))
                            )
                    elif estado["invuln_timer"] == 0:
                        estado["vidas"] -= 1
                        estado["invuln_timer"] = 75
                        estado["shake_timer"] = 12
                        sfx["hit"].play()
                        for _ in range(22):
                            estado["particulas"].append(
                                Particula(estado["jugador"].centerx, estado["jugador"].centery, (0, 230, 255))
                            )
                        if estado["vidas"] <= 0:
                            estado["game_over"] = True

            # Transición de oleada o aparición de Jefe cada 3 niveles
            if not estado["enemigos"] and estado["jefe"] is None:
                estado["nivel"] += 1
                estado["balas_enemigas"].clear()
                if estado["nivel"] % 3 == 0:
                    estado["jefe"] = crear_jefe(estado["nivel"])
                else:
                    estado["enemigos"] = crear_oleada(estado["nivel"])

            # Guardar récord al finalizar partida
            if estado["game_over"] and not estado["record_guardado"]:
                estado["record_guardado"] = True
                guardar_record(estado["puntaje"])
                high_score = max(high_score, estado["puntaje"])

        # Actualizar partículas
        for p in estado["particulas"][:]:
            p.update()
            if p.vida <= 0:
                estado["particulas"].remove(p)

        # ==================== DIBUJO CON SACUDIDA OPCIONAL ====================
        canvas = pygame.Surface((WIDTH, HEIGHT))
        canvas.fill((10, 8, 26))

        pygame.draw.circle(canvas, (28, 14, 58), (220, 180), 190)
        pygame.draw.circle(canvas, (14, 34, 62), (710, 420), 220)

        for x, y, r, col in estrellas:
            pygame.draw.circle(canvas, col, (int(x), int(y)), int(r))

        if pantalla == "titulo":
            titulo_txt = fuente_grande.render("SPACE INVADERS: ABISMO CÓSMICO", True, (0, 245, 255))
            sub_txt = fuente_media.render("Presiona [ENTER] o [ESPACIO] para iniciar", True, (255, 220, 80))
            rec_txt = fuente_hud.render(f"RÉCORD HISTÓRICO: {high_score} PTS", True, (255, 90, 170))

            canvas.blit(titulo_txt, titulo_txt.get_rect(center=(WIDTH // 2, 130)))
            canvas.blit(rec_txt, rec_txt.get_rect(center=(WIDTH // 2, 185)))
            canvas.blit(sub_txt, sub_txt.get_rect(center=(WIDTH // 2, 235)))

            # Muestra de las 3 especies
            descripciones = [
                (0, "Arácnido Abisal — 150 pts"),
                (1, "Depredador Tóxico — 100 pts"),
                (2, "Leviatán Solar — 50 pts"),
            ]
            for idx_sp, (sp_tipo, desc) in enumerate(descripciones):
                rx = 210 + idx_sp * 250
                dibujar_alienigena_aterrador(canvas, pygame.Rect(rx - 22, 325, 44, 38), sp_tipo, frame)
                lbl = fuente_peq.render(desc, True, (225, 235, 250))
                canvas.blit(lbl, lbl.get_rect(center=(rx, 382)))

            controles_txt = fuente_peq.render(
                "Controles: [←/→ o A/D] Mover  |  [ESPACIO] Disparar  |  [P] Pausa  |  [M] Música",
                True,
                (165, 180, 205),
            )
            canvas.blit(controles_txt, controles_txt.get_rect(center=(WIDTH // 2, 485)))

            pu_txt = fuente_peq.render(
                "Cápsulas especiales: [T] Disparo Triple  |  [L] Láser Perforante  |  [S] Escudo Energético",
                True,
                (120, 245, 190),
            )
            canvas.blit(pu_txt, pu_txt.get_rect(center=(WIDTH // 2, 520)))

        else:
            # Escudos destructibles
            for esc in estado["escudos"]:
                col_esc = (0, 220, 170) if esc["hp"] == 2 else (240, 180, 40)
                pygame.draw.rect(canvas, col_esc, esc["rect"], border_radius=2)

            # Power-ups
            colores_pu = {"triple": (255, 210, 40), "laser": (255, 60, 160), "escudo": (40, 255, 180)}
            letras_pu = {"triple": "T", "laser": "L", "escudo": "S"}
            for pu in estado["powerups"]:
                c_pu = colores_pu.get(pu["tipo"], (255, 255, 255))
                pygame.draw.circle(canvas, c_pu, pu["rect"].center, 12)
                pygame.draw.circle(canvas, (15, 20, 35), pu["rect"].center, 12, 2)
                txt_pu = fuente_peq.render(letras_pu.get(pu["tipo"], "?"), True, (10, 10, 20))
                canvas.blit(txt_pu, txt_pu.get_rect(center=pu["rect"].center))

            # Alienígenas
            for en in estado["enemigos"]:
                dibujar_alienigena_aterrador(canvas, en["rect"], en["tipo"], frame, flash=en["flash"] > 0)

            # Jefe
            if estado["jefe"] is not None:
                dibujar_jefe_leviatán(canvas, estado["jefe"], frame)

            # Jugador
            if not estado["game_over"]:
                dibujar_nave_jugador(
                    canvas,
                    estado["jugador"],
                    escudo_activo=estado["escudo_timer"] > 0,
                    invulnerable=estado["invuln_timer"] > 0,
                )

            # Balas jugador
            for b in estado["balas_jugador"]:
                pygame.draw.rect(canvas, b["color"], b["rect"], border_radius=3)

            # Balas enemigas
            for be in estado["balas_enemigas"]:
                dibujar_proyectil_enemigo(canvas, be, frame)

            # Partículas
            for p in estado["particulas"]:
                p.draw(canvas)

            # HUD superior
            hud_pts = fuente_hud.render(f"PTS: {estado['puntaje']}", True, (255, 255, 255))
            hud_rec = fuente_hud.render(f"RÉCORD: {max(high_score, estado['puntaje'])}", True, (255, 220, 70))
            hud_niv = fuente_hud.render(f"OLEADA: {estado['nivel']}", True, (0, 240, 255))
            hud_vid = fuente_hud.render(f"VIDAS: {'♥ ' * max(0, estado['vidas'])}", True, (255, 70, 130))
            hud_aud = fuente_peq.render("[M] Mús: ON" if musica_activa else "[M] Mús: OFF", True, (185, 195, 215))

            canvas.blit(hud_pts, (18, 14))
            canvas.blit(hud_rec, (165, 14))
            canvas.blit(hud_niv, (375, 14))
            canvas.blit(hud_vid, (520, 14))
            canvas.blit(hud_aud, (WIDTH - 135, 16))

            # Indicadores de power-ups activos
            activos = []
            if estado["triple_timer"] > 0:
                activos.append(f"TRIPLE ({estado['triple_timer'] // 60 + 1}s)")
            if estado["laser_timer"] > 0:
                activos.append(f"LÁSER ({estado['laser_timer'] // 60 + 1}s)")
            if estado["escudo_timer"] > 0:
                activos.append(f"ESCUDO ({estado['escudo_timer'] // 60 + 1}s)")
            if activos:
                lbl_act = fuente_peq.render("ACTIVO: " + " | ".join(activos), True, (80, 255, 200))
                canvas.blit(lbl_act, (18, HEIGHT - 28))

            if estado["pausado"]:
                overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
                overlay.fill((5, 5, 20, 165))
                canvas.blit(overlay, (0, 0))
                txt_p = fuente_grande.render("JUEGO EN PAUSA", True, (0, 245, 255))
                txt_p2 = fuente_media.render("Presiona [P] para continuar", True, (255, 255, 255))
                canvas.blit(txt_p, txt_p.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 20)))
                canvas.blit(txt_p2, txt_p2.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 30)))

            if estado["game_over"]:
                overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
                overlay.fill((5, 0, 15, 190))
                canvas.blit(overlay, (0, 0))
                txt_go = fuente_grande.render("INVASIÓN COMPLETADA — GAME OVER", True, (255, 50, 110))
                txt_pts = fuente_media.render(
                    f"Puntaje final: {estado['puntaje']} pts  |  Récord: {max(high_score, estado['puntaje'])} pts",
                    True,
                    (255, 255, 255),
                )
                txt_re = fuente_media.render("Presiona [R] para reiniciar", True, (0, 245, 255))
                canvas.blit(txt_go, txt_go.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 45)))
                canvas.blit(txt_pts, txt_pts.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 12)))
                canvas.blit(txt_re, txt_re.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 56)))

        offset_x = random.randint(-5, 5) if estado["shake_timer"] > 0 else 0
        offset_y = random.randint(-5, 5) if estado["shake_timer"] > 0 else 0
        screen.fill((0, 0, 0))
        screen.blit(canvas, (offset_x, offset_y))
        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()
