import math
import random
import struct
import pygame

# ==============================================================================
# SPACE INVADERS: ABISMO CÓSMICO (PYGAME + SINTETIZADOR DE AUDIO INTEGRADO)
# ==============================================================================

WIDTH, HEIGHT = 920, 700
FPS = 60
SAMPLE_RATE = 44100


def generar_tono_onda(freq: float, duracion: float, volumen: float = 0.25, tipo: str = "square") -> bytes:
    """Genera muestras PCM estéreo de 16 bits sin depender de numpy ni archivos externos."""
    n_samples = int(SAMPLE_RATE * duracion)
    buf = bytearray()
    for i in range(n_samples):
        t = i / SAMPLE_RATE
        # Envolvente suave para evitar clics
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
        else:  # square
            val = 1.0 if math.sin(2.0 * math.pi * freq * t) >= 0 else -1.0

        sample = int(max(-1.0, min(1.0, val * volumen * env)) * 32767)
        buf += struct.pack("<hh", sample, sample)
    return bytes(buf)


def crear_pista_musical() -> pygame.mixer.Sound:
    """Sintetiza un loop musical synthwave / arcade oscuro y envolvente."""
    # Progresión menor oscura (Am - F - Dm - E)
    notas_bajo = [
        (110.00, 0.22), (110.00, 0.22), (130.81, 0.22), (164.81, 0.22),
        (87.31, 0.22),  (87.31, 0.22),  (110.00, 0.22), (130.81, 0.22),
        (73.42, 0.22),  (73.42, 0.22),  (87.31, 0.22),  (110.00, 0.22),
        (82.41, 0.22),  (82.41, 0.22),  (123.47, 0.22), (164.81, 0.22),
    ]
    arpegio = [
        440.00, 523.25, 659.25, 523.25,
        349.23, 440.00, 523.25, 440.00,
        293.66, 349.23, 440.00, 349.23,
        329.63, 415.30, 493.88, 659.25,
    ]
    pista = bytearray()
    for (f_bajo, dur), f_arp in zip(notas_bajo, arpegio):
        n_samples = int(SAMPLE_RATE * dur)
        for i in range(n_samples):
            t = i / SAMPLE_RATE
            env_arp = math.exp(-4.5 * t)
            bajo = 2.0 * ((f_bajo * t) % 1.0) - 1.0
            lead = 1.0 if math.sin(2.0 * math.pi * f_arp * t) >= 0 else -1.0
            mezcla = (bajo * 0.14) + (lead * 0.08 * env_arp)
            sample = int(max(-1.0, min(1.0, mezcla)) * 32767)
            pista += struct.pack("<hh", sample, sample)
    return pygame.mixer.Sound(buffer=bytes(pista))


def crear_efectos_sonido() -> dict:
    """Crea efectos de disparo, explosión y daño por síntesis."""
    # Láser descendente
    laser_buf = bytearray()
    dur_laser = 0.12
    n_laser = int(SAMPLE_RATE * dur_laser)
    for i in range(n_laser):
        t = i / SAMPLE_RATE
        freq = 980.0 - (680.0 * (t / dur_laser))
        val = (1.0 if math.sin(2.0 * math.pi * freq * t) >= 0 else -1.0) * (1.0 - t / dur_laser) * 0.22
        s = int(max(-1.0, min(1.0, val)) * 32767)
        laser_buf += struct.pack("<hh", s, s)

    return {
        "laser": pygame.mixer.Sound(buffer=bytes(laser_buf)),
        "explosion": pygame.mixer.Sound(buffer=generar_tono_onda(90, 0.28, 0.32, "noise")),
        "hit": pygame.mixer.Sound(buffer=generar_tono_onda(140, 0.35, 0.35, "saw")),
    }


def dibujar_alienigena_aterrador(surface: pygame.Surface, rect: pygame.Rect, tipo: int, frame: int):
    """Dibuja 3 especies de alienígenas coloridos y aterradores con tentáculos, cuernos y múltiples ojos."""
    cx, cy = rect.centerx, rect.centery
    w, h = rect.width, rect.height
    pulso = math.sin(frame * 0.18 + tipo) * 2.5

    if tipo == 0:
        # ESPECIE 1: Arácnido Abisal Neón (Magenta eléctrico, cian y colmillos)
        cuerpo_color = (235, 25, 135)
        borde_color = (0, 245, 255)
        ojo_color = (255, 255, 80)

        # Patas/tentáculos articulados animados
        for lado in (-1, 1):
            for idx in range(3):
                offset_y = -6 + idx * 7
                onda = math.sin(frame * 0.22 + idx) * 4 * lado
                p1 = (cx + lado * (w * 0.32), cy + offset_y)
                p2 = (cx + lado * (w * 0.52), cy + offset_y - 5 + onda)
                p3 = (cx + lado * (w * 0.56), cy + offset_y + 8 - onda)
                pygame.draw.lines(surface, borde_color, False, [p1, p2, p3], 2)

        # Cráneo biomecánico
        cuerpo = pygame.Rect(cx - w * 0.34, cy - h * 0.34, w * 0.68, h * 0.62)
        pygame.draw.ellipse(surface, cuerpo_color, cuerpo)
        pygame.draw.ellipse(surface, borde_color, cuerpo, 2)

        # Cuernos curvados superiores
        pygame.draw.polygon(surface, (255, 90, 0), [(cx - 12, cy - 10), (cx - 19, cy - 22), (cx - 5, cy - 13)])
        pygame.draw.polygon(surface, (255, 90, 0), [(cx + 12, cy - 10), (cx + 19, cy - 22), (cx + 5, cy - 13)])

        # 4 ojos brillantes asimétricos
        ojos = [(cx - 8, cy - 4, 4), (cx + 8, cy - 4, 4), (cx - 3, cy - 9, 2), (cx + 3, cy - 9, 2)]
        for ox, oy, r in ojos:
            pygame.draw.circle(surface, ojo_color, (ox, oy), r)
            pygame.draw.circle(surface, (20, 0, 20), (ox, oy), max(1, r - 2))

        # Fauces con colmillos
        pygame.draw.arc(surface, (255, 255, 255), (cx - 10, cy + 1, 20, 10), math.pi, 2 * math.pi, 2)
        for fx in (-7, -2, 3, 8):
            pygame.draw.line(surface, (255, 255, 255), (cx + fx, cy + 5), (cx + fx, cy + 10), 2)

    elif tipo == 1:
        # ESPECIE 2: Depredador Tóxico (Verde ácido, púrpura profundo y mandíbulas)
        cuerpo_color = (50, 235, 90)
        segundo_color = (140, 35, 220)
        ojo_color = (255, 30, 50)

        # Tentáculos inferiores ondulantes
        for idx, tx in enumerate(range(-14, 15, 7)):
            desp = math.sin(frame * 0.25 + idx) * 4
            pygame.draw.line(
                surface,
                segundo_color,
                (cx + tx, cy + 8),
                (cx + tx + desp, cy + 20),
                3,
            )

        # Cabeza hexagonal monstruosa
        puntos = [
            (cx, cy - 18),
            (cx + 18, cy - 8),
            (cx + 15, cy + 9),
            (cx - 15, cy + 9),
            (cx - 18, cy - 8),
        ]
        pygame.draw.polygon(surface, cuerpo_color, puntos)
        pygame.draw.polygon(surface, segundo_color, puntos, 2)

        # Tres ojos rojos penetrantes
        pygame.draw.circle(surface, ojo_color, (cx - 8, cy - 3), 4)
        pygame.draw.circle(surface, ojo_color, (cx + 8, cy - 3), 4)
        pygame.draw.circle(surface, (255, 220, 0), (cx, cy - 9), 3)
        pygame.draw.circle(surface, (0, 0, 0), (cx - 8, cy - 3), 2)
        pygame.draw.circle(surface, (0, 0, 0), (cx + 8, cy - 3), 2)

        # Mandíbulas laterales tipo insecto
        apertura = int(abs(pulso))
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
        # ESPECIE 3: Leviatán Solar (Naranja lava, amarillo neón y ojo cíclope gigante)
        cuerpo_color = (255, 95, 15)
        corona_color = (255, 220, 30)

        # Espinas radiales pulsantes
        for ang_deg in range(0, 360, 45):
            rad = math.radians(ang_deg + frame * 2)
            r_in = 13
            r_out = 21 + pulso
            p_in = (cx + math.cos(rad) * r_in, cy + math.sin(rad) * r_in)
            p_out = (cx + math.cos(rad) * r_out, cy + math.sin(rad) * r_out)
            pygame.draw.line(surface, corona_color, p_in, p_out, 3)

        pygame.draw.circle(surface, cuerpo_color, (cx, cy), 15)
        pygame.draw.circle(surface, (120, 0, 40), (cx, cy), 15, 2)

        # Gran ojo cíclope con pupila reptiliana
        pygame.draw.circle(surface, (255, 255, 255), (cx, cy - 2), 8)
        pygame.draw.ellipse(surface, (210, 0, 0), (cx - 3, cy - 8, 6, 12))
        pygame.draw.ellipse(surface, (0, 0, 0), (cx - 1, cy - 7, 2, 10))

        # Boca dentada inferior
        pygame.draw.rect(surface, (40, 0, 15), (cx - 9, cy + 7, 18, 5))
        for dx in range(-7, 8, 4):
            pygame.draw.line(surface, (255, 255, 255), (cx + dx, cy + 7), (cx + dx, cy + 11), 1)


def dibujar_nave_jugador(surface: pygame.Surface, rect: pygame.Rect):
    """Dibuja la nave espacial del jugador con detalles neón."""
    cx, cy = rect.centerx, rect.centery
    # Propulsores
    pygame.draw.polygon(surface, (255, 140, 0), [(cx - 12, rect.bottom), (cx - 6, rect.bottom + 10), (cx - 2, rect.bottom)])
    pygame.draw.polygon(surface, (255, 140, 0), [(cx + 12, rect.bottom), (cx + 6, rect.bottom + 10), (cx + 2, rect.bottom)])

    # Fuselaje principal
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
    # Cabina
    pygame.draw.ellipse(surface, (15, 35, 70), (cx - 6, cy - 6, 12, 16))


class Particula:
    def __init__(self, x: float, y: float, color: tuple):
        self.x = x
        self.y = y
        ang = random.uniform(0, 2 * math.pi)
        vel = random.uniform(1.5, 5.5)
        self.vx = math.cos(ang) * vel
        self.vy = math.sin(ang) * vel
        self.vida = random.randint(18, 35)
        self.color = color

    def update(self):
        self.x += self.vx
        self.y += self.vy
        self.vida -= 1

    def draw(self, surface: pygame.Surface):
        if self.vida > 0:
            pygame.draw.circle(surface, self.color, (int(self.x), int(self.y)), max(1, self.vida // 9))


def main():
    pygame.mixer.pre_init(SAMPLE_RATE, -16, 2, 512)
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Space Invaders: Abismo Cósmico")
    clock = pygame.time.Clock()

    fuente_hud = pygame.font.SysFont("arial", 22, bold=True)
    fuente_grande = pygame.font.SysFont("arial", 46, bold=True)
    fuente_media = pygame.font.SysFont("arial", 24)

    # Audio sintetizado
    musica = crear_pista_musical()
    sfx = crear_efectos_sonido()
    musica.play(loops=-1)
    musica_activa = True

    # Fondo estrellado colorido
    estrellas = [
        [
            random.randint(0, WIDTH),
            random.randint(0, HEIGHT),
            random.uniform(0.4, 2.2),
            random.choice([(255, 255, 255), (140, 220, 255), (255, 180, 240), (255, 240, 160)]),
        ]
        for _ in range(95)
    ]

    def crear_oleada(nivel: int):
        enemigos = []
        filas = min(6, 4 + (nivel - 1) // 2)
        columnas = 10
        for f in range(filas):
            tipo = f % 3
            for c in range(columnas):
                x = 110 + c * 70
                y = 85 + f * 56
                enemigos.append({"rect": pygame.Rect(x, y, 44, 38), "tipo": tipo})
        return enemigos

    def reiniciar_juego():
        return {
            "jugador": pygame.Rect(WIDTH // 2 - 26, HEIGHT - 68, 52, 34),
            "balas_jugador": [],
            "balas_enemigas": [],
            "enemigos": crear_oleada(1),
            "dir_enemigos": 1,
            "vel_enemigos": 1.6,
            "puntaje": 0,
            "vidas": 3,
            "nivel": 1,
            "cooldown_disparo": 0,
            "particulas": [],
            "game_over": False,
        }

    estado = reiniciar_juego()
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
                        musica.play(loops=-1)
                    else:
                        musica.stop()
                elif event.key == pygame.K_r and estado["game_over"]:
                    estado = reiniciar_juego()

        keys = pygame.key.get_pressed()

        # Actualizar estrellas
        for est in estrellas:
            est[1] += est[2]
            if est[1] > HEIGHT:
                est[1] = 0
                est[0] = random.randint(0, WIDTH)

        if not estado["game_over"]:
            # Movimiento jugador
            vel_jugador = 6.5
            if (keys[pygame.K_LEFT] or keys[pygame.K_a]) and estado["jugador"].left > 20:
                estado["jugador"].x -= vel_jugador
            if (keys[pygame.K_RIGHT] or keys[pygame.K_d]) and estado["jugador"].right < WIDTH - 20:
                estado["jugador"].x += vel_jugador

            # Disparo jugador
            if estado["cooldown_disparo"] > 0:
                estado["cooldown_disparo"] -= 1
            if keys[pygame.K_SPACE] and estado["cooldown_disparo"] == 0:
                bala = pygame.Rect(estado["jugador"].centerx - 3, estado["jugador"].top - 12, 6, 16)
                estado["balas_jugador"].append(bala)
                estado["cooldown_disparo"] = 14
                sfx["laser"].play()

            # Actualizar balas del jugador
            for b in estado["balas_jugador"][:]:
                b.y -= 10
                if b.bottom < 0:
                    estado["balas_jugador"].remove(b)

            # Movimiento de la horda alienígena
            tocar_borde = False
            for en in estado["enemigos"]:
                en["rect"].x += estado["dir_enemigos"] * estado["vel_enemigos"]
                if en["rect"].right >= WIDTH - 24 or en["rect"].left <= 24:
                    tocar_borde = True

            if tocar_borde:
                estado["dir_enemigos"] *= -1
                for en in estado["enemigos"]:
                    en["rect"].y += 22
                    if en["rect"].bottom >= estado["jugador"].top:
                        estado["game_over"] = True

            # Disparos enemigos aleatorios
            prob_disparo = min(0.045, 0.015 + estado["nivel"] * 0.004)
            if estado["enemigos"] and random.random() < prob_disparo:
                tirador = random.choice(estado["enemigos"])
                bala_en = pygame.Rect(tirador["rect"].centerx - 3, tirador["rect"].bottom, 6, 15)
                estado["balas_enemigas"].append(bala_en)

            for be in estado["balas_enemigas"][:]:
                be.y += 5.2 + estado["nivel"] * 0.35
                if be.top > HEIGHT:
                    estado["balas_enemigas"].remove(be)
                elif be.colliderect(estado["jugador"]):
                    estado["balas_enemigas"].remove(be)
                    estado["vidas"] -= 1
                    sfx["hit"].play()
                    for _ in range(22):
                        estado["particulas"].append(
                            Particula(estado["jugador"].centerx, estado["jugador"].centery, (0, 230, 255))
                        )
                    if estado["vidas"] <= 0:
                        estado["game_over"] = True

            # Colisiones balas jugador vs alienígenas
            colores_explosion = [(255, 40, 150), (60, 255, 110), (255, 140, 20)]
            for b in estado["balas_jugador"][:]:
                for en in estado["enemigos"][:]:
                    if b.colliderect(en["rect"]):
                        if b in estado["balas_jugador"]:
                            estado["balas_jugador"].remove(b)
                        estado["enemigos"].remove(en)
                        estado["puntaje"] += (3 - en["tipo"]) * 50
                        sfx["explosion"].play()
                        col_exp = colores_explosion[en["tipo"]]
                        for _ in range(18):
                            estado["particulas"].append(
                                Particula(en["rect"].centerx, en["rect"].centery, col_exp)
                            )
                        break

            # Siguiente nivel
            if not estado["enemigos"]:
                estado["nivel"] += 1
                estado["vel_enemigos"] += 0.35
                estado["enemigos"] = crear_oleada(estado["nivel"])

        # Actualizar partículas
        for p in estado["particulas"][:]:
            p.update()
            if p.vida <= 0:
                estado["particulas"].remove(p)

        # ==================== DIBUJO ====================
        screen.fill((10, 8, 26))

        # Nebulosa sutil de fondo
        pygame.draw.circle(screen, (28, 14, 58), (220, 180), 190)
        pygame.draw.circle(screen, (14, 34, 62), (710, 420), 220)

        for x, y, r, col in estrellas:
            pygame.draw.circle(screen, col, (int(x), int(y)), int(r))

        # Dibujar alienígenas
        for en in estado["enemigos"]:
            dibujar_alienigena_aterrador(screen, en["rect"], en["tipo"], frame)

        # Dibujar jugador
        if not estado["game_over"]:
            dibujar_nave_jugador(screen, estado["jugador"])

        # Dibujar disparos
        for b in estado["balas_jugador"]:
            pygame.draw.rect(screen, (0, 255, 220), b, border_radius=3)
        for be in estado["balas_enemigas"]:
            pygame.draw.rect(screen, (255, 65, 90), be, border_radius=3)

        # Dibujar partículas
        for p in estado["particulas"]:
            p.draw(screen)

        # HUD Superior
        hud_puntaje = fuente_hud.render(f"PUNTAJE: {estado['puntaje']}", True, (255, 255, 255))
        hud_nivel = fuente_hud.render(f"OLEADA: {estado['nivel']}", True, (0, 240, 255))
        hud_vidas = fuente_hud.render(f"VIDAS: {'♥ ' * max(0, estado['vidas'])}", True, (255, 70, 130))
        hud_audio = fuente_media.render("[M] Música: ON" if musica_activa else "[M] Música: OFF", True, (180, 190, 210))

        screen.blit(hud_puntaje, (22, 16))
        screen.blit(hud_nivel, (260, 16))
        screen.blit(hud_vidas, (450, 16))
        screen.blit(hud_audio, (WIDTH - 210, 16))

        if estado["game_over"]:
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((5, 0, 15, 185))
            screen.blit(overlay, (0, 0))

            txt_go = fuente_grande.render("INVASIÓN COMPLETADA — GAME OVER", True, (255, 50, 110))
            txt_pts = fuente_media.render(f"Puntaje final: {estado['puntaje']} puntos (Oleada {estado['nivel']})", True, (255, 255, 255))
            txt_re = fuente_media.render("Presiona [R] para volver a defender la galaxia", True, (0, 245, 255))

            screen.blit(txt_go, txt_go.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 45)))
            screen.blit(txt_pts, txt_pts.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 12)))
            screen.blit(txt_re, txt_re.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 56)))

        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()
