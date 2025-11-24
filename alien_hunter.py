import pygame, sys, random, os, math
from collections import deque

pygame.init()
# ---------------- CONFIG ----------------
SCREEN_WIDTH, SCREEN_HEIGHT = 900, 700
SCREEN = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
pygame.display.set_caption("Alien Hunter — Enhanced")

FPS = 60
clock = pygame.time.Clock()

# Gameplay
PLAYER_SPEED = 6
BULLET_SPEED = 12
BULLET_COOLDOWN = 220  # ms
ENEMY_BASE_SPEED = 2.0
WAVE_INCREASE_SPEED = 0.35
POWERUP_PROB = 0.02  # chance per enemy death to drop powerup

# Boss
WAVES_TO_BOSS = 3

# Colors
WHITE = (255,255,255)
BLACK = (0,0,0)
SKY = (10, 12, 30)
PLAYER_COLOR = (60, 200, 140)
ENEMY_COLOR = (200, 80, 120)
BULLET_COLOR = (255, 225, 60)
POWERUP_COLOR = (80,160,255)
EXPLOSION_COLOR = (255,140,40)

# Fonts
FONT = pygame.font.SysFont("consolas", 20)
BIGFONT = pygame.font.SysFont("consolas", 48)

# ---------------- ASSET PATHS (edit these if needed) ----------------
# background image included from conversation history (replace if you prefer)
BACKGROUND_IMG_PATH = "/mnt/data/2d0ca621-e457-463b-b9cd-56a9b4826b3c.png"

# optional sound files (put wav files at these paths or change to your paths)
SHOOT_SOUND_PATH = "/mnt/data/shoot.wav"
EXPLOSION_SOUND_PATH = "/mnt/data/explosion.wav"
POWERUP_SOUND_PATH = "/mnt/data/powerup.wav"
BOSS_SOUND_PATH = "/mnt/data/boss.wav"

# ---------------- Helpers for assets ----------------
def load_image(path):
    try:
        return pygame.image.load(path).convert()
    except Exception:
        return None

def load_sound(path):
    try:
        return pygame.mixer.Sound(path)
    except Exception:
        return None

bg_img = load_image(BACKGROUND_IMG_PATH)
shoot_sfx = load_sound(SHOOT_SOUND_PATH)
expl_sfx = load_sound(EXPLOSION_SOUND_PATH)
power_sfx = load_sound(POWERUP_SOUND_PATH)
boss_sfx = load_sound(BOSS_SOUND_PATH)

# ---------------- ENTITIES ----------------
class Player:
    def __init__(self):
        self.w, self.h = 52, 36
        self.x = SCREEN_WIDTH//2 - self.w//2
        self.y = SCREEN_HEIGHT - self.h - 18
        self.speed = PLAYER_SPEED
        self.rect = pygame.Rect(self.x, self.y, self.w, self.h)
        self.last_shot = 0
        self.lives = 3
        self.rapid_fire = False
        self.rapid_end_time = 0

    def update(self, dx, dy):
        self.x += dx * self.speed
        self.y += dy * self.speed
        self.x = max(0, min(self.x, SCREEN_WIDTH - self.w))
        self.y = max(40, min(self.y, SCREEN_HEIGHT - self.h - 10))
        self.rect.topleft = (self.x, self.y)
        # rapid fire timeout
        if self.rapid_fire and pygame.time.get_ticks() > self.rapid_end_time:
            self.rapid_fire = False

    def can_shoot(self):
        cd = BULLET_COOLDOWN // 2 if self.rapid_fire else BULLET_COOLDOWN
        return pygame.time.get_ticks() - self.last_shot >= cd

    def shoot(self):
        self.last_shot = pygame.time.get_ticks()
        if shoot_sfx: shoot_sfx.play()
        bx = self.x + self.w//2
        return Bullet(bx, self.y)

    def draw(self, surf):
        # body
        pygame.draw.polygon(surf, PLAYER_COLOR, [
            (self.x + self.w//2, self.y),
            (self.x, self.y + self.h),
            (self.x + self.w, self.y + self.h)
        ])
        # cockpit
        pygame.draw.circle(surf, (20,20,20), (self.x + self.w//2, self.y + 8), 6)

class Bullet:
    def __init__(self, x, y):
        self.x, self.y = x, y
        self.r = 4
        self.speed = BULLET_SPEED
        self.rect = pygame.Rect(self.x - self.r, self.y - self.r, self.r*2, self.r*2)

    def update(self):
        self.y -= self.speed
        self.rect.topleft = (self.x - self.r, self.y - self.r)

    def draw(self, surf):
        pygame.draw.circle(surf, BULLET_COLOR, (int(self.x), int(self.y)), self.r)

    def offscreen(self):
        return self.y < -10

class Enemy:
    def __init__(self, x, y, speed_x):
        self.w, self.h = 44, 28
        self.x, self.y = x, y
        self.speed_x = speed_x
        self.direction = 1
        self.rect = pygame.Rect(self.x, self.y, self.w, self.h)

    def update(self):
        self.x += self.speed_x * self.direction
        self.rect.topleft = (self.x, self.y)

    def drop_and_reverse(self):
        self.y += 20
        self.direction *= -1
        self.rect.topleft = (self.x, self.y)

    def draw(self, surf):
        pygame.draw.ellipse(surf, ENEMY_COLOR, (self.x, self.y, self.w, self.h))
        pygame.draw.rect(surf, BLACK, (self.x + self.w//2 - 8, self.y + 6, 16, 6))

class PowerUp:
    # types: 'life', 'rapid'
    def __init__(self, x, y, ptype):
        self.x, self.y = x, y
        self.ptype = ptype
        self.w = 22
        self.h = 22
        self.speed = 2
        self.rect = pygame.Rect(x, y, self.w, self.h)

    def update(self):
        self.y += self.speed
        self.rect.topleft = (self.x, self.y)

    def draw(self, surf):
        pygame.draw.rect(surf, POWERUP_COLOR, (self.x, self.y, self.w, self.h))
        txt = FONT.render('L' if self.ptype=='life' else 'R', True, BLACK)
        surf.blit(txt, (self.x+5, self.y+2))

class Boss:
    def __init__(self, x, y, hp):
        self.x, self.y = x, y
        self.w, self.h = 140, 80
        self.hp = hp
        self.speed = 2.2
        self.direction = 1
        self.rect = pygame.Rect(self.x, self.y, self.w, self.h)
        self.shoot_timer = 0

    def update(self):
        self.x += self.speed * self.direction
        if self.x < 10 or self.x + self.w > SCREEN_WIDTH-10:
            self.direction *= -1
        self.rect.topleft = (self.x, self.y)

    def draw(self, surf):
        pygame.draw.rect(surf, (180,40,40), (self.x, self.y, self.w, self.h))
        # health bar
        hp_w = int(self.w * (self.hp / 30))
        pygame.draw.rect(surf, (0,200,0), (self.x, self.y-8, hp_w, 6))

# Explosion (visual) manager
class Explosion:
    def __init__(self, x, y, max_r=30, duration=300):
        self.x, self.y = x, y
        self.max_r = max_r
        self.start = pygame.time.get_ticks()
        self.duration = duration

    def draw(self, surf):
        elapsed = pygame.time.get_ticks() - self.start
        t = min(1.0, elapsed / self.duration)
        r = int(self.max_r * t)
        if r > 0:
            alpha = max(40, 255 - int(255*t))
            s = pygame.Surface((r*2, r*2), pygame.SRCALPHA)
            pygame.draw.circle(s, (EXPLOSION_COLOR[0],EXPLOSION_COLOR[1],EXPLOSION_COLOR[2], alpha), (r,r), r)
            surf.blit(s, (self.x-r, self.y-r))

    def finished(self):
        return pygame.time.get_ticks() - self.start > self.duration

# ---------------- SPAWN / DRAW helpers ----------------
def spawn_enemies(rows, cols, speed_base):
    enemies = []
    total_w = (cols) * 60
    start_x = max(20, (SCREEN_WIDTH - total_w)//2)
    for r in range(rows):
        for c in range(cols):
            x = start_x + c*60
            y = 60 + r*50
            speed = speed_base + r*0.12
            enemies.append(Enemy(x, y, speed))
    return enemies

def draw_hud(surf, score, lives, wave, boss_active):
    surf.blit(FONT.render(f"Score: {score}", True, WHITE), (12, 8))
    surf.blit(FONT.render(f"Lives: {lives}", True, WHITE), (SCREEN_WIDTH-120, 8))
    surf.blit(FONT.render(f"Wave: {wave}", True, WHITE), (SCREEN_WIDTH//2 - 40, 8))
    if boss_active:
        surf.blit(FONT.render("BOSS ACTIVE!", True, (255,40,40)), (SCREEN_WIDTH//2 + 100, 8))

# ---------------- BACKGROUND SCROLL ----------------
class Background:
    def __init__(self, img):
        self.img = img
        if img:
            self.w = img.get_width()
            self.h = img.get_height()
            self.x1 = 0
            self.x2 = self.w
            self.speed = 0.6
        else:
            self.w = None

    def update(self):
        if not self.img: return
        self.x1 -= self.speed
        self.x2 -= self.speed
        if self.x1 <= -self.w:
            self.x1 = self.x2 + self.w
        if self.x2 <= -self.w:
            self.x2 = self.x1 + self.w

    def draw(self, surf):
        if not self.img:
            surf.fill(SKY)
            return
        surf.blit(self.img, (self.x1, 0))
        surf.blit(self.img, (self.x2, 0))

bg = Background(bg_img)

# ---------------- MAIN GAME ----------------
def main():
    # game state
    player = Player()
    bullets = []
    enemies = spawn_enemies(3, 6, ENEMY_BASE_SPEED)
    explosions = []
    powerups = []
    boss = None

    score = 0
    running = True
    paused = False
    move_timer = 0
    move_delay = 24
    wave = 1
    enemy_speed_base = ENEMY_BASE_SPEED
    boss_spawned = False

    while running:
        dt = clock.tick(FPS)
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                running = False
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_p:
                    paused = not paused
                if e.key == pygame.K_q:
                    running = False

        keys = pygame.key.get_pressed()
        if not paused:
            # update bg
            bg.update()

            # player movement
            dx = (keys[pygame.K_RIGHT] or keys[pygame.K_d]) - (keys[pygame.K_LEFT] or keys[pygame.K_a])
            dy = (keys[pygame.K_DOWN] or keys[pygame.K_s]) - (keys[pygame.K_UP] or keys[pygame.K_w])
            player.update(dx, dy)

            # shooting
            if (keys[pygame.K_SPACE] or keys[pygame.K_z]) and player.can_shoot():
                bullets.append(player.shoot())

            # bullets update
            for b in bullets[:]:
                b.update()
                if b.offscreen():
                    bullets.remove(b)

            # enemy group movement
            move_timer += 1
            if move_timer >= move_delay:
                move_timer = 0
                hit_edge = False
                for en in enemies:
                    en.update()
                    if en.x < 6 or en.x + en.w > SCREEN_WIDTH - 6:
                        hit_edge = True
                if hit_edge:
                    for en in enemies:
                        en.drop_and_reverse()

            # collisions bullets vs enemies
            for b in bullets[:]:
                if boss:
                    if b.rect.colliderect(boss.rect):
                        bullets.remove(b)
                        boss.hp -= 1
                        explosions.append(Explosion(b.x, b.y, max_r=20, duration=180))
                        if expl_sfx: expl_sfx.play()
                        if boss.hp <= 0:
                            # boss defeated
                            score += 200
                            boss = None
                            boss_spawned = False
                            wave = 1
                            enemy_speed_base = ENEMY_BASE_SPEED
                            enemies = spawn_enemies(3, 6, enemy_speed_base)
                        continue
                for en in enemies[:]:
                    if b.rect.colliderect(en.rect):
                        try: bullets.remove(b)
                        except: pass
                        try: enemies.remove(en)
                        except: pass
                        score += 10
                        explosions.append(Explosion(en.x + en.w//2, en.y + en.h//2))
                        if expl_sfx: expl_sfx.play()
                        # powerup drop chance
                        if random.random() < POWERUP_PROB:
                            ptype = random.choice(['life','rapid'])
                            powerups.append(PowerUp(en.x, en.y, ptype))
                            if power_sfx: power_sfx.play()
                        break

            # enemy vs player or bottom
            for en in enemies[:]:
                if en.rect.colliderect(player.rect) or en.y + en.h >= SCREEN_HEIGHT - 10:
                    try: enemies.remove(en)
                    except: pass
                    player.lives -= 1
                    explosions.append(Explosion(player.x + player.w//2, player.y + player.h//2, max_r=50))
                    if expl_sfx: expl_sfx.play()
                    if player.lives <= 0:
                        # game over screen
                        draw_hud(SCREEN, score, player.lives, wave, bool(boss))
                        pygame.display.flip()
                        game_over_loop(score)
                        return

            # powerups
            for pu in powerups[:]:
                pu.update()
                if pu.rect.colliderect(player.rect):
                    if pu.ptype == 'life':
                        player.lives += 1
                    else:
                        player.rapid_fire = True
                        player.rapid_end_time = pygame.time.get_ticks() + 8000  # 8 seconds
                    try: powerups.remove(pu)
                    except: pass

            # explosions cleanup
            for ex in explosions[:]:
                if ex.finished(): explosions.remove(ex)

            # if enemies cleared -> next wave or boss
            if not enemies and not boss:
                if wave >= WAVES_TO_BOSS and not boss_spawned:
                    boss = Boss(SCREEN_WIDTH//2 - 70, 60, hp=30 + wave*5)
                    boss_spawned = True
                    if boss_sfx: boss_sfx.play()
                else:
                    wave += 1
                    enemy_speed_base += WAVE_INCREASE_SPEED
                    enemies = spawn_enemies(3 + wave//2, min(8, 6 + wave//1), enemy_speed_base)

        # ----------- DRAW -----------
        bg.draw(SCREEN)
        # draw entities
        player.draw(SCREEN)
        for b in bullets: b.draw(SCREEN)
        for en in enemies: en.draw(SCREEN)
        for pu in powerups: pu.draw(SCREEN)
        if boss:
            boss.update()
            boss.draw(SCREEN)
        for ex in explosions: ex.draw(SCREEN)

        draw_hud(SCREEN, score, player.lives, wave, bool(boss))

        if paused:
            ptxt = BIGFONT.render("PAUSED", True, WHITE)
            SCREEN.blit(ptxt, (SCREEN_WIDTH//2 - ptxt.get_width()//2, SCREEN_HEIGHT//2 - 20))

        pygame.display.flip()

    pygame.quit()

# game over loop (wait for R or Q)
def game_over_loop(score):
    while True:
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                pygame.quit(); sys.exit()
            if ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_r:
                    main()
                    return
                if ev.key == pygame.K_q:
                    pygame.quit(); sys.exit()
        SCREEN.fill(BLACK)
        t1 = BIGFONT.render("GAME OVER", True, (255,60,60))
        t2 = FONT.render(f"Final Score: {score}", True, WHITE)
        t3 = FONT.render("Press R to Restart or Q to Quit", True, WHITE)
        SCREEN.blit(t1, (SCREEN_WIDTH//2 - t1.get_width()//2, 260))
        SCREEN.blit(t2, (SCREEN_WIDTH//2 - t2.get_width()//2, 340))
        SCREEN.blit(t3, (SCREEN_WIDTH//2 - t3.get_width()//2, 380))
        pygame.display.flip()
        clock.tick(10)

if __name__ == "__main__":
    main()
