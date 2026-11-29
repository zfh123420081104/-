# -*- coding: utf-8 -*-
"""格斗之王：分段普攻、命中反馈、完美格挡与可调音量。"""
import os
import sys
import math
import random
import array
import pygame

os.chdir(os.path.dirname(os.path.abspath(__file__)))
pygame.init()
try:
    pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
except pygame.error:
    pass

FULLSCREEN = os.environ.get("GAME_WINDOWED", "0") != "1"
screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN) if FULLSCREEN else pygame.display.set_mode((1280, 720))
WIDTH, HEIGHT = screen.get_size()
pygame.display.set_caption("格斗之王")
clock = pygame.time.Clock()
FPS = 60
GROUND_Y = HEIGHT - 90
WHITE, BLACK = (255,255,255), (10,10,14)
GOLD, RED, CYAN, PURPLE = (255,215,90), (220,45,50), (50,220,255), (170,80,240)

# 音效不依赖额外音频文件或 numpy；暂停菜单的两个滑块分别控制音乐和音效。
BG_VOLUME, SFX_VOLUME = 0.35, 0.65
SOUNDS = {}
def make_tone(freq, duration, volume=0.4, noise=0.0):
    if not pygame.mixer.get_init(): return None
    rate = 22050
    samples = array.array('h')
    for i in range(int(rate * duration)):
        t = i / rate
        env = max(0.0, 1.0 - t / duration) ** 2
        wave = math.sin(2 * math.pi * (freq * t - 100 * t * t))
        if noise:
            wave = wave * (1-noise) + random.uniform(-1, 1) * noise
        samples.append(int(max(-1, min(1, wave * env * volume)) * 32767))
    try: return pygame.mixer.Sound(buffer=samples.tobytes())
    except pygame.error: return None
for _name, _freq, _dur, _noise in (("slash",700,.12,.15),("hit",150,.16,.55),("parry",950,.22,.1),("skill",400,.32,.25),("jump",300,.12,0)):
    SOUNDS[_name] = make_tone(_freq, _dur, noise=_noise)
def play_sfx(name):
    snd = SOUNDS.get(name)
    if snd:
        try: snd.set_volume(SFX_VOLUME); snd.play()
        except pygame.error: pass

# 背景自动收集根目录和 assets 下的大图，定时轮换；新增 bg2.png 等图片即可加入轮播。
def collect_backgrounds():
    found = []
    for folder in (".", "assets"):
        if not os.path.isdir(folder): continue
        for fn in sorted(os.listdir(folder)):
            path = os.path.join(folder, fn)
            if not os.path.isfile(path) or os.path.splitext(fn)[1].lower() not in (".png", ".jpg", ".jpeg", ".bmp", ".webp"):
                continue
            if any(k in fn.lower() for k in ("sprite", "sheet", "attack", "idle", "walk", "hurt", "death", "jump")):
                continue
            try:
                img = pygame.image.load(path)
                if img.get_width() >= 400 and img.get_height() >= 220:
                    found.append(pygame.transform.smoothscale(img.convert(), (WIDTH, HEIGHT)))
            except (pygame.error, OSError): pass
    return found
BACKGROUNDS = collect_backgrounds()
BG_INDEX, BG_TIMER = 0, 0

def font(size):
    for path in ("C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/simhei.ttf"):
        if os.path.exists(path):
            try: return pygame.font.Font(path, size)
            except pygame.error: pass
    return pygame.font.SysFont(None, size)
F_SMALL, F_MED, F_BIG = font(22), font(32), font(66)
def text(surface, value, pos, color=WHITE, f=F_SMALL, center=False):
    img = f.render(str(value), True, color)
    rect = img.get_rect(center=pos) if center else img.get_rect(topleft=pos)
    surface.blit(img, rect)
    return rect

# 优先读取仓库里的分帧目录；大包跳跃帧路径采用 skins/dabao_src/jump。
def load_frames(paths):
    for folder in paths:
        if not os.path.isdir(folder): continue
        names = sorted((n for n in os.listdir(folder) if n.lower().endswith((".png", ".jpg", ".jpeg"))),
                       key=lambda n: (int(''.join(c for c in n if c.isdigit()) or 0), n))
        frames = []
        for name in names:
            try:
                image = pygame.image.load(os.path.join(folder, name)).convert_alpha()
                frames.append(image)
            except (pygame.error, OSError): pass
        if frames: return frames
    return []
ANIMS = {
    "雨之奚流": {"idle":load_frames(("idle",)), "walk":load_frames(("run",)), "attack":load_frames(("attack_light",)),
               "jump":load_frames(("jump_attack", "jump")), "hurt":load_frames(("hurt",)), "skill":load_frames(("attack_heavy",))},
    "大包": {"idle":load_frames(("skins/dabao_src/idle",)), "walk":load_frames(("run",)),
           "attack":load_frames(("skins/dabao_src/attack_light", "attack_light")),
           "jump":load_frames(("skins/dabao_src/jump", "jump_attack", "jump")),
           "hurt":load_frames(("skins/dabao_src/hurt", "hurt")),
           "skill":load_frames(("skins/dabao_src/attack_heavy", "attack_heavy"))}
}

PARTICLES, SLASHES = [], []
shake = 0
hitstop = 0
class Fighter:
    def __init__(self, x, name, ai=False):
        self.x, self.y, self.w, self.h = x, GROUND_Y-220, 100, 220
        self.name, self.ai = name, ai
        self.color = (170,110,60) if name == "大包" else (65,115,235)
        self.hp, self.rage = 300, 0
        self.vx, self.vy, self.facing = 0, 0, 1
        self.grounded, self.air_jumps = True, 0
        self.attack_stage, self.attack_timer, self.attack_buffer = 0, 0, False
        self.attack_cd, self.combo_window, self.hit_done = 0, 0, False
        self.stun, self.flash, self.block_frames = 0, 0, 999
        self.blocking = False
        self.skill_cd, self.parry_skill_ready = 0, False
        self.anim_time, self.skill_timer = 0, 0
        self.jump_anim_time = 0
    def start_attack(self, stage=1):
        self.attack_stage = stage
        self.attack_timer = (24, 27, 34)[stage-1]
        self.attack_cd = 12
        self.combo_window = (17, 16, 0)[stage-1]
        self.attack_buffer = False
        self.hit_done = False
        self.anim_time = 0
        play_sfx("slash")
        if self.name == "雨之奚流":
            SLASHES.append({"x":self.x+50, "y":self.y+100, "dir":self.facing, "life":12, "black":True})
    def request_attack(self):
        # 每次 K 只启动一段；攻击后摇窗口内再次按 K 才接下一段。
        if self.attack_stage:
            if self.combo_window > 0 and self.attack_stage < 3: self.attack_buffer = True
        elif self.attack_cd <= 0 and self.stun <= 0:
            self.start_attack(1)
    def jump(self):
        if self.grounded:
            self.vy, self.grounded, self.air_jumps = -19, False, 0
            self.jump_anim_time = 0
            play_sfx("jump")
        elif self.air_jumps < 2:
            self.vy, self.air_jumps = -16, self.air_jumps + 1
            self.jump_anim_time = 0
    def attack_box(self):
        reach = 95 + self.attack_stage * 20
        return pygame.Rect(int(self.x + (self.w if self.facing > 0 else -reach)), int(self.y+45), reach, 120)
    def update(self, enemy, keys=None):
        self.anim_time += 1
        if self.attack_cd: self.attack_cd -= 1
        if self.skill_cd: self.skill_cd -= 1
        if self.combo_window: self.combo_window -= 1
        if self.flash: self.flash -= 1
        if self.stun:
            self.stun -= 1
            self.vx *= .78
        else:
            self.facing = 1 if enemy.x > self.x else -1
            if self.ai:
                dx = enemy.x-self.x
                self.vx = 0 if abs(dx)<125 or self.attack_stage else (4 if dx>0 else -4)
                if abs(dx)<160 and not self.attack_stage and self.attack_cd<=0 and random.random()<.05: self.start_attack(1)
            elif keys:
                self.vx = (-6 if keys[pygame.K_a] else 6 if keys[pygame.K_d] else 0) if not self.attack_stage else 0
        if self.attack_stage:
            self.attack_timer -= 1
            elapsed = (24,27,34)[self.attack_stage-1] - self.attack_timer
            active = (5 <= elapsed <= 12) if self.attack_stage < 3 else (8 <= elapsed <= 19)
            if active and not self.hit_done and self.attack_box().colliderect(enemy.rect()):
                self.hit_done = True
                damage = (8, 12, 19)[self.attack_stage-1]
                hit(enemy, self, damage, self.attack_stage == 3)
            if self.attack_timer <= 0:
                old = self.attack_stage
                self.attack_stage = 0
                if self.attack_buffer and old < 3: self.start_attack(old+1)
                elif old < 3: self.combo_window = 0
        self.x += self.vx
        if not self.grounded:
            self.vy += .8
            self.y += self.vy
            if self.y >= GROUND_Y-self.h:
                self.y, self.vy, self.grounded, self.air_jumps = GROUND_Y-self.h, 0, True, 0
        self.x = max(0, min(WIDTH-self.w, self.x))
    def rect(self): return pygame.Rect(int(self.x), int(self.y), self.w, self.h)
    def draw(self, surface):
        frames = ANIMS[self.name]
        action = "hurt" if self.stun else "attack" if self.attack_stage else "jump" if not self.grounded else "walk" if abs(self.vx)>1 else "idle"
        seq = frames.get(action) or frames.get("idle") or []
        if seq:
            if action == "attack": idx = min(len(seq)-1, (3-self.attack_stage)*max(1,len(seq)//3)+self.anim_time//3 % max(1,len(seq)//3))
            elif action == "jump": idx = min(len(seq)-1, self.jump_anim_time//5); self.jump_anim_time += 1
            else: idx = (self.anim_time//7) % len(seq)
            img = pygame.transform.smoothscale(seq[idx], (self.w+45,self.h+25))
            if self.facing < 0: img = pygame.transform.flip(img, True, False)
            if self.flash:
                mask = pygame.mask.from_surface(img)
                overlay = mask.to_surface(setcolor=(255,255,255,220), unsetcolor=(0,0,0,0))
                img.blit(overlay,(0,0))
            surface.blit(img, (int(self.x-22), int(self.y-10)))
        else:
            # 无帧图时也提供可读的跳跃姿态，避免大包空中动画静止。
            body_y = self.y + (18 if not self.grounded else 0)
            pygame.draw.ellipse(surface, self.color, (self.x+15,body_y+45,70,100))
            pygame.draw.circle(surface, (245,205,160), (int(self.x+50),int(body_y+28)), 27)
            leg_y = body_y+140 if self.grounded else body_y+135
            pygame.draw.line(surface, BLACK, (self.x+35,leg_y),(self.x+25,body_y+205),12)
            pygame.draw.line(surface, BLACK, (self.x+65,leg_y),(self.x+78,body_y+195),12)
            if not self.grounded:
                pygame.draw.line(surface, self.color,(self.x+50,body_y+90),(self.x+50+self.facing*58,body_y+62),14)
        if self.attack_stage and self.name == "大包":
            cx, cy = int(self.x+50+self.facing*85), int(self.y+95)
            pygame.draw.circle(surface,(235,185,115),(cx,cy),19)
            pygame.draw.circle(surface,(120,70,35),(cx,cy),19,3)
        if self.blocking:
            pygame.draw.arc(surface,CYAN,(self.x-15,self.y+30,130,150),0,math.pi*2,5)


def burst(x,y,count=18,color=GOLD):
    for _ in range(count):
        a=random.random()*math.tau; speed=random.uniform(2,9)
        PARTICLES.append([x,y,math.cos(a)*speed,math.sin(a)*speed,random.randint(12,28),color])
def hit(target, attacker, damage, heavy=False):
    global shake, hitstop
    if target.blocking:
        if target.block_frames <= 8:
            attacker.stun=28; attacker.attack_stage=0; attacker.attack_timer=0
            target.parry_skill_ready = target.name == "雨之奚流"
            target.rage=min(100,target.rage+15)
            burst(target.x+50,target.y+100,26,CYAN); play_sfx("parry")
            shake=max(shake,12); hitstop=max(hitstop,5)
            return
        damage=max(1,int(damage*.2)); play_sfx("parry")
    target.hp=max(0,target.hp-damage); target.rage=min(100,target.rage+8)
    target.stun=18 if not heavy else 26; target.flash=9
    target.vx=attacker.facing*(12 if heavy else 7)
    if heavy: target.vy=-11; target.grounded=False
    burst(target.x+50,target.y+100,24,WHITE)
    play_sfx("hit"); shake=max(shake,16 if heavy else 9); hitstop=max(hitstop,4 if heavy else 3)

def use_j(fighter, enemy):
    global shake
    if fighter.name == "雨之奚流" and fighter.parry_skill_ready:
        fighter.parry_skill_ready=False
        fighter.skill_timer=20
        fighter.attack_stage=0
        fighter.vx= fighter.facing*15
        SLASHES.append({"x":fighter.x+50,"y":fighter.y+95,"dir":fighter.facing,"life":22,"black":True})
        burst(fighter.x+50+fighter.facing*85,fighter.y+100,32,CYAN)
        play_sfx("skill"); shake=max(shake,8)
        if abs((enemy.x+50)-(fighter.x+50))<250: hit(enemy,fighter,35,True)
        return True
    if fighter.skill_cd>0 or fighter.attack_stage: return False
    fighter.skill_cd=360; fighter.skill_timer=14
    play_sfx("skill")
    if fighter.name == "大包":
        SLASHES.append({"x":fighter.x+50,"y":fighter.y+110,"dir":fighter.facing,"life":32,"black":False,"explosion":True})
        if abs(enemy.x-fighter.x)<260: hit(enemy,fighter,32,True)
        burst(fighter.x+50+fighter.facing*110,fighter.y+115,35,(255,160,65))
    else:
        SLASHES.append({"x":fighter.x+50,"y":fighter.y+100,"dir":fighter.facing,"life":26,"black":True})
        if abs(enemy.x-fighter.x)<230: hit(enemy,fighter,28,True)
    return True

state="menu"
player=Fighter(220,"雨之奚流")
bot=Fighter(WIDTH-340,"大包",True)
paused_sel=0
match_time=60*FPS
running=True

def slider_rect(y): return pygame.Rect(WIDTH//2-180,y,360,24)
def draw_slider(y,label,value):
    r=slider_rect(y); text(screen,label,(r.x,y-32),WHITE,F_SMALL)
    pygame.draw.rect(screen,(70,70,80),r,border_radius=10)
    fill=r.copy(); fill.width=int(r.width*value); pygame.draw.rect(screen,CYAN,fill,border_radius=10)
    pygame.draw.circle(screen,WHITE,(r.x+int(r.width*value),r.centery),12)
    text(screen,"%d%%"%int(value*100),(r.right+16,y-8),WHITE,F_SMALL)

def adjust_slider(pos, which):
    global BG_VOLUME,SFX_VOLUME
    r=slider_rect(HEIGHT//2-12 if which=="bg" else HEIGHT//2+78)
    value=max(0,min(1,(pos[0]-r.x)/r.width))
    if which=="bg": BG_VOLUME=value
    else: SFX_VOLUME=value

while running:
    dt=clock.tick(FPS)
    if hitstop>0: hitstop-=1
    else:
        if state=="battle":
            keys=pygame.key.get_pressed()
            player.update(bot,keys); bot.update(player)
            if keys[pygame.K_o] and player.grounded and not player.attack_stage:
                if not player.blocking: player.block_frames=0
                player.blocking=True; player.block_frames+=1
            else: player.blocking=False; player.block_frames=999
            match_time=max(0,match_time-1)
            if match_time==0 or player.hp<=0 or bot.hp<=0: state="result"
        for p in PARTICLES[:]:
            p[0]+=p[2]; p[1]+=p[3]; p[2]*=.94; p[3]=p[3]*.94+.16; p[4]-=1
            if p[4]<=0: PARTICLES.remove(p)
        for s in SLASHES[:]:
            s["life"]-=1
            if s["life"]<=0: SLASHES.remove(s)
        BG_TIMER+=1
        if len(BACKGROUNDS)>1 and BG_TIMER>=FPS*14:
            BG_INDEX=(BG_INDEX+1)%len(BACKGROUNDS); BG_TIMER=0
    sx=random.randint(-shake,shake) if shake else 0
    sy=random.randint(-shake,shake) if shake else 0
    if shake: shake=max(0,shake-1)
    if BACKGROUNDS: screen.blit(BACKGROUNDS[BG_INDEX],(sx,sy))
    else:
        screen.fill((24,29,48)); pygame.draw.rect(screen,(72,63,54),(0,GROUND_Y+sy,WIDTH,HEIGHT-GROUND_Y))
    for event in pygame.event.get():
        if event.type==pygame.QUIT: running=False
        if event.type==pygame.KEYDOWN:
            if event.key==pygame.K_F11:
                FULLSCREEN=not FULLSCREEN
                screen=pygame.display.set_mode((0,0),pygame.FULLSCREEN) if FULLSCREEN else pygame.display.set_mode((1280,720))
                WIDTH,HEIGHT=screen.get_size(); GROUND_Y=HEIGHT-90; BACKGROUNDS=collect_backgrounds()
            if state=="menu" and event.key in (pygame.K_RETURN,pygame.K_SPACE): state="battle"
            elif state=="battle":
                if event.key==pygame.K_ESCAPE: state="pause"
                elif event.key==pygame.K_k: player.request_attack()
                elif event.key==pygame.K_SPACE: player.jump()
                elif event.key==pygame.K_j: use_j(player,bot)
                elif event.key==pygame.K_i and player.name=="大包":
                    player.vy=-24; player.grounded=False; player.skill_timer=12
                elif event.key==pygame.K_b and len(BACKGROUNDS)>1: BG_INDEX=(BG_INDEX+1)%len(BACKGROUNDS)
            elif state=="pause":
                if event.key in (pygame.K_ESCAPE,pygame.K_RETURN): state="battle"
                elif event.key in (pygame.K_LEFT,pygame.K_RIGHT):
                    if event.key==pygame.K_LEFT: BG_VOLUME=max(0,BG_VOLUME-.05); SFX_VOLUME=max(0,SFX_VOLUME-.05)
                    else: BG_VOLUME=min(1,BG_VOLUME+.05); SFX_VOLUME=min(1,SFX_VOLUME+.05)
            elif state=="result" and event.key in (pygame.K_RETURN,pygame.K_r):
                player=Fighter(220,"雨之奚流"); bot=Fighter(WIDTH-340,"大包",True); match_time=60*FPS; state="menu"
        if event.type==pygame.MOUSEBUTTONDOWN and state=="pause":
            if slider_rect(HEIGHT//2-12).inflate(0,36).collidepoint(event.pos): adjust_slider(event.pos,"bg")
            elif slider_rect(HEIGHT//2+78).inflate(0,36).collidepoint(event.pos): adjust_slider(event.pos,"sfx")
        if event.type==pygame.MOUSEMOTION and event.buttons[0] and state=="pause":
            if slider_rect(HEIGHT//2-12).inflate(0,36).collidepoint(event.pos): adjust_slider(event.pos,"bg")
            elif slider_rect(HEIGHT//2+78).inflate(0,36).collidepoint(event.pos): adjust_slider(event.pos,"sfx")
    if state in ("battle","pause","result"):
        player.draw(screen); bot.draw(screen)
        for s in SLASHES:
            x,y,d,life=s["x"],s["y"],s["dir"],s["life"]
            col=BLACK if s.get("black") else (255,150,55)
            pts=[(x,y),(x+d*(120+life*3),y-35),(x+d*(110+life*3),y-15),(x+d*8,y+12)]
            pygame.draw.polygon(screen,col,pts)
            pygame.draw.line(screen,WHITE if s.get("black") else GOLD,(x,y+3),(x+d*(95+life*2),y-20),3)
            if s.get("explosion"):
                pygame.draw.circle(screen,(255,110,35),(int(x+d*100),int(y)),max(4,life*2),3)
        for p in PARTICLES: pygame.draw.circle(screen,p[5],(int(p[0]),int(p[1])),max(1,min(5,p[4]//4)))
        for f,xx in ((player,30),(bot,WIDTH-330)):
            pygame.draw.rect(screen,(55,55,60),(xx,24,300,26)); pygame.draw.rect(screen,RED,(xx,24,int(300*f.hp/300),26))
            pygame.draw.rect(screen,(45,45,60),(xx,54,300,13)); pygame.draw.rect(screen,PURPLE,(xx,54,int(300*f.rage/100),13))
        text(screen,"K 分段普攻（攻击中再按接下一段）  空格跳跃  O 格挡  J 技能  B 换背景",(30,HEIGHT-40),WHITE,F_SMALL)
        text(screen,"雨之奚流 完美格挡后按 J 释放追击",(WIDTH//2,90),CYAN,F_SMALL,True)
    if state=="menu":
        text(screen,"格斗之王",(WIDTH//2,HEIGHT//3),GOLD,F_BIG,True)
        text(screen,"回车开始   K分段普攻 / 空格跳跃 / O格挡 / J技能",(WIDTH//2,HEIGHT//2),WHITE,F_MED,True)
        text(screen,"背景图片会自动轮换；战斗中按 B 手动切换",(WIDTH//2,HEIGHT//2+55),CYAN,F_SMALL,True)
    elif state=="pause":
        shade=pygame.Surface((WIDTH,HEIGHT),pygame.SRCALPHA); shade.fill((0,0,0,190)); screen.blit(shade,(0,0))
        text(screen,"游戏暂停",(WIDTH//2,HEIGHT//3-30),WHITE,F_BIG,True)
        text(screen,"按 ESC / 回车继续",(WIDTH//2,HEIGHT//3+40),WHITE,F_MED,True)
        draw_slider(HEIGHT//2-12,"背景音乐音量",BG_VOLUME)
        draw_slider(HEIGHT//2+78,"命中/技能音效",SFX_VOLUME)
    elif state=="result":
        text(screen,"战斗结束",(WIDTH//2,HEIGHT//2-40),GOLD,F_BIG,True)
        text(screen,"回车重新开始",(WIDTH//2,HEIGHT//2+35),WHITE,F_MED,True)
    pygame.display.flip()
    if os.environ.get("GAME_MAX_FRAMES") and pygame.time.get_ticks()>int(os.environ["GAME_MAX_FRAMES"])*1000//FPS: break
pygame.quit()
sys.exit()
