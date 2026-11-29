# -*- coding: utf-8 -*-
# 格斗之王：初始界面 -> 人机训练(选难度) -> 3秒倒数 -> 60秒限时战斗
# 操作：A/D移动  空格连点3段跳  K普攻  J一技能  I二技能  L奥义
# 战斗中按 ESC/P 或点右上角暂停按钮暂停：可返回主菜单、调音量、退出游戏(需二次确认)；F11 切换全屏
import pygame
import os
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import sys
import random
import math
import re

pygame.init()

# ========== 窗口 ==========
FULLSCREEN = (os.environ.get("GAME_WINDOWED", "0") != "1")
if FULLSCREEN:
    screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
else:
    screen = pygame.display.set_mode((1280, 720))
WIDTH, HEIGHT = screen.get_size()
pygame.display.set_caption("格斗之王")
clock = pygame.time.Clock()
FPS = 60

_TEST_AUTO = os.environ.get("GAME_AUTO", "0") == "1"
_TEST_FRAMES = int(os.environ.get("GAME_MAX_FRAMES", "0"))

# ========== 颜色 ==========
WHITE = (255, 255, 255); BLACK = (0, 0, 0); GREY = (80, 80, 80)
RED = (210, 40, 40); BLUE = (40, 90, 255); YELLOW = (255, 210, 0)
ORANGE = (255, 140, 0); PURPLE = (180, 70, 220); CYAN = (0, 220, 255)
SILVER = (210, 220, 230); DARK_SILVER = (140, 150, 160)
BELT = (180, 110, 60); SHOULDER = (160, 170, 180); CHEST = (120, 130, 140)
SKIN = (255, 210, 170); CAPE = (90, 70, 140)
BG = (35, 38, 52); GROUND = (70, 62, 54); GOLD = (255, 215, 90); HOT_WHITE = (255, 250, 240)

RING_PLAYER = (20, 80, 255) # 深蓝色
RING_ENEMY = (220, 20, 20)  # 深红色

# ========== 常量 ==========
GRAVITY = 0.9
GROUND_Y = HEIGHT - 90
MAX_HP = 300
MAX_RAGE = 100
MAX_PARTICLE = 40
BAR_W = 440; BAR_H = 42; RAGE_H = 28; STA_H = 16; BAR_TOP = 48
PARRY_WINDOW = 8
BLOCK_DMG_REDUCTION = 0.15
BLOCK_COST = 13
MATCH_SECONDS = 60

CD_FULL = 8 * FPS
CD_SLAM = 10 * FPS
CD_ULT = 30 * FPS   # 奥义冷却降为 30 秒

NORMAL_ATTACK_RANGE = 150              
SKILL_RANGE = NORMAL_ATTACK_RANGE * 2  
SKILL_Z_RANGE = NORMAL_ATTACK_RANGE    
ATK_DUR   = {1: 24, 2: 30, 3: 40}   
ATK_CD    = {1: 34, 2: 44, 3: 56}
COMBO_WIN = {1: 40, 2: 46, 3: 0}
RAGE_GAIN_NORMAL = 9   
RAGE_GAIN_FROZEN = 8   
RAGE_GAIN_PARRY  = 8   
RAGE_GAIN_BLOCK  = 4   
SKILL_CORE = (0, 0, 0)     
SKILL_EDGE = (40, 40, 40)  

gshake = [0]

# ==================== 精灵图支持 ====================
SPRITE_DIR = "assets"
FRAME = 128
COLS = 8
ROWS = 8
ACTION_ROW = {"idle":0, "walk":1, "attack":2, "skill":3,
              "hurt":4, "death":5, "block":6, "jump":7}

IMG_EXTS = ('.png', '.jpg', '.jpeg', '.bmp', '.webp', '.tga')

FOLDER_TO_ROW = [
    ('idle',   ('idle', 'standing', 'stand', '站立')),
    ('walk',   ('run', 'walk', 'walking', '走路')),
    ('attack', ('charge', 'attack_light', 'light', 'attack', 'attack1', '普攻')),
    ('skill',  ('attack_heavy', 'heavy', 'skill', 'attack2', '技能')),
    ('hurt',   ('hurt', 'hit', 'damaged', '受击')),
    ('death',  ('death', 'die', 'dead', 'ko', '死亡')),
    ('block',  ('taunt', 'block', 'guard', 'parry', '格挡')),
    ('jump',   ('jump_attack', 'jump', 'leap', 'air', '跳跃')),
]

def _norm_name(s):
    n = str(s).strip().lower()
    while n.startswith('_') or n.startswith('-'):
        n = n[1:]
    while n.endswith('_') or n.endswith('-'):
        n = n[:-1]
    return n

def _folder_roots(prefer=None):
    here = os.path.dirname(os.path.abspath(__file__))
    cands = [os.path.join(here, 'assets'),
             os.path.join(here, 'assets', 'player_spritesheet'),
             os.path.join(here, 'assets', 'player'),
             os.path.join(here, 'assets', 'enemy_spritesheet'),
             os.path.join(here, 'assets', 'enemy'),
             os.path.join(here, 'player_spritesheet'),
             os.path.join(here, 'frames')]
    cands = [c for c in cands if os.path.isdir(c)]
    if prefer:
        key = str(prefer).lower()
        cands.sort(key=lambda p: 0 if key in os.path.basename(p).lower() else 1)
    return cands

def _frame_files(d):
    try:
        fs = [f for f in os.listdir(d)
              if os.path.splitext(f)[1].lower() in IMG_EXTS
              and os.path.isfile(os.path.join(d, f))]
    except Exception:
        return []

    def key(f):
        stem = os.path.splitext(f)[0]
        nums = re.findall(r'\d+', stem)
        return (0, int(nums[-1]), stem) if nums else (1, 0, stem)

    return [os.path.join(d, f) for f in sorted(fs, key=key)]

def _fit_frame(path, size=FRAME):
    img = None
    try:
        img = pygame.image.load(path).convert_alpha()
    except Exception:
        try:
            img = pygame.image.load(path)
        except Exception:
            return None
    w, h = img.get_size()
    if w <= 0 or h <= 0:
        return None
    sc = min(float(size) / w, float(size) / h)
    nw, nh = max(1, int(w * sc)), max(1, int(h * sc))
    if (nw, nh) != (w, h):
        try:
            img = pygame.transform.smoothscale(img, (nw, nh))
        except Exception:
            try:
                img = pygame.transform.scale(img, (nw, nh))
            except Exception:
                return None
    cell = pygame.Surface((size, size), pygame.SRCALPHA)
    cell.blit(img, ((size - nw) // 2, size - nh))
    return cell

def _pick_folders(prefer=None):
    best_root, best_map = None, {}
    for root in _folder_roots(prefer):
        subdirs = {}
        try:
            for nm in os.listdir(root):
                p = os.path.join(root, nm)
                if os.path.isdir(p):
                    subdirs.setdefault(_norm_name(nm), p)
        except Exception:
            continue
        chosen, used = {}, set()
        for action, aliases in FOLDER_TO_ROW:
            for a in aliases:
                p = subdirs.get(_norm_name(a))
                if p and p not in used:
                    chosen[action] = p
                    used.add(p)
                    break
        if len(chosen) > len(best_map):
            best_root, best_map = root, chosen
    return best_root, best_map

def build_sheet_from_folders(verbose=True, prefer=None):
    root, mapping = _pick_folders(prefer)
    if not mapping:
        return None
    rows_img, total = {}, 0
    for action in ('idle', 'walk', 'attack', 'skill', 'hurt', 'death', 'block', 'jump'):
        d = mapping.get(action)
        if not d:
            continue
        imgs = []
        for f in _frame_files(d):
            im = _fit_frame(f)
            if im is not None:
                imgs.append(im)
        if not imgs:
            continue
        if verbose:
            print('  读到 %-11s %2d 帧  <- %s' % (action, len(imgs), d))
        base = imgs[:]
        while len(imgs) < COLS:
            back = base[-2:0:-1] if len(base) > 2 else base[::-1]
            if not back:
                imgs.append(base[-1])
                break
            imgs.extend(back)
        rows_img[action] = imgs[:COLS]
        total += len(base)
    if total < 8:
        return None
    sheet = pygame.Surface((FRAME * COLS, FRAME * ROWS), pygame.SRCALPHA)
    for action, imgs in rows_img.items():
        r = ACTION_ROW.get(action, 0)
        for c, im in enumerate(imgs):
            sheet.blit(im, (c * FRAME, r * FRAME))
    return sheet

def _sheet_has_content(sheet):
    try:
        return pygame.mask.from_surface(sheet).count() > 3000
    except Exception:
        return True

def _draw_pose(surf, row, col, tint):
    cx = FRAME // 2
    feet = FRAME - 12
    dark = (26, 26, 34)
    skin = (250, 220, 185)
    blade = (235, 240, 245)
    body = tint
    leg_sway = 0.0
    sword_ang = -0.6
    sword_ext = 0.5
    lean = 0
    airborne = False
    lying = False
    if row == 1:
        leg_sway = 12 * math.sin(col * math.pi / 3)
        sword_ang = -0.25
    elif row == 2:
        p = col / 7.0
        sword_ang = -1.5 + 2.4 * p
    elif row == 3:
        p = col / 7.0
        sword_ang = -2.1 + 3.6 * p
        sword_ext = 0.6
    elif row == 4:
        lean = -8
        sword_ang = 0.1
    elif row == 5:
        lying = True
    elif row == 6:
        sword_ang = -1.5
        sword_ext = 0.5
    elif row == 7:
        airborne = True
        sword_ang = -1.0

    if lying:
        pygame.draw.rect(surf, body, (cx - 40, feet - 26, 80, 20), border_radius=6)
        pygame.draw.circle(surf, skin, (cx + 32, feet - 32), 12)
        pygame.draw.rect(surf, dark, (cx - 52, feet - 14, 40, 10), border_radius=5)
        return

    hip = feet - 40
    sh  = feet - 78
    bx  = cx + lean
    if airborne:
        pygame.draw.line(surf, dark, (bx - 10, hip), (bx - 22, feet - 18), 9)
        pygame.draw.line(surf, dark, (bx + 10, hip), (bx + 22, feet - 18), 9)
    else:
        pygame.draw.line(surf, dark, (bx - 10, hip), (bx - 10 - leg_sway, feet), 9)
        pygame.draw.line(surf, dark, (bx + 10, hip), (bx + 10 + leg_sway, feet), 9)
    pygame.draw.rect(surf, body, (bx - 16, sh, 32, hip - sh + 4), border_radius=7)
    pygame.draw.rect(surf, dark, (bx - 16, sh, 32, hip - sh + 4), 2, border_radius=7)
    pygame.draw.circle(surf, skin, (bx, sh - 11), 13)
    pygame.draw.circle(surf, dark, (bx, sh - 11), 13, 2)
    sx, sy = bx + 12, sh + 8
    L = 52 * sword_ext
    hxp = sx + math.cos(sword_ang) * 22
    hyp = sy + math.sin(sword_ang) * 22
    ex  = sx + math.cos(sword_ang) * (L + 18)
    ey  = sy + math.sin(sword_ang) * (L + 18)
    pygame.draw.line(surf, body, (sx, sy), (hxp, hyp), 7)
    pygame.draw.line(surf, blade, (hxp, hyp), (ex, ey), 4)
    pygame.draw.line(surf, body, (bx - 12, sh + 8), (bx - 24, sh + 30), 6)

def make_placeholder_sheet(path, tint):
    sheet = pygame.Surface((FRAME * COLS, FRAME * ROWS), pygame.SRCALPHA)
    for row in range(ROWS):
        for col in range(COLS):
            cell = pygame.Surface((FRAME, FRAME), pygame.SRCALPHA)
            _draw_pose(cell, row, col, tint)
            sheet.blit(cell, (col * FRAME, row * FRAME))
    d = os.path.dirname(path)
    if d and not os.path.isdir(d):
        os.makedirs(d, exist_ok=True)
    pygame.image.save(sheet, path)
    return path

class SpriteSheet:
    def __init__(self, path, tint, frame=FRAME):
        self.frame = frame
        self.rows = {}
        sheet = None
        if os.path.exists(path):
            try:
                loaded = pygame.image.load(path).convert_alpha()
                if _sheet_has_content(loaded):
                    sheet = loaded
            except Exception as e:
                print('精灵图读取失败:', path, e)
        if sheet is None:
            tag = 'enemy' if 'enemy' in os.path.basename(path).lower() else 'player'
            built = build_sheet_from_folders(prefer=tag)
            if built is not None:
                sheet = built
                try: pygame.image.save(built, path)
                except Exception: pass
        if sheet is None:
            try:
                make_placeholder_sheet(path, tint)
                sheet = pygame.image.load(path).convert_alpha()
            except Exception as e:
                print('占位图生成失败:', e)
                return

        try: sheet = sheet.convert_alpha()
        except Exception: pass
            
        for name, r in ACTION_ROW.items():
            frames = []
            for c in range(COLS):
                x, y = c * frame, r * frame
                if x + frame <= sheet.get_width() and y + frame <= sheet.get_height():
                    frames.append(sheet.subsurface(pygame.Rect(x, y, frame, frame)).copy())
            if frames: self.rows[name] = frames

    def ok(self):
        return bool(self.rows)

    def draw(self, surf, action, frame_idx, foot_cx, foot_bottom, facing_right,
             target_h, flash=0):
        frames = self.rows.get(action) or self.rows.get("idle")
        if not frames: return False
        img = frames[frame_idx % len(frames)]
        th = int(target_h)
        tw = int(th * img.get_width() / max(1, img.get_height()))
        img = pygame.transform.scale(img, (tw, th))
        if not facing_right:
            img = pygame.transform.flip(img, True, False)
        
        if flash > 0:
            img = img.copy()
            try:
                m = pygame.mask.from_surface(img)
                col = (255, 255, 255) if flash % 2 == 0 else (255, 70, 70)
                tint_s = m.to_surface(setcolor=(col[0], col[1], col[2], 255), unsetcolor=(0, 0, 0, 0))
                tint_s.set_alpha(int(110 * flash / 8))
                img.blit(tint_s, (0, 0))
            except Exception: pass
                
        surf.blit(img, img.get_rect(midbottom=(int(foot_cx), int(foot_bottom))))
        return True

def load_sheet(path, tint):
    try: return SpriteSheet(path, tint)
    except Exception as e:
        return None

PLAYER_SHEET = None
ENEMY_SHEET = None

# ==================== 背景图 / 音效 / 全局粒子 ====================
SPRITE_BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), SPRITE_DIR)
BG_IMAGE = None
def load_background():
    global BG_IMAGE
    search_dirs = [SPRITE_BASE, os.path.dirname(os.path.abspath(__file__))]
    fns = ("bg.png", "bg.jpg", "bg.jpeg", "bg.webp", "bg.bmp",
           "background.png", "background.jpg", "bg1.png", "back.png", "背景.png", "beijing.png")
    
    for d in search_dirs:
        for fn in fns:
            p = os.path.join(d, fn)
            if os.path.exists(p):
                try:
                    s = pygame.image.load(p).convert()
                    BG_IMAGE = pygame.transform.scale(s, (WIDTH, HEIGHT))
                    print("成功加载背景图:", p)
                    return BG_IMAGE
                except Exception as e:
                    print("背景图读取失败:", p, e)
                    
    _bg_kw = ("bg", "background", "beijing", "\u80cc\u666f", "scene", "\u5730\u56fe",
              "\u7ec8\u7ed3", "\u8c37", "valley", "wallpaper", "field", "\u98ce\u666f")
    _no_kw = ("sprite", "sheet", "enemy", "player", "attack", "idle", "walk", "run",
              "hurt", "death", "jump", "charge", "taunt", "heavy", "light", "skill", "slash")
    _target_ratio = (WIDTH / HEIGHT) if HEIGHT else 1.777
    _seen = set()
    _cand = []
    for d in search_dirs:
        try:
            _fs = os.listdir(d)
        except Exception:
            continue
        for f in _fs:
            fp = os.path.join(d, f)
            if not os.path.isfile(fp):
                continue
            if os.path.splitext(f)[1].lower() not in IMG_EXTS:
                continue
            rp = os.path.realpath(fp)
            if rp in _seen:
                continue
            _seen.add(rp)
            low = _norm_name(f)
            if any(k in low for k in _no_kw):
                continue
            is_bg_name = any(k in low for k in _bg_kw)
            try:
                _img = pygame.image.load(fp)
            except Exception:
                continue
            _w, _h = _img.get_size()
            if _w < 200 or _h < 120:
                continue
            _r = _w / max(1, _h)
            _cand.append((0 if is_bg_name else 1, abs(_r - _target_ratio), fp))
    if _cand:
        _cand.sort(key=lambda x: (x[0], x[1]))
        _fp = _cand[0][2]
        try:
            s = pygame.image.load(_fp).convert()
            BG_IMAGE = pygame.transform.scale(s, (WIDTH, HEIGHT))
            print("自动识别背景图:", _fp)
            return BG_IMAGE
        except Exception as e:
            print("背景图自动识别加载失败:", _fp, e)

    surf = pygame.Surface((WIDTH, HEIGHT))
    for yy in range(HEIGHT):
        t = yy / max(1, HEIGHT)
        pygame.draw.line(surf, (int(18+30*t), int(22+26*t), int(38+52*t)), (0, yy), (WIDTH, yy))
    pygame.draw.circle(surf, (245, 240, 215), (int(WIDTH*0.78), int(HEIGHT*0.22)), 72)
    BG_IMAGE = surf
    print("未找到背景图，使用默认夜空。请确保图片在代码同级目录或 assets 文件夹下。")
    return BG_IMAGE
load_background()

class Sfx:
    RATE = 22050
    def __init__(self):
        self.ok = False; self.snd = {}
        try:
            pygame.mixer.init(frequency=self.RATE, size=-16, channels=1, buffer=512); self.ok = True
        except Exception: return
        try: import numpy as np
        except Exception: self.ok = False; return
        def tone(freq, dur, vol=0.5, shape="sine", slide=0.0, noise=0.0):
            n = max(1, int(self.RATE * dur)); t = np.arange(n) / self.RATE
            f = freq + slide * t; ph = 2 * np.pi * np.cumsum(f) / self.RATE
            if shape == "square": w = np.sign(np.sin(ph))
            elif shape == "saw": w = 2 * ((ph / (2*np.pi)) % 1.0) - 1
            else: w = np.sin(ph)
            if noise: w = (1 - noise) * w + noise * (2*np.random.rand(n) - 1)
            env = np.exp(-3.0 * t / max(dur, 1e-6))
            return pygame.sndarray.make_sound((w * env * vol * 32767).astype(np.int16))
        self.snd["slash"] = tone(880, 0.12, 0.30, "saw", -600, 0.20)
        self.snd["hit"]   = tone(170, 0.15, 0.50, "square", -60, 0.50)
        self.snd["block"] = tone(520, 0.10, 0.40, "square", 220, 0.10)
        self.snd["jump"]  = tone(300, 0.14, 0.28, "sine", 520)
        self.snd["skill"] = tone(640, 0.28, 0.42, "saw", 380, 0.15)
        self.snd["ult"]   = tone(120, 0.55, 0.55, "square", -40, 0.35)
        self.snd["ko"]    = tone(230, 0.75, 0.60, "saw", -180, 0.25)
    def play(self, name, vol=None):
        if not self.ok: return
        s = self.snd.get(name)
        if s is not None:
            try:
                s.set_volume(SFX_VOLUME if vol is None else vol)
                s.play()
            except Exception: pass
SFX = Sfx()
BG_VOLUME = 0.35   
SFX_VOLUME = 0.60  

def set_volume(delta):
    global BG_VOLUME, SFX_VOLUME
    BG_VOLUME = min(1.0, max(0.0, BG_VOLUME + delta))
    SFX_VOLUME = min(1.0, max(0.0, SFX_VOLUME + delta))
    try: pygame.mixer.music.set_volume(BG_VOLUME)
    except Exception: pass

def load_bgm():
    if not SFX.ok: return
    for fn in ("bgm.ogg", "bgm.mp3", "bgm.wav", "music.ogg"):
        p = os.path.join(SPRITE_BASE, fn)
        if os.path.exists(p):
            try:
                pygame.mixer.music.load(p); pygame.mixer.music.set_volume(BG_VOLUME)
                pygame.mixer.music.play(-1); return
            except Exception: pass
load_bgm()

class AmbientFX:
    def __init__(self): self.parts = []
    def seed(self, n=48):
        self.parts = [{"x": random.uniform(0, WIDTH), "y": random.uniform(0, HEIGHT),
                       "vx": random.uniform(-0.25, 0.25), "vy": random.uniform(-0.5, -0.05),
                       "life": random.randint(200, 1200), "env": True,
                       "c": random.choice([(205,205,225),(180,170,150),(210,190,140)]),
                       "size": random.choice([1,2,2,3])} for _ in range(n)]
    def burst(self, x, y, n=18, colors=None):
        colors = colors or [GOLD, ORANGE, WHITE, HOT_WHITE]
        for _ in range(n):
            self.parts.append({"x": x, "y": y, "vx": random.uniform(-5.5, 5.5),
                               "vy": random.uniform(-7.5, 1), "life": random.randint(18, 42),
                               "env": False, "grav": True, "c": random.choice(colors),
                               "size": random.randint(2, 5)})
    def update(self):
        for p in self.parts[:]:
            p["x"] += p["vx"]; p["y"] += p["vy"]
            if p.get("grav"): p["vy"] += 0.25
            p["life"] -= 1
            if p["life"] <= 0:
                if p.get("env"):
                    p["x"] = random.uniform(0, WIDTH); p["y"] = HEIGHT + random.randint(0, 20)
                    p["vy"] = random.uniform(-0.5, -0.05); p["life"] = random.randint(200, 1200)
                else: self.parts.remove(p)
    def draw(self, surf):
        for p in self.parts:
            a = 70 if p.get("env") else max(0, min(255, int(255 * p["life"] / 40)))
            sz = p["size"]; c = p["c"]
            s = pygame.Surface((sz*2, sz*2), pygame.SRCALPHA)
            pygame.draw.circle(s, (c[0], c[1], c[2], a), (sz, sz), sz)
            surf.blit(s, (int(p["x"]) - sz, int(p["y"]) - sz))
FX = AmbientFX(); FX.seed()

# ========== AI 难度配置 ==========
DIFFICULTIES = {
    "简单": {"aggression":0.55,"block_chance":0.010,"retreat":0.010,"use_rage":False,"jump":0.006,"speed_mul":0.90,"color":(120,200,120)},
    "普通": {"aggression":1.0,"block_chance":0.030,"retreat":0.025,"use_rage":True,"jump":0.012,"speed_mul":1.0,"color":(255,200,90)},
    "困难": {"aggression":1.7,"block_chance":0.085,"retreat":0.05,"use_rage":True,"jump":0.02,"speed_mul":1.08,"color":(255,140,70)},
    "大师": {"aggression":2.5,"block_chance":0.16,"retreat":0.09,"use_rage":True,"jump":0.03,"speed_mul":1.16,"color":(235,80,120)},
}
DIFF_NAMES = list(DIFFICULTIES.keys())

# ========== 英雄 / 皮肤 ==========
SKINS = [
    {"name": "雨之奚流", "color": (60, 110, 240), "tag": "英雄1", "is_hero": True},
    {"name": "大包",     "color": (150, 100, 50), "tag": "英雄2", "is_hero": True},
]

DEFAULT_HERO = {"hp": MAX_HP, "speed": 8.0, "jump": -20, "dmg_mul": 1.0}
# 修改：大包数值降低 30%
HERO_STATS = {
    "雨之奚流": {"hp": 300, "speed": 8.0,  "jump": -20, "dmg_mul": 1.0},
    "大包": {"hp": 280, "speed": 8.0,  "jump": -20, "dmg_mul": 1.4}, # 400*0.7=280, 2.0*0.7=1.4
}

def apply_hero_stats(fighter, name, refill=True):
    if fighter is None: return
    fighter.name = name
    s = HERO_STATS.get(name, DEFAULT_HERO)
    fighter.max_hp = s.get("hp", MAX_HP)
    if refill:
        fighter.hp = fighter.max_hp
    else:
        fighter.hp = min(fighter.hp, fighter.max_hp)
    fighter.speed      = s.get("speed", 8.0)
    fighter.jump_power = s.get("jump", -20)
    fighter.dmg_mul    = s.get("dmg_mul", 1.0)
    
    if name == "大包":
        fighter.cd_full_max = 3 * FPS
        fighter.cd_slam_max = 4 * FPS
        fighter.cd_ult_max  = 0
        fighter.scale_factor = 1.0
    else:
        fighter.cd_full_max = CD_FULL
        fighter.cd_slam_max = CD_SLAM
        fighter.cd_ult_max  = CD_ULT
        fighter.scale_factor = 1.0

selected_skin = 0
SKIN_SHEETS = {}

def load_all_skins():
    global PLAYER_SHEET
    if PLAYER_SHEET is None:
        PLAYER_SHEET = load_sheet(os.path.join(SPRITE_DIR, "player_spritesheet.png"), BLUE)
    
    skins_dir = os.path.join(SPRITE_DIR, "skins")
    if not os.path.isdir(skins_dir):
        os.makedirs(skins_dir, exist_ok=True)
        
    SKIN_SHEETS["雨之奚流"] = PLAYER_SHEET 
    
    for sk in SKINS:
        name = sk["name"]
        p = os.path.join(skins_dir, name + ".png")
        if os.path.exists(p):
            SKIN_SHEETS[name] = load_sheet(p, sk["color"])
        else:
            SKIN_SHEETS[name] = PLAYER_SHEET

# ==================== 投射物 ====================
class FullSlash:
    def __init__(self, owner):
        self.owner = owner
        self.life = 44   
        self.dmg = int(round(24 * getattr(owner, "dmg_mul", 1.0)))
        self.facing = 1 if owner.facing_right else -1
        self.y = int(owner.y + owner.height * 0.40)
        self.t = 0
        self.hit = False
    def get_rect(self):
        return pygame.Rect(0, int(self.y - 50), WIDTH, 110)
    def update(self):
        self.t += 1
        self.life -= 1
    def draw(self, surf):
        prog = min(1.0, self.t / 14.0)
        fade = max(0.0, self.life / 44.0)
        h = int(64 * prog) + 10
        band = pygame.Surface((WIDTH, h + 50), pygame.SRCALPHA)
        a = int(205 * fade)
        pts = [(0, h // 2 + 25), (WIDTH, 0), (WIDTH, h), (0, h // 2 + 25 + 30)]
        pygame.draw.polygon(band, (SKILL_CORE[0], SKILL_CORE[1], SKILL_CORE[2], a), pts)
        e = int(180 * fade)
        pygame.draw.polygon(band, (SKILL_EDGE[0], SKILL_EDGE[1], SKILL_EDGE[2], e), pts, 3)
        pygame.draw.line(band, (SKILL_EDGE[0], SKILL_EDGE[1], SKILL_EDGE[2], int(220 * fade)),
                         (0, (h + 50) // 2), (WIDTH, (h + 50) // 2), 7)
        surf.blit(band, (0, int(self.y - (h + 50) // 2)))

class SlimeProjectile:
    def __init__(self, owner):
        self.owner = owner
        self.life = 60
        self.dmg = 21  # 30 * 0.7 = 21 (原基础伤害)
        self.dir = 1 if owner.facing_right else -1
        self.x = owner.x + owner.width // 2
        self.y = owner.y + owner.height // 2
        self.vx = 15 * self.dir
        self.vy = -2  # 弧度降低
        self.has_hit = False
        self.radius = 20
    def get_rect(self):
        return pygame.Rect(int(self.x - self.radius), int(self.y - self.radius), self.radius * 2, self.radius * 2)
    def update(self):
        self.x += self.vx
        self.y += self.vy
        self.vy += 0.2  # 弧度降低
        self.life -= 1
    def draw(self, surf):
        pygame.draw.circle(surf, (240, 240, 240), (int(self.x), int(self.y)), self.radius)
        pygame.draw.circle(surf, (200, 255, 200), (int(self.x), int(self.y)), self.radius, 3)
        pygame.draw.circle(surf, (220, 220, 220), (int(self.x - self.vx), int(self.y)), self.radius - 5)

class BreadProjectile:
    def __init__(self, owner):
        self.owner = owner
        self.life = 120
        self.dmg = 35  # 50 * 0.7 = 35 (原基础伤害)
        self.x = owner.x + owner.width // 2
        self.y = owner.y
        self.dir = 1 if owner.facing_right else -1
        self.vx = 10 * self.dir
        self.vy = -8  # 弧度降低
        self.has_hit = False
    def get_rect(self):
        return pygame.Rect(int(self.x - 30), int(self.y - 30), 60, 60)
    def update(self):
        self.x += self.vx
        self.y += self.vy
        self.vy += 0.4  # 弧度降低
        if self.y >= GROUND_Y - 30:
            self.y = GROUND_Y - 30
            self.life = 0
            FX.burst(self.x, self.y, 20, colors=[BLACK, (60, 50, 40), ORANGE])
            gshake[0] = max(gshake[0], 15)
    def draw(self, surf):
        pygame.draw.rect(surf, (30, 20, 10), (int(self.x) - 30, int(self.y) - 20, 60, 40), border_radius=10)
        pygame.draw.rect(surf, (10, 10, 10), (int(self.x) - 30, int(self.y) - 20, 60, 40), 3, border_radius=10)

def deal_damage(target, attacker, dmg, knock, stun, launch=False):
    if target.dead: return
    dmg = dmg * getattr(attacker, "dmg_mul", 1.0)
    dir_sign = 1 if attacker.x + attacker.width / 2 < target.x + target.width / 2 else -1
    if target.frozen_timer > 0:
        target.hp -= dmg
        target.hit_flash = 8; target.hit_anim = 12
        target.rage = min(target.max_rage, target.rage + RAGE_GAIN_FROZEN)
        target.create_sparks(target.x + target.width / 2, target.y + target.height / 2)
        return
    if target.is_blocking:
        if target.block_frames <= PARRY_WINDOW and target.block_stamina > 0:
            attacker.hit_stun = 26; attacker.attacking = False
            attacker.attack_timer = 0; attacker.has_hit = True
            attacker.vx = -dir_sign * 16
            target.rage = min(target.max_rage, target.rage + RAGE_GAIN_PARRY)
            target.block_stamina = min(target.max_stamina, target.block_stamina + 10)
            target.block_flash = 16
            target.add_shockwave(GOLD, 14, 90); target.add_pop("完美格挡!", GOLD)
            SFX.play("block")
            gshake[0] = max(gshake[0], 10); return
        target.hp -= dmg * BLOCK_DMG_REDUCTION
        target.block_stamina -= BLOCK_COST
        target.rage = min(target.max_rage, target.rage + RAGE_GAIN_BLOCK)
        target.block_flash = 10
        target.add_shockwave((150, 200, 255), 8, 55); target.add_pop("格挡", (150, 200, 255))
        SFX.play("block")
        if target.block_stamina <= 0:
            target.block_stamina = 0; target.is_blocking = False
            target.hit_stun = 48; target.add_pop("破防!", RED)
            target.add_shockwave(RED, 12, 100); gshake[0] = max(gshake[0], 16)
        return
    target.hp -= dmg
    target.hit_stun = stun; target.hit_anim = 12; target.hit_flash = 8
    target.rage = min(target.max_rage, target.rage + RAGE_GAIN_NORMAL)
    target.vx = knock * dir_sign
    if launch: target.vy = -14
    target.create_sparks(target.x + target.width / 2, target.y + target.height / 2)
    target.add_shockwave(HOT_WHITE, 10, 70)
    target.add_pop(str(int(round(dmg))), RED if dmg >= 15 else YELLOW)
    SFX.play("hit")
    gshake[0] = max(gshake[0], int(knock * 0.8) + 4)

# ==================== 角色核心类 ====================
class Fighter:
    def __init__(self, x, y, color, is_ai=False, difficulty=None):
        self.width = 150
        self.height = 262
        self.x = x; self.y = y
        self.color = color; self.is_ai = is_ai
        self.dmg_mul = 1.0  
        self.difficulty = difficulty or DIFFICULTIES["普通"]
        
        self.scale_factor = 1.0 

        self.vx = 0; self.vy = 0
        self.speed = 8.0
        self.jump_power = -20
        self.on_ground = True
        self.air_jumps = 0
        self.max_air_jumps = 2  
        self._prev_space = False

        self.hp = MAX_HP; self.max_hp = MAX_HP
        self.rage = 0; self.max_rage = MAX_RAGE

        self.attacking = False; self.attack_timer = 0; self.attack_cd = 0
        self.attack_anim_total = 16
        self.hit_stun = 0; self.facing_right = True; self.has_hit = False

        self.anim_time = 0; self.hit_anim = 0; self.hit_flash = 0; self.block_flash = 0
        self.slash = []; self.hit_sparks = []; self.shockwaves = []; self.dmg_pops = []

        self.is_blocking = False; self._was_blocking = False; self.block_frames = 999
        self.block_stamina = 60; self.max_stamina = 60
        self.combo_step = 0; self.combo_window = 0

        self.cd_full = 0; self.cd_full_max = CD_FULL
        self.cd_slam = 0; self.cd_slam_max = CD_SLAM
        self.cd_ult = 0;  self.cd_ult_max = CD_ULT
        self.slam_phase = 0; self.slam_timer = 0; self.slam_peak_y = 0
        self.grab_active = False; self.grab_target = None
        self.grab_timer = 0; self.grab_dur = 95
        
        self.frozen_timer = 0; self.sheet = None
        self.dead = False; self.death_timer = 0
        
        self.name = ""
        self.deer_charging = False; self.deer_charge_timer = 0
        self._extra_waves = []

    def add_shockwave(self, color, r0, maxr):
        self.shockwaves.append({"x": self.x + self.width / 2, "y": self.y + self.height / 2,
                                "r": r0, "maxr": maxr, "color": color, "life": 16})
    def add_pop(self, text, color):
        self.dmg_pops.append({"x": self.x + self.width / 2 + random.randint(-12, 12),
                              "y": self.y + 30, "text": text, "color": color, "life": 46})

    # ---- 技能实现 ----
    def do_fullslash(self, waves):
        if self.cd_full > 0 or self.attacking or self.grab_active or self.slam_phase or self.deer_charging: return False
        self.cd_full = self.cd_full_max
        self.attacking = True; self.attack_timer = 22; self.has_hit = True
        if self.name == "大包":
            waves.append(SlimeProjectile(self))
            self.add_pop("粘液弹!", (200, 255, 200))
            FX.burst(self.x + self.width // 2, self.y + self.height // 2, 8, colors=[(200, 255, 200), (240, 240, 240)])
        else:
            waves.append(FullSlash(self))
            self.add_pop("黑焰斩!", PURPLE)
            FX.burst(self.x + self.width // 2, self.y + self.height // 2, 12, colors=[PURPLE, (60, 20, 90), BLACK])
            self.spawn_slash(3)
            gshake[0] = max(gshake[0], 8)
        SFX.play("skill")
        return True

    def do_slam(self):
        if self.cd_slam > 0 or self.attacking or self.grab_active or self.slam_phase or self.deer_charging: return False
        self.cd_slam = self.cd_slam_max
        if self.name == "大包":
            self._extra_waves.append(BreadProjectile(self))
            self.attacking = True; self.attack_timer = 20; self.has_hit = True
            self.add_pop("硬面包弹!", (255, 200, 120))
        else:
            self.slam_phase = 1; self.slam_timer = 38
            self.on_ground = False; self.vy = -27
            self.slam_peak_y = self.y
            self.add_pop("跃空!", (150, 220, 255))
        SFX.play("skill")
        return True

    def update_slam(self, enemy):
        if self.slam_phase == 1:
            self.vx = 0; self.vy = -24
            self.y += self.vy
            if self.y < 40: self.y = 40
            self.slam_peak_y = min(self.slam_peak_y, self.y)
            self.slam_timer -= 1
            if self.slam_timer <= 0 or self.y <= (GROUND_Y - self.height) - 300:
                self.slam_phase = 2
        elif self.slam_phase == 2:
            self.vx = 0; self.vy = 42
            self.y += self.vy
            if self.y >= GROUND_Y - self.height:
                self.y = GROUND_Y - self.height
                self.vy = 0; self.on_ground = True; self.air_jumps = 0
                self.slam_phase = 0
                self.slam_impact(enemy)

    def slam_impact(self, enemy):
        self.add_shockwave(GOLD, 22, 250); self.add_shockwave(ORANGE, 16, 180)
        self.create_sparks(self.x + self.width // 2, GROUND_Y)
        gshake[0] = max(gshake[0], 24)
        FX.burst(self.x + self.width // 2, GROUND_Y, 30)
        SFX.play("ult")
        self.attacking = True; self.attack_timer = 10; self.has_hit = True
        self.spawn_slash(3)
        pcx = self.x + self.width / 2
        ecx = enemy.x + enemy.width / 2
        if abs(ecx - pcx) <= 280 and abs(enemy.y - self.y) <= 420:
            ground_top = GROUND_Y - self.height
            height = max(0, ground_top - getattr(self, "slam_peak_y", self.y))
            bonus = height // 8                       
            dmg = int(round((26 + bonus) * getattr(self, "dmg_mul", 1.0)))
            dmg = min(dmg, 95)
            deal_damage(enemy, self, dmg, 16, 26, launch=True)
            enemy.add_pop("重砸!" if bonus < 30 else "高空重砸!", ORANGE)

    def try_ultimate(self, enemy):
        if self.rage < self.max_rage or self.cd_ult > 0: return False
        if self.attacking or self.grab_active or self.slam_phase or self.frozen_timer > 0 or self.deer_charging: return False
        if enemy.frozen_timer > 0 or enemy.grab_active: return False
        self.rage = 0
        self.cd_ult = self.cd_ult_max
        if self.name == "大包":
            self.deer_charging = True; self.deer_charge_timer = 45
            self.is_blocking = False; self.attacking = True; self.has_hit = False
            self.add_pop("神鹿冲锋!", GOLD)
            FX.burst(self.x + self.width // 2, self.y + self.height - 10, 24, colors=[GOLD, ORANGE, WHITE])
            gshake[0] = max(gshake[0], 20)
        else:
            pcx = self.x + self.width / 2
            ecx = enemy.x + enemy.width / 2
            if abs(ecx - pcx) > 350:
                self.rage = self.max_rage
                self.cd_ult = 0
                self.add_pop("距离不够", GREY)
                return False
            self.grab_active = True; self.grab_target = enemy
            self.grab_dur = 95; self.grab_timer = self.grab_dur
            enemy.frozen_timer = self.grab_dur
            enemy.is_blocking = False; enemy.attacking = False
            enemy.add_pop("被抓取!", GOLD)
            self.add_pop("奥义·影斩!", PURPLE)
            gshake[0] = max(gshake[0], 16)
        SFX.play("ult")
        return True

    def update_grab(self, enemy):
        self.vx = 0; self.vy = 0; self.attacking = False
        t = self.grab_target
        if t is None:
            self.grab_active = False; return
        front = self.x + self.width // 2
        gap = 110
        sign = 1 if self.facing_right else -1
        t.x = front + gap * sign - t.width // 2
        t.x = max(0, min(WIDTH - t.width, t.x))
        t.y = self.y
        t.vx = 0; t.vy = 0; t.on_ground = True
        t.frozen_timer = max(t.frozen_timer, 3)
        self.grab_timer -= 1
        for k in (1, 2, 3):
            if self.grab_timer == self.grab_dur - 22 * k:
                t.hp -= 22
                t.hit_flash = 8; t.hit_anim = 10
                t.rage = min(t.max_rage, t.rage + 8)
                self.add_shockwave(GOLD, 16, 170)
                t.add_shockwave(PURPLE, 14, 150)
                t.add_pop("冲击波!" + str(k), PURPLE)
                t.create_sparks(t.x + t.width // 2, t.y + t.height // 2)
                gshake[0] = max(gshake[0], 15)
        if self.grab_timer <= 0:
            self.grab_active = False; self.grab_target = None
            ds = 1 if self.x + self.width / 2 < t.x + t.width / 2 else -1
            t.vx = ds * 18; t.vy = -13; t.hit_stun = 26; t.frozen_timer = 0

    def physics(self):
        if self.deer_charging:
            self.y = GROUND_Y - self.height
            self.x += self.vx
            if self.x <= 0 or self.x >= WIDTH - self.width: self.deer_charging = False
        else:
            g = GRAVITY * (0.72 if self.vy < 0 else 1.30)
            self.vy += g
            if self.vy > 26: self.vy = 26
            self.x += self.vx; self.y += self.vy
            if self.y >= GROUND_Y - self.height:
                self.y = GROUND_Y - self.height; self.vy = 0
                if not self.on_ground: self.on_ground = True; self.air_jumps = 0
        self.x = max(0, min(WIDTH - self.width, self.x))
        if self.hit_flash > 0: self.hit_flash -= 1
        if self.block_flash > 0: self.block_flash -= 1

    def update(self, enemy, active, waves):
        if self.dead:
            self.update_death(); self.update_slash(); self.update_sparks(); self.update_fx(); return
        if not active:
            self.anim_time += 1
            self.update_fx()
            return
        if self.hp <= 0:
            self.check_death(); self.update_death(); self.update_fx(); return
        self.facing_right = self.x < enemy.x
        self.anim_time += 1
        self.rage = min(self.max_rage, self.rage + 0.02)
        if self.cd_full > 0: self.cd_full -= 1
        if self.cd_slam > 0: self.cd_slam -= 1
        if self.cd_ult > 0: self.cd_ult -= 1
        if self.frozen_timer > 0: self.frozen_timer -= 1
        if self.hit_stun > 0: self.hit_stun -= 1
        if self.hit_anim > 0: self.hit_anim -= 1

        if self.is_blocking and not self._was_blocking: self.block_frames = 0
        elif self.is_blocking: self.block_frames += 1
        else: self.block_frames = 999
        self._was_blocking = self.is_blocking
        if self.is_blocking:
            self.block_stamina -= 0.25
            if self.block_stamina <= 0:
                self.block_stamina = 0; self.is_blocking = False
        elif self.block_stamina < self.max_stamina:
            self.block_stamina += 0.45

        if self.attack_cd > 0: self.attack_cd -= 1
        if self.attacking:
            self.attack_timer -= 1
            if self.attack_timer <= 0: self.attacking = False; self.has_hit = False
        if self.combo_window > 0: self.combo_window -= 1
        elif self.combo_step > 0 and not self.attacking: self.combo_step = 0

        if self.frozen_timer > 0:
            self.vx = 0; self.vy = 0; self.is_blocking = False
            self.update_fx(); return
        if self.hit_stun > 0:
            self.vx *= 0.7; self.is_blocking = False
            self.physics(); self.update_slash(); self.update_sparks(); self.update_fx(); return
        
        if self.deer_charging:
            self.deer_charge_timer -= 1
            if self.deer_charge_timer <= 0:
                self.deer_charging = False; self.attacking = False; self.vx = 0
            else:
                self.vx = 25 * (1 if self.facing_right else -1)
                self.x += self.vx
                self.x = max(0, min(WIDTH - self.width, self.x))
                box = pygame.Rect(int(self.x), int(self.y), self.width, self.height)
                if not self.has_hit and box.colliderect(pygame.Rect(int(enemy.x), int(enemy.y), enemy.width, enemy.height)):
                    self.has_hit = True
                    deal_damage(enemy, self, 70, 25, 40, launch=True)  # 原100 * 0.7 = 70
                    enemy.add_pop("被鹿撞飞!", GOLD)
                    FX.burst(enemy.x + enemy.width//2, enemy.y + enemy.height//2, 30, colors=[GOLD, ORANGE, WHITE])
                    gshake[0] = 25
                self.update_slash(); self.update_sparks(); self.update_fx(); return

        if self.grab_active:
            self.update_grab(enemy); self.update_slash(); self.update_sparks(); self.update_fx(); return
        if self.slam_phase:
            self.update_slam(enemy); self.update_slash(); self.update_sparks(); self.update_fx(); return

        if self.is_ai: self.update_ai(enemy, waves)
        else: self.update_player()
        
        self.physics(); self.update_slash(); self.update_sparks(); self.update_fx()

    def update_player(self):
        keys = pygame.key.get_pressed()
        if self.attacking: self.vx = 0
        elif keys[pygame.K_a]: self.vx = -self.speed
        elif keys[pygame.K_d]: self.vx = self.speed
        else: self.vx = 0
        
        space = keys[pygame.K_SPACE]
        if space and not self._prev_space and not self.attacking:
            if self.on_ground:
                self.vy = self.jump_power; self.on_ground = False; self.air_jumps = 0
                SFX.play("jump")
            elif self.air_jumps < self.max_air_jumps:
                self.vy = int(self.jump_power * 0.92); self.air_jumps += 1
                self.add_shockwave(WHITE, 6, 44)
        self._prev_space = space
        if not space and self.vy < -9:
            self.vy = -9
            
        want_block = keys[pygame.K_o] and not self.attacking and self.on_ground
        if want_block: self.is_blocking = True; self.vx *= 0.25
        else: self.is_blocking = False

    def update_ai(self, enemy, waves):
        cfg = self.difficulty
        dx = enemy.x - self.x
        dist = abs(dx)
        direction = 1 if dx > 0 else -1
        hp_ratio = self.hp / self.max_hp
        bonus = 1.9 if hp_ratio < 0.35 else 1.0
        spd = self.speed * cfg["speed_mul"]

        if cfg["use_rage"] and self.rage >= self.max_rage and self.cd_ult <= 0 \
                and self.on_ground and dist < 320 and random.random() < 0.12:
            self.try_ultimate(enemy); return
        if enemy.attacking and dist < 280 and random.random() < cfg["block_chance"]:
            self.is_blocking = True; self.vx = 0; return

        if dist > 260:
            self.vx = spd * direction; self.is_blocking = False
            if self.on_ground and random.random() < cfg["jump"]:
                self.vy = self.jump_power; self.on_ground = False
        elif 140 < dist <= 260:
            self.is_blocking = False
            if random.random() < cfg["retreat"]: self.vx = -spd * direction * 0.5
            else: self.vx = spd * direction if random.random() < 0.6 else -spd * direction * 0.4
            if random.random() < 0.04 * bonus * cfg["aggression"]: self.try_combo()
            if self.on_ground and random.random() < cfg["jump"]:
                self.vy = self.jump_power; self.on_ground = False
        else:
            self.is_blocking = False; self.vx = 0
            if random.random() < 0.05 * bonus * cfg["aggression"]: self.try_combo()
            if random.random() < 0.012 * cfg["aggression"]: self.vx = -self.speed * direction * 0.5
            if random.random() < cfg["block_chance"] * 0.6: self.is_blocking = True

        def single_attack(self):
            if self.attack_cd > 0:
                                               return

        # 攻击后摇时缓存下一段，松开后不会自动播放整套连招
        if self.attacking:
            if self.combo_step < 3 and self.attack_timer <= 12:
                self.combo_buffer = True
            return

        if self.combo_step > 0 and self.combo_window > 0:
            self.combo_step = min(3, self.combo_step + 1)
        else:
            self.combo_step = 1

        self.start_attack(self.combo_step)

    def try_combo(self):
        if self.attack_cd > 0 or self.attacking: return
        if self.combo_step == 0: self.combo_step = 1
        elif self.combo_step == 1 and self.combo_window > 0: self.combo_step = 2
        elif self.combo_step == 2 and self.combo_window > 0: self.combo_step = 3
        else: self.combo_step = 1
        self.start_attack(self.combo_step)

    def start_attack(self, step):
        self.attacking = True; self.has_hit = False
        self.attack_timer = ATK_DUR.get(step, 16)
        self.attack_cd = ATK_CD.get(step, 22)
        self.combo_window = COMBO_WIN.get(step, 0)
        self.attack_anim_total = self.attack_timer   
        SFX.play("slash")

    def get_attack_box(self, step=1):
        reach = 150 if step == 3 else 130
        h = 110 if step == 3 else 90
        if self.facing_right: return pygame.Rect(int(self.x + self.width - 10), int(self.y + 40), reach, h)
        return pygame.Rect(int(self.x + 10 - reach), int(self.y + 40), reach, h)

    def check_hit(self, target):
        if not self.attacking or self.has_hit: return
        step = self.combo_step if self.combo_step > 0 else 1
        if not self.get_attack_box(step).colliderect(pygame.Rect(int(target.x), int(target.y), target.width, target.height)): return
        self.has_hit = True
        if step == 1: dmg, knock, stun, launch = 7, 6, 12, False
        elif step == 2: dmg, knock, stun, launch = 11, 10, 15, False
        else: dmg, knock, stun, launch = 18, 22, 22, True
        deal_damage(target, self, dmg, knock, stun, launch)

    def spawn_slash(self, step):
        self.slash.append({"life": 10, "step": step, "dir": 1 if self.facing_right else -1, "mid_y": self.y + 80})
    def update_slash(self):
        for s in self.slash[:]:
            s["life"] -= 1
            if s["life"] <= 0: self.slash.remove(s)
    def create_sparks(self, x, y):
        if len(self.hit_sparks) > MAX_PARTICLE: return
        for _ in range(11):
            self.hit_sparks.append({"x": x, "y": y, "vx": random.uniform(-7, 7), "vy": random.uniform(-8, -1),
                                    "life": 26, "c": random.choice([WHITE, YELLOW, ORANGE, HOT_WHITE])})
    def update_sparks(self):
        for sp in self.hit_sparks[:]:
            sp["x"] += sp["vx"]; sp["y"] += sp["vy"]; sp["vy"] += 0.25; sp["life"] -= 1
            if sp["life"] <= 0: self.hit_sparks.remove(sp)
    def update_fx(self):
        for w in self.shockwaves[:]:
            w["r"] += (w["maxr"] - w["r"]) * 0.35 + 2; w["life"] -= 1
            if w["life"] <= 0: self.shockwaves.remove(w)
        for p in self.dmg_pops[:]:
            p["y"] -= 1.1; p["life"] -= 1
            if p["life"] <= 0: self.dmg_pops.remove(p)
        if self.hit_flash > 0: self.hit_flash -= 1
        if self.block_flash > 0: self.block_flash -= 1

    def check_death(self):
        if self.hp <= 0 and not self.dead:
            self.hp = 0; self.dead = True; self.death_timer = 0
            self.is_blocking = False; self.attacking = False
            self.grab_active = False; self.slam_phase = 0; self.deer_charging = False
            self.frozen_timer = 0; self.hit_stun = 0
            self.vx = (-6 if self.facing_right else 6); self.vy = -11
            SFX.play("ko")
            FX.burst(self.x + self.width / 2, self.y + self.height / 2, 45)

    def update_death(self):
        self.death_timer += 1; self.anim_time += 1
        self.vy += GRAVITY; self.x += self.vx; self.y += self.vy; self.vx *= 0.9
        if self.y >= GROUND_Y - self.height:
            self.y = GROUND_Y - self.height; self.vy = 0
            if 1 < self.death_timer < 46 and self.death_timer % 6 == 0:
                FX.burst(self.x + self.width / 2, GROUND_Y - 6, 5, colors=[GROUND, (130, 120, 110), (90, 82, 74)])
        if self.death_timer % 9 == 0 and self.death_timer < 80:
            FX.burst(self.x + self.width / 2, self.y + self.height // 2, 4, colors=[RED, ORANGE, (200, 200, 200)])

    def _sprite_action(self):
        if self.dead or self.hp <= 0:
            ft = getattr(self, 'death_timer', 0); return "death", min(7, ft // 5)
        if self.deer_charging: return "jump", (self.anim_time // 5) % 8
        if self.slam_phase: return "jump", (self.anim_time // 5) % 8
        if self.grab_active: return "skill", (self.anim_time // 3) % 8
        if self.attacking:
            total = getattr(self, "attack_anim_total", 16) or 16
            prog = 1.0 - max(0, self.attack_timer) / float(total)
            prog = min(1.0, max(0.0, prog))
            return "attack", int(prog * 7)
        if self.frozen_timer > 0: return "hurt", 0
        if self.hit_stun > 0: return "hurt", (self.anim_time // 6) % 4
        if self.is_blocking: return "block", 0
        if not self.on_ground: return "jump", (self.anim_time // 5) % 8
        if abs(self.vx) > 0.5: return "walk", (self.anim_time // 6) % 8
        return "idle", (self.anim_time // 8) % 8

    def draw_sprite(self, surf):
        sheet = self.sheet
        if sheet is None or not sheet.ok(): return False
        action, frame_idx = self._sprite_action()
        return sheet.draw(surf, action, frame_idx,
                          self.x + self.width / 2, self.y + self.height,
                          self.facing_right, self.height * 1.18 * self.scale_factor, self.hit_flash)

    def draw(self, surf):
        if not self.dead:
            cx = self.x + self.width / 2
            cy = self.y + self.height - 8
            c = RING_ENEMY if self.is_ai else RING_PLAYER
            rx = 66 * self.scale_factor
            ry = 16 * self.scale_factor
            gw, gh = int(rx * 3), int(ry * 4)
            glow = pygame.Surface((gw, gh), pygame.SRCALPHA)
            for i in range(3):
                alpha = 40 - i * 10
                pygame.draw.ellipse(glow, (c[0], c[1], c[2], alpha), 
                                    (int(gw//2 - rx*1.2 + i*5), int(gh//2 - ry*1.2 + i*5), int(rx*2.4 - i*10), int(ry*2.4 - i*10)))
            surf.blit(glow, (int(cx) - gw//2, int(cy) - gh//2), special_flags=pygame.BLEND_RGBA_ADD)
            rw, rh = int(rx * 2.2), int(ry * 2.2)
            ring = pygame.Surface((rw, rh), pygame.SRCALPHA)
            pygame.draw.ellipse(ring, (c[0], c[1], c[2], 200), (4, 4, rw - 8, rh - 8), int(6 * self.scale_factor))
            surf.blit(ring, (int(cx) - rw//2, int(cy) - rh//2))

              # 优先使用精灵图
        if not self.draw_sprite(surf):
            if self.name == "大包":
                self.draw_dabao(surf) # 没有图片才画这个兜底
            else:
                self.draw_swordman(surf)
            
        if self.deer_charging:
            dx = self.x + self.width/2; dy = self.y + self.height - 40
            pygame.draw.ellipse(surf, (139, 69, 19), (int(dx - 60), int(dy), 120, 50))
            hx = dx + 50 if self.facing_right else dx - 50
            pygame.draw.ellipse(surf, (120, 50, 10), (int(hx - 20), int(dy - 30), 40, 40))
            pygame.draw.line(surf, (200, 180, 150), (int(hx), int(dy - 25)), (int(hx - 10), int(dy - 60)), 5)
            pygame.draw.line(surf, (200, 180, 150), (int(hx), int(dy - 25)), (int(hx + 10), int(dy - 60)), 5)
            pygame.draw.line(surf, (100, 40, 10), (int(dx - 40), int(dy + 40)), (int(dx - 60), int(dy + 80)), 8)
            pygame.draw.line(surf, (100, 40, 10), (int(dx + 40), int(dy + 40)), (int(dx + 60), int(dy + 80)), 8)

        self.draw_slash(surf)
        self.draw_sparks(surf)
        self.draw_pops(surf)

    def draw_slash(self, surf):
        for s in self.slash:
            step = s["step"]; d = s["dir"]
            length = 120 if step == 1 else 150 if step == 2 else 190
            cx = self.x + self.width // 2; cy = s["mid_y"]
            outer = (60, 60, 60) if step == 1 else (45, 45, 45) if step == 2 else SKILL_EDGE
            h = 16 if step == 1 else 22 if step == 2 else 30
            if d == 1:
                pts = [(cx, cy - h // 2), (cx + length, cy - h // 4), (cx + length, cy + h // 4), (cx, cy + h // 2)]
                inner = [(cx + 12, cy - h // 4), (cx + length - 10, cy - h // 6), (cx + length - 10, cy + h // 6), (cx + 12, cy + h // 4)]
            else:
                pts = [(cx, cy - h // 2), (cx - length, cy - h // 4), (cx - length, cy + h // 4), (cx, cy + h // 2)]
                inner = [(cx - 12, cy - h // 4), (cx - length + 10, cy - h // 6), (cx - length + 10, cy + h // 6), (cx - 12, cy + h // 4)]
            pygame.draw.polygon(surf, outer, pts); pygame.draw.polygon(surf, (15, 15, 15), inner)

    def draw_sparks(self, surf):
        for sp in self.hit_sparks:
            size = max(2, sp["life"] // 4)
            pygame.draw.rect(surf, sp["c"], pygame.Rect(int(sp["x"]), int(sp["y"]), size, size))

    def draw_pops(self, surf):
        for p in self.dmg_pops:
            img = font_num.render(p["text"], True, p["color"])
            sh = font_num.render(p["text"], True, BLACK)
            surf.blit(sh, (int(p["x"]) - img.get_width() // 2 + 1, int(p["y"]) + 1))
            surf.blit(img, (int(p["x"]) - img.get_width() // 2, int(p["y"])))

    def draw_swordman(self, surf):
        PAD = 50
        char_h = 244
        LW, LH = self.width + PAD * 2, char_h + PAD * 2
        local = pygame.Surface((LW, LH), pygame.SRCALPHA)
        jx = random.randint(-2, 2) if self.hit_stun > 0 else 0
        jy = random.randint(-1, 1) if self.hit_stun > 0 else 0
        x, y = PAD + jx, PAD + jy
        body = self.color
        pants = (40, 40, 40)
        d = 1 if self.facing_right else -1
        cx = x + self.width // 2

        cape_x = x + 10 if self.facing_right else x + self.width - 40
        pygame.draw.polygon(local, CAPE, [(cape_x, y + 60), (cape_x + 30 * d, y + 50),
                            (cape_x + 40 * d, y + 180), (cape_x + 10 * d, y + 200)])
        pygame.draw.polygon(local, BLACK, [(cape_x, y + 60), (cape_x + 30 * d, y + 50),
                            (cape_x + 40 * d, y + 180), (cape_x + 10 * d, y + 200)], 2)
        leg_sw = 14 if (abs(self.vx) > 0.5 and self.on_ground and self.anim_time // 7 % 2 == 0) else -14
        if not self.on_ground: leg_sw = -20
        for lx in (x + 32, x + 86 + leg_sw):
            pygame.draw.rect(local, pants, (lx, y + 156, 32, 72), border_radius=4)
            pygame.draw.rect(local, BLACK, (lx, y + 156, 32, 72), 2)
            pygame.draw.rect(local, DARK_SILVER, (lx, y + 190, 32, 10))
            pygame.draw.rect(local, BLACK, (lx - 6, y + 224, 42, 16))
        torso_w, torso_h = 92, 86
        tx = cx - torso_w // 2; ty = y + 70
        pygame.draw.rect(local, body, (tx, ty, torso_w, torso_h), border_radius=10)
        pygame.draw.rect(local, BLACK, (tx, ty, torso_w, torso_h), 2)
        light = tuple(min(255, c + 55) for c in body)
        pygame.draw.rect(local, light, (tx + 6, ty + 6, torso_w - 12, 28), border_radius=8)
        pygame.draw.rect(local, CHEST, (tx + 10, ty + 12, torso_w - 20, 36), border_radius=4)
        pygame.draw.line(local, BLACK, (cx, ty + 16), (cx, ty + 48), 2)
        pygame.draw.rect(local, BLACK, (tx + 10, ty + 12, torso_w - 20, 36), 1)
        for sxp in (tx - 12, tx + torso_w - 18):
            pygame.draw.rect(local, SHOULDER, (sxp, ty - 10, 30, 22), border_radius=6)
            pygame.draw.rect(local, BLACK, (sxp, ty - 10, 30, 22), 2)
        pygame.draw.rect(local, BELT, (tx + 8, ty + torso_h - 18, torso_w - 16, 14))
        pygame.draw.rect(local, BLACK, (tx + 8, ty + torso_h - 18, torso_w - 16, 14), 1)
        pygame.draw.rect(local, YELLOW, (cx - 7, ty + torso_h - 16, 14, 10))
        hx = cx + d * 16; hy = y + 36
        pygame.draw.circle(local, SKIN, (hx, hy), 32)
        pygame.draw.circle(local, BLACK, (hx, hy), 32, 2)
        pygame.draw.rect(local, RED, (hx - 32, hy - 18, 64, 12))
        pygame.draw.line(local, RED, (hx - 30 * d, hy - 12), (hx - 56 * d, hy + 14), 5)
        ex = hx + d * 11
        pygame.draw.ellipse(local, BLACK, (ex - 7, hy - 2, 14, 9))
        pygame.draw.circle(local, HOT_WHITE, (ex + d * 2, hy + 1), 2)
        pygame.draw.line(local, BLACK, (ex - 7, hy - 6), (ex + 7, hy - 2), 3)
        
        if self.is_blocking:
            ax = cx + d * 28; ay = y + 92
            pygame.draw.rect(local, body, (ax - 10, ay, 22, 40), border_radius=6)
            pygame.draw.rect(local, BLACK, (ax - 10, ay, 22, 40), 2)
            sx, sy = ax, ay - 6; sl = 124
            pygame.draw.rect(local, SILVER, (sx - 4, sy - sl, 9, sl), border_radius=3)
            pygame.draw.rect(local, BLACK, (sx - 4, sy - sl, 9, sl), 1)
            pygame.draw.rect(local, (90, 50, 20), (sx - 12, sy - 6, 24, 14))
            pygame.draw.rect(local, GOLD, (sx - 13, sy - 10, 28, 6))
        elif self.attacking:
            ax = cx + d * 40; ay = y + 76
            pygame.draw.rect(local, body, (cx - 6, ay - 12, 40 * d, 20), border_radius=6)
            pygame.draw.rect(local, BLACK, (cx - 6, ay - 12, 40 * d, 20), 2)
            sx, sy = ax, ay; sl = 128
            pygame.draw.rect(local, SILVER, (sx, sy, sl * d, 8))
            pygame.draw.rect(local, HOT_WHITE, (sx, sy + 1, sl * d, 3))
            pygame.draw.rect(local, BLACK, (sx, sy, sl * d, 8), 1)
            pygame.draw.rect(local, (90, 50, 20), (sx - 22 * d, sy - 7, 22 * d, 22))
            pygame.draw.rect(local, GOLD, (sx - 2, sy - 9, 6, 26))
        else:
            ax = cx + d * 22; ay = y + 96
            pygame.draw.rect(local, body, (ax - 10, ay - 10, 20, 46), border_radius=6)
            pygame.draw.rect(local, BLACK, (ax - 10, ay - 10, 20, 46), 2)
            sx, sy = ax, ay + 20; sl = 92
            pygame.draw.rect(local, SILVER, (sx, sy, sl * 0.7 * d, 8))
            pygame.draw.rect(local, BLACK, (sx, sy, sl * 0.7 * d, 8), 1)
            pygame.draw.rect(local, (90, 50, 20), (sx - 20 * d, sy - 5, 20 * d, 18))
        pygame.draw.rect(local, DARK_SILVER, (x + 18, y + 88, 18, 30), border_radius=3)
        pygame.draw.rect(local, BLACK, (x + 18, y + 88, 18, 30), 1)
        sheath_x = x + self.width - 42 if self.facing_right else x + 12
        pygame.draw.rect(local, DARK_SILVER, (sheath_x, y + 120, 13, 76))
        pygame.draw.rect(local, BLACK, (sheath_x, y + 120, 13, 76), 1)
        pygame.draw.rect(local, BELT, (sheath_x - 4, y + 128, 20, 10))

        if self.hit_flash > 0:
            try:
                m = pygame.mask.from_surface(local)
                col = (255, 255, 255) if self.hit_flash % 2 == 0 else (255, 70, 70)
                a = int(120 * self.hit_flash / 8)
                tint_s = m.to_surface(setcolor=(col[0], col[1], col[2], a), unsetcolor=(0, 0, 0, 0))
                local.blit(tint_s, (0, 0))
            except Exception: pass

        sc = ((HEIGHT * 0.48) / char_h) * self.scale_factor
        sw2, sh2 = max(1, int(LW * sc)), max(1, int(LH * sc))
        scaled = pygame.transform.scale(local, (sw2, sh2))
        foot_cx = (x + self.width // 2) * sc
        foot_by = (y + char_h) * sc
        surf.blit(scaled, (int(self.x + self.width // 2) - int(foot_cx), int(self.y + self.height) - int(foot_by)))

    def draw_dabao(self, surf):
        PAD = 50
        char_h = 244
        LW, LH = self.width + PAD * 2, char_h + PAD * 2
        local = pygame.Surface((LW, LH), pygame.SRCALPHA)
        jx = random.randint(-2, 2) if self.hit_stun > 0 else 0
        jy = random.randint(-1, 1) if self.hit_stun > 0 else 0
        x, y = PAD + jx, PAD + jy
        d = 1 if self.facing_right else -1
        cx = x + self.width // 2
        
        dough  = (226, 178, 108)
        crust  = (150, 96, 44)
        apron  = (245, 240, 228)
        pants  = (70, 52, 36)
        
        leg_sw = 10 if abs(self.vx) > 0.5 else 0
        for lx in (cx - 30 - leg_sw, cx + 10 + leg_sw):
            pygame.draw.rect(local, pants, (int(lx), int(y + 180), 20, 56), border_radius=6)
            pygame.draw.rect(local, BLACK, (int(lx), int(y + 180), 20, 56), 2, border_radius=6)
            pygame.draw.rect(local, crust, (int(lx - 4), int(y + 226), 28, 16), border_radius=4)
            
        body_r = 45
        body_c = (cx, y + 130)
        pygame.draw.ellipse(local, dough, (int(cx - body_r), int(body_c[1] - body_r + 20), int(body_r * 2), int(body_r * 1.8)))
        pygame.draw.ellipse(local, crust, (int(cx - body_r), int(body_c[1] - body_r + 20), int(body_r * 2), int(body_r * 1.8)), 2)
        
        pygame.draw.rect(local, apron, (int(cx - 35), int(y + 120), 70, 80), border_radius=10)
        pygame.draw.rect(local, BLACK, (int(cx - 35), int(y + 120), 70, 80), 2, border_radius=10)
        pygame.draw.circle(local, crust, (int(cx), int(y + 140)), 6)
        
        if self.attacking or self.deer_charging:
            pygame.draw.line(local, dough, (int(cx), int(y + 110)), (int(cx + d * 70), int(y + 120)), 16)
            pygame.draw.circle(local, crust, (int(cx + d * 75), int(y + 120)), 12)
        else:
            pygame.draw.line(local, dough, (int(cx), int(y + 110)), (int(cx + d * 40), int(y + 160)), 16)
            pygame.draw.circle(local, crust, (int(cx + d * 40), int(y + 160)), 12)
            
        hx, hy = cx + d * 6, y + 60
        pygame.draw.circle(local, dough, (int(hx), int(hy)), 32)
        pygame.draw.circle(local, crust, (int(hx), int(hy)), 32, 2)
        
        pygame.draw.ellipse(local, apron, (int(hx - 28), int(hy - 48), 56, 26))
        pygame.draw.rect(local, apron, (int(hx - 20), int(hy - 30), 40, 16), border_radius=4)
        pygame.draw.rect(local, BLACK, (int(hx - 20), int(hy - 30), 40, 16), 2, border_radius=4)
        
        ex = hx + d * 10
        pygame.draw.circle(local, BLACK, (int(ex), int(hy + 2)), 4)
        pygame.draw.circle(local, BLACK, (int(hx - d * 6), int(hy + 2)), 4)
        pygame.draw.arc(local, BLACK, (int(hx - 12), int(hy + 6), 24, 14), 3.4, 6.0, 2)
        
        if self.hit_flash > 0:
            try:
                m = pygame.mask.from_surface(local)
                col = (255, 255, 255) if self.hit_flash % 2 == 0 else (255, 70, 70)
                a = int(120 * self.hit_flash / 8)
                tint_s = m.to_surface(setcolor=(col[0], col[1], col[2], a), unsetcolor=(0, 0, 0, 0))
                local.blit(tint_s, (0, 0))
            except Exception: pass
            
        sc = ((HEIGHT * 0.48) / char_h) * self.scale_factor
        sw2, sh2 = max(1, int(LW * sc)), max(1, int(LH * sc))
        scaled = pygame.transform.scale(local, (sw2, sh2))
        foot_cx = int((x + self.width // 2) * sc)
        foot_by = int((y + char_h) * sc)
        surf.blit(scaled, (int(self.x + self.width // 2) - foot_cx, int(self.y + self.height) - foot_by))

    def draw_hp_rage(self, surf, bar_x, align_right=False):
        pad_in = 8

        def _put_in_bar(label_font, label, num_font, value, y, h):
            cy = y + h // 2
            if align_right:
                draw_outlined(surf, label, label_font, WHITE, (bar_x + BAR_W - pad_in, cy), mode="midright")
                draw_outlined(surf, value, num_font, WHITE, (bar_x + pad_in, cy), mode="midleft")
            else:
                draw_outlined(surf, label, label_font, WHITE, (bar_x + pad_in, cy), mode="midleft")
                draw_outlined(surf, value, num_font, WHITE, (bar_x + BAR_W - pad_in, cy), mode="midright")

        y = BAR_TOP
        pygame.draw.rect(surf, GREY, (bar_x, y, BAR_W, BAR_H))
        ratio = max(0, self.hp / self.max_hp); fillw = BAR_W * ratio
        fillx = bar_x + BAR_W - fillw if align_right else bar_x
        pygame.draw.rect(surf, RED if ratio < 0.25 else self.color, (fillx, y, fillw, BAR_H))
        for g in range(1, 3):
            pygame.draw.line(surf, (255, 255, 255), (bar_x + g * (BAR_W // 3), y),
                             (bar_x + g * (BAR_W // 3), y + BAR_H), 2)
        pygame.draw.rect(surf, BLACK, (bar_x, y, BAR_W, BAR_H), 3)
        _put_in_bar(font_hp_label, "HP", font_hp_label, "%d/%d" % (int(self.hp), int(self.max_hp)), y, BAR_H)

        ry = y + BAR_H + 10
        pygame.draw.rect(surf, GREY, (bar_x, ry, BAR_W, RAGE_H))
        r_ratio = max(0, self.rage / self.max_rage); rfill = BAR_W * r_ratio
        rfx = bar_x + BAR_W - rfill if align_right else bar_x
        pygame.draw.rect(surf, CYAN if self.rage >= self.max_rage else PURPLE, (rfx, ry, rfill, RAGE_H))
        pygame.draw.rect(surf, BLACK, (bar_x, ry, BAR_W, RAGE_H), 2)
        _put_in_bar(font_rage_label, "RAGE", font_rage_label, "%d/%d" % (int(self.rage), int(self.max_rage)), ry, RAGE_H)
        if self.rage >= self.max_rage:
            _rdy = "奥义就绪!"; _rdw = _pix_real_w(_rdy, 2, font_lab)
            _rdx = bar_x - _rdw - 10 if align_right else bar_x + BAR_W + 10
            draw_pix(surf, _rdy, _rdx, ry + (RAGE_H - 7*2)//2, YELLOW, 2, font_lab)

        sy2 = ry + RAGE_H + 14
        pygame.draw.rect(surf, (60, 60, 60), (bar_x, sy2, BAR_W, STA_H))
        s_ratio = max(0, self.block_stamina / self.max_stamina)
        sbw = BAR_W * s_ratio; sbx = bar_x + BAR_W - sbw if align_right else bar_x
        pygame.draw.rect(surf, (90, 220, 140) if s_ratio > 0.3 else RED, (sbx, sy2, sbw, STA_H))
        pygame.draw.rect(surf, BLACK, (bar_x, sy2, BAR_W, STA_H), 2)
        _put_in_bar(font_st_label, "ST", font_st_label, "%d/%d" % (int(self.block_stamina), int(self.max_stamina)), sy2, STA_H)

# ==================== UI 工具 ====================
def _font(size):
    for p in [os.path.join(SPRITE_DIR, "pixel.ttf"), os.path.join(SPRITE_BASE, "font.ttf"),
              "C:/Windows/Fonts/simhei.ttf", "C:/Windows/Fonts/msyh.ttc"]:
        try:
            if os.path.exists(p): return pygame.font.Font(p, size)
        except Exception: pass
    return pygame.font.SysFont(None, size)

UI_SCALE = min(WIDTH / 1280.0, HEIGHT / 720.0)
def _us(px, mn=16):
    return max(mn, int(px * UI_SCALE))

font_title = _font(_us(130, 60)); font_big = _font(_us(84, 40)); font_mid = _font(_us(52, 26))
font_num = _font(_us(26, 15)); font_tip = _font(_us(28, 15)); font_lab = _font(_us(22, 13))
font_bar = _font(_us(34, 18)); font_timer = _font(_us(56, 28)); font_mid_small = _font(_us(30, 16))
font_btn   = _font(_us(30, 18))   
font_skill = _font(_us(30, 18))   
font_hud   = _font(_us(16, 11))   

font_hp_label   = _font(_us(24, 16)); font_hp_label.set_bold(True)
font_rage_label = _font(_us(18, 13)); font_rage_label.set_bold(True)
font_st_label   = _font(_us(14, 11)); font_st_label.set_bold(True)

def draw_outlined(surf, text, font, color, pos, outline=(8, 8, 10), ow=2, mode="topleft"):
    body = font.render(text, True, color)
    rect = body.get_rect(**{mode: pos})
    edge = font.render(text, True, outline)
    for dx in range(-ow, ow + 1):
        for dy in range(-ow, ow + 1):
            if dx == 0 and dy == 0:
                continue
            surf.blit(edge, (rect.x + dx, rect.y + dy))
    surf.blit(body, (rect.x, rect.y))
    return rect

_PIX_GLYPHS = {
 "0":["###","#  #","# # ","# # ","## #","#  #","###"],
 "1":["  # "," ## ","  # ","  # ","  # ","  # "," ###"],
 "2":["###","#  #","   #","  # "," #  ","#   ","####"],
 "3":["####","   #","  # ","   #","   #","#  #","###"],
 "4":["  # "," ## ","# # ","####","  # ","  # ","   "],
 "5":["####","#   ","### ","   #","   #","#  #","###"],
 "6":[" ## ","#   ","### ","#  #","#  #","#  #"," ###"],
 "7":["####","   #","  # ","  # "," #  "," #  "," #  "],
 "8":[" ### ","#   #","### ","#   #","#   #","#   #"," ###"],
 "9":[" ### ","#   #","#   #"," ### ","    #","    #"," ### "],
 "A":[" ### ","#   #","#   #","#####","#   #","#   #","#   #"],
 "B":["### ","#  #","#  #","### ","#  #","#  #","### "],
 "C":[" ### ","#   ","#   ","#   ","#   ","#   "," ###"],
 "D":["### ","#  #","#  #","#  #","#  #","#  #","### "],
 "E":["#####","#    ","#    ","###  ","#    ","#    ","#####"],
 "F":["#####","#    ","#    ","###  ","#    ","#    ","#    "],
 "G":[" ### ","#   ","#   ","#  ##","#   #","#   #"," ###"],
 "H":["#   #","#   #","#   #","#####","#   #","#   #","#   #"],
 "I":[" ### ","  #  ","  #  ","  #  ","  #  ","  #  "," ###"],
 "J":["  ####","   # ","   # ","   # ","#  # ","#  # "," ## "],
 "K":["#   #","#  # ","# #  ","##   ","# #  ","#  # ","#   #"],
 "L":["#    ","#    ","#    ","#    ","#    ","#    ","#####"],
 "M":["#   #","## ##","#####","#   #","#   #","#   #","#   #"],
 "N":["#   #","##  #","# # #","#  ##","#   #","#   #","#   #"],
 "O":[" ### ","#   #","#   #","#   #","#   #","#   #"," ###"],
 "P":["### ","#  #","#  #","### ","#    ","#    ","#    "],
 "Q":[" ### ","#   #","#   #","#   #","#   #","# # #"," ## #"],
 "R":["### ","#  #","#  #","### ","# #  ","#  # ","#   #"],
 "S":[" ####","#    ","#    "," ### ","    #","    #","#### "],
 "T":["#####","  #  ","  #  ","  #  ","  #  ","  #  ","  #  "],
 "U":["#   #","#   #","#   #","#   #","#   #","#   #"," ###"],
 "V":["#   #","#   #","#   #","#   #","#   #"," # # ","  # "],
 "W":["#   #","#   #","#   #","# # #","# # #","## ##","#   #"],
 "X":["#   #"," # # ","  #  ","  #  "," # # ","#   #","#   #"],
 "Y":["#   #"," # # "," # # ","  #  ","  #  ","  #  ","  #  "],
 "Z":["#####","    #","   # ","  #  "," #   ","#    ","#####"],
 ":":["    ","  # ","  # ","    ","  # ","  # ","    "],
 ".":["    ","    ","    ","    ","    ","  # ","  # "],
 "/":["    ","    ","   # ","  #  "," #   ","#    ","    "],
 "%":["##  ","## #","  # "," #  ","#   ","# ##","# ##"],
 "|":["  # ","  # ","  # ","  # ","  # ","  # ","  # "],
 "+":["    ","  #  ","  #  ","#####","  #  ","  #  ","    "],
 "-":["    ","    ","    ","#####","    ","    ","    "],
 "(":["   # ","  #  "," #   "," #   "," #   ","  #  ","   # "],
 ")":["#    "," #   ","  #  ","  #  ","  #  "," #   ","#    "],
 "!":["  #  ","  #  ","  #  ","  #  ","  #  ","    ","  #  "],
 "?":[" ### ","#   #","    #","  ## ","  #  ","    ","  #  "],
 "*":["    ","# # #"," ### ","#####"," ### ","# # #","    "],
 "=":["    ","    ","#####","    ","#####","    ","    "],
 ":":["    ","  # ","  # ","    ","  # ","  # ","    "],
 " ":[ "", "", "", "", "", "", ""],
}
PIX_ADV = 6   
PIX_H = 7
def _is_ascii(ch):
    return ch in _PIX_GLYPHS
def draw_pix(surf, s, x, y, color, scale=2, cjk=None):
    cx = int(x)
    for ch in s:
        if _is_ascii(ch):
            rows = _PIX_GLYPHS[ch]
            for r, row in enumerate(rows):
                for c, cell in enumerate(row):
                    if cell == "#":
                        pygame.draw.rect(surf, color, (cx + c*scale, y + r*scale, scale, scale))
            cx += PIX_ADV * scale
        else:
            fnt = cjk if cjk is not None else font_hud
            t = fnt.render(ch, True, color)
            surf.blit(t, (cx, int(y) + (PIX_H*scale - t.get_height()) // 2))
            cx += t.get_width() + max(1, scale)
    return cx
def _pix_real_w(s, scale=2, cjk=None):
    w = 0; fnt = cjk if cjk is not None else font_hud
    for ch in s:
        if _is_ascii(ch): w += PIX_ADV * scale
        else: w += fnt.size(ch)[0] + max(1, scale)
    return w

def draw_button(surf, rect, text, font, base_color, selected=False, hovered=False):
    if selected: col, border, bw = base_color, YELLOW, 3
    elif hovered: col, border, bw = tuple(min(255, c // 2 + 90) for c in base_color), WHITE, 2
    else: col, border, bw = GREY, WHITE, 1
    pygame.draw.rect(surf, col, rect, border_radius=10)
    pygame.draw.rect(surf, border, rect, bw, border_radius=10)
    tc = BLACK if selected else (235, 235, 235)
    t = font.render(text, True, tc)
    bb = t.get_bounding_rect()
    if bb: surf.blit(t, (rect.centerx - (bb.x + bb.width//2), rect.centery - (bb.y + bb.height//2)))
    else: surf.blit(t, (rect.centerx - t.get_width() // 2, rect.centery - t.get_height() // 2))

# ========== UI 布局 ==========
def _menu_buttons():
    bw, bh = 340, 96
    x = WIDTH - bw - int(WIDTH * 0.09)
    train = pygame.Rect(x, int(HEIGHT * 0.40), bw, bh)
    skin = pygame.Rect(x, int(HEIGHT * 0.40) + bh + 34, bw, 74)
    return train, skin

def _diff_buttons():
    bw, bh, gap = 180, 64, 24
    total = len(DIFF_NAMES) * bw + (len(DIFF_NAMES) - 1) * gap
    startx = WIDTH // 2 - total // 2
    return [pygame.Rect(startx + i * (bw + gap), HEIGHT // 2 - 56, bw, bh) for i in range(len(DIFF_NAMES))]

def _diff_start_button():
    return pygame.Rect(WIDTH // 2 - 150, HEIGHT // 2 + 30, 300, 70)

def _skin_cards():
    cw, ch, gap = 220, 300, 26
    cards = [None] * len(SKINS)
    hero_idx = [i for i, sk in enumerate(SKINS) if sk.get("is_hero")]
    skin_idx = [i for i, sk in enumerate(SKINS) if not sk.get("is_hero")]
    y_hero = int(HEIGHT * 0.22)
    y_skin = y_hero + ch + int(HEIGHT * 0.08)
    for lst, yy in ((hero_idx, y_hero), (skin_idx, y_skin)):
        if not lst: continue
        total = len(lst) * cw + (len(lst) - 1) * gap
        sx = WIDTH // 2 - total // 2
        for k, idx in enumerate(lst):
            cards[idx] = pygame.Rect(sx + k * (cw + gap), yy, cw, ch)
    return cards

def _back_button():
    return pygame.Rect(50, HEIGHT - 110, 190, 66)

def reset_game(difficulty_name=None):
    global PLAYER_SHEET, ENEMY_SHEET
    if PLAYER_SHEET is None:
        PLAYER_SHEET = load_sheet(os.path.join(SPRITE_DIR, "player_spritesheet.png"), BLUE)
    if ENEMY_SHEET is None:
        ENEMY_SHEET  = load_sheet(os.path.join(SPRITE_DIR, "enemy_spritesheet.png"), RED)
    
    cfg = DIFFICULTIES[difficulty_name] if difficulty_name else DIFFICULTIES["普通"]
    pcolor = SKINS[selected_skin]["color"]
    player = Fighter(200, GROUND_Y - 262, pcolor, is_ai=False)
    bot = Fighter(WIDTH - 350, GROUND_Y - 262, RED, is_ai=True, difficulty=cfg)
    
    player.sheet = SKIN_SHEETS.get(SKINS[selected_skin]["name"], PLAYER_SHEET)
    apply_hero_stats(player, SKINS[selected_skin]["name"], refill=True)
    bot.sheet = ENEMY_SHEET
    bot.facing_right = bot.x < player.x
    return player, bot, []

# ========== 全局状态 ==========
def _pause_items(): return ["继续游戏", "返回主菜单", "退出游戏"]
def _pause_menu_rects():
    w = int(WIDTH * 0.34); h = 64; gap = 22
    y = int(HEIGHT * 0.32)
    rects = []
    for i in range(3):
        r = pygame.Rect(0, 0, w, h); r.centerx = WIDTH // 2; r.top = y + i * (h + gap)
        rects.append(r)
    return rects

def _pause_vol_rect():
    r0 = _pause_menu_rects()[0]
    r = pygame.Rect(0, r0.bottom + 34, r0.width, 64)
    r.move_ip(WIDTH // 2 - r0.width // 2, 0)
    return r

def _pause_btn_rect():
    s = int(_us(20, 15)); return pygame.Rect(WIDTH - s - 6, 4, s, s)

def _over_back_btn():
    w, h = 300, 70; r = pygame.Rect(0, 0, w, h); r.center = (WIDTH // 2, HEIGHT // 2 + 180); return r

pause_sel = 0
quit_confirm = False    
_quit_confirm_t = -1000   
state = "menu"          
count_timer = 0; count_num = 3
selected_diff = "普通"

PLAYER_SHEET = load_sheet(os.path.join(SPRITE_DIR, "player_spritesheet.png"), BLUE)
ENEMY_SHEET = load_sheet(os.path.join(SPRITE_DIR, "enemy_spritesheet.png"), RED)
load_all_skins()

player, bot, waves = reset_game(selected_diff)
game_over = False; win_text = ""; ko_timer = 0
match_frames = MATCH_SECONDS * FPS
frame = 0

showcase = Fighter(0, GROUND_Y - 262, SKINS[selected_skin]["color"], is_ai=False)
showcase.sheet = SKIN_SHEETS.get(SKINS[selected_skin]["name"], PLAYER_SHEET)
showcase.scale_factor = 1.2  
showcase.name = SKINS[selected_skin]["name"]   

pygame.key.set_repeat()       
_esc_last = -100              
run = True
while run:
    shx = random.randint(-gshake[0], gshake[0]) if gshake[0] > 0 else 0
    shy = random.randint(-gshake[0], gshake[0]) if gshake[0] > 0 else 0
    if gshake[0] > 0: gshake[0] = max(0, gshake[0] - 1)

    if BG_IMAGE:
        screen.blit(BG_IMAGE, (shx // 2, shy // 2))
    else:
        screen.fill(BG)
        gy = GROUND_Y + shy
        pygame.draw.rect(screen, GROUND, (shx, gy, WIDTH, HEIGHT - gy))
        pygame.draw.line(screen, WHITE, (shx, gy), (WIDTH + shx, gy), 4)
    FX.update(); FX.draw(screen)
    mouse = pygame.mouse.get_pos()

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            run = False
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_ESCAPE, pygame.K_p):
                if frame - _esc_last < 6: continue     
                _esc_last = frame
                if state == "menu":
                    if not quit_confirm:
                        quit_confirm = True; _quit_confirm_t = frame   
                    elif frame - _quit_confirm_t < 90:
                        run = False                                    
                    else:
                        quit_confirm = True; _quit_confirm_t = frame    
                elif state == "battle" and not game_over:
                    state = "pause"; pause_sel = 0; quit_confirm = False
                elif state == "battle" and game_over:
                    state = "menu"; game_over = False; win_text = ""; quit_confirm = False
                elif state == "pause":
                    state = "battle"; quit_confirm = False     
                elif state in ("skin", "difficulty"):
                    state = "menu"; quit_confirm = False
                continue
            if state == "pause":
                if event.key in (pygame.K_UP, pygame.K_w): pause_sel = (pause_sel - 1) % 3; quit_confirm = False
                elif event.key in (pygame.K_DOWN, pygame.K_s): pause_sel = (pause_sel + 1) % 3; quit_confirm = False
                elif event.key in (pygame.K_LEFT, pygame.K_MINUS, pygame.K_KP_MINUS): set_volume(-0.1)
                elif event.key in (pygame.K_RIGHT, pygame.K_EQUALS, pygame.K_KP_PLUS, pygame.K_PLUS): set_volume(0.1)
                elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    if pause_sel == 0: state = "battle"; quit_confirm = False
                    elif pause_sel == 1: state = "menu"; quit_confirm = False
                    elif pause_sel == 2:
                        if not quit_confirm:
                            quit_confirm = True; _quit_confirm_t = frame   
                        elif frame - _quit_confirm_t < 90:
                            run = False                                     
                        else:
                            quit_confirm = True; _quit_confirm_t = frame
                continue
            if event.key == pygame.K_F11:
                FULLSCREEN = not FULLSCREEN
                if FULLSCREEN: screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
                else: screen = pygame.display.set_mode((1280, 720))
                WIDTH, HEIGHT = screen.get_size(); GROUND_Y = HEIGHT - 90
                load_background()
                player, bot, waves = reset_game(selected_diff)
                ko_timer = 0; match_frames = MATCH_SECONDS * FPS
                
            if state == "menu":
                if event.key in (pygame.K_RETURN, pygame.K_SPACE): state = "difficulty"; quit_confirm = False
                if event.key == pygame.K_s: state = "skin"; quit_confirm = False
            elif state == "skin":
                if event.key == pygame.K_ESCAPE: state = "menu"
            elif state == "difficulty":
                if event.key in (pygame.K_UP, pygame.K_LEFT):
                    i = DIFF_NAMES.index(selected_diff); selected_diff = DIFF_NAMES[(i - 1) % len(DIFF_NAMES)]
                if event.key in (pygame.K_DOWN, pygame.K_RIGHT):
                    i = DIFF_NAMES.index(selected_diff); selected_diff = DIFF_NAMES[(i + 1) % len(DIFF_NAMES)]
                for idx, nm in enumerate(DIFF_NAMES):
                    if event.key == pygame.K_1 + idx: selected_diff = nm
                if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                    player, bot, waves = reset_game(selected_diff)
                    game_over = False; win_text = ""; ko_timer = 0
                    match_frames = MATCH_SECONDS * FPS
                    state = "count"; count_timer = FPS; count_num = 3
                if event.key == pygame.K_ESCAPE: state = "menu"
                
            if state == "battle" and not game_over:
                if event.key == pygame.K_k: player.single_attack()
                if event.key == pygame.K_j: player.do_fullslash(waves)
                if event.key == pygame.K_i: player.do_slam()
                if event.key == pygame.K_l: player.try_ultimate(bot)
            if event.key == pygame.K_r:
                player, bot, waves = reset_game(selected_diff)
                game_over = False; win_text = ""; gshake[0] = 0; ko_timer = 0
                match_frames = MATCH_SECONDS * FPS; state = "menu"

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = event.pos
            if state == "menu":
                train, skin_btn = _menu_buttons()
                if train.collidepoint(pos): state = "difficulty"
                elif skin_btn.collidepoint(pos): state = "skin"
            elif state == "skin":
                cards = _skin_cards()
                for idx, r in enumerate(cards):
                    if r.collidepoint(pos):
                        selected_skin = idx
                        showcase.name = SKINS[selected_skin]["name"]
                        showcase.color = SKINS[selected_skin]["color"]
                        showcase.sheet = SKIN_SHEETS.get(SKINS[selected_skin]["name"], PLAYER_SHEET)
                        apply_hero_stats(showcase, showcase.name, refill=False)
                        showcase.scale_factor = 1.2
                if _back_button().collidepoint(pos): state = "menu"
            elif state == "difficulty":
                rects = _diff_buttons()
                for idx, nm in enumerate(DIFF_NAMES):
                    if rects[idx].collidepoint(pos): selected_diff = nm
                if _diff_start_button().collidepoint(pos):
                    player, bot, waves = reset_game(selected_diff)
                    game_over = False; win_text = ""; ko_timer = 0
                    match_frames = MATCH_SECONDS * FPS
                    state = "count"; count_timer = FPS; count_num = 3
                if _back_button().collidepoint(pos): state = "menu"
            elif state == "pause":
                rects = _pause_menu_rects()
                for i, r in enumerate(rects):
                    if r.collidepoint(pos):
                        if i == 0: state = "battle"; quit_confirm = False
                        elif i == 1: state = "menu"; quit_confirm = False
                        elif i == 2: run = False
            elif state == "battle" and not game_over:
                if _pause_btn_rect().collidepoint(pos):
                    state = "pause"; pause_sel = 0; quit_confirm = False

    active = state == "battle" and not game_over
    
    if player._extra_waves:
        waves.extend(player._extra_waves); player._extra_waves.clear()
    if bot._extra_waves:
        waves.extend(bot._extra_waves); bot._extra_waves.clear()

    player.update(bot, active, waves)
    bot.update(player, active, waves)
    if active:
        player.check_hit(bot)
        bot.check_hit(player)

    for w in waves[:]:
        w.update()
        target = bot if w.owner is player else player
        if isinstance(w, SlimeProjectile):
            if not w.has_hit and w.get_rect().colliderect(pygame.Rect(int(target.x), int(target.y), target.width, target.height)):
                w.has_hit = True; w.life = 0
                deal_damage(target, w.owner, w.dmg, 8, 20)
                target.add_pop("被定身!", PURPLE)
                target.frozen_timer = 120  # 定身 2 秒 (120 帧)
                FX.burst(w.x, w.y, 20, colors=[WHITE, PURPLE, (200,200,200)])
            if w.life <= 0 or w.x < 0 or w.x > WIDTH:
                if w in waves: waves.remove(w)
        elif isinstance(w, BreadProjectile):
            if not w.has_hit and w.get_rect().colliderect(pygame.Rect(int(target.x), int(target.y), target.width, target.height)):
                w.has_hit = True; w.life = 0
                deal_damage(target, w.owner, w.dmg, 15, 25)
                target.add_pop("好硬!", (100,80,60))
                FX.burst(w.x, w.y, 20, colors=[(40,30,20), (80,60,40)])
            if w.life <= 0 or w.x < 0 or w.x > WIDTH:
                if w in waves: waves.remove(w)
        elif isinstance(w, FullSlash):
            if not w.hit:
                deal_damage(target, w.owner, w.dmg, 14, 20, launch=False)
                w.hit = True
            if w.life <= 0: waves.remove(w)
        else:
            if w.get_rect().colliderect(pygame.Rect(int(target.x), int(target.y), target.width, target.height)):
                deal_damage(target, w.owner, w.dmg, 18, 22, launch=False); w.life = 0
            if w.life <= 0 or w.x < -200 or w.x > WIDTH + 200: waves.remove(w)

    if active:
        match_frames -= 1
        if match_frames <= 0:
            match_frames = 0; game_over = True
            if player.hp > bot.hp: win_text = "时间到·你赢了"
            elif bot.hp > player.hp: win_text = "时间到·AI获胜"
            else: win_text = "平局"
        elif player.dead or bot.dead:
            ko_timer += 1
            if ko_timer >= 50:
                game_over = True
                win_text = "AI获胜" if player.dead else "你赢了"

    if state in ("battle", "pause", "count") or game_over:
        player.draw(screen)
        bot.draw(screen)
        for w in waves: w.draw(screen)
    elif state in ("menu", "difficulty"):
        showcase.x = int(WIDTH * 0.22) - showcase.width // 2
        showcase.y = GROUND_Y - showcase.height
        showcase.facing_right = True
        showcase.anim_time += 1
        showcase.draw(screen)

    if state in ("battle", "pause", "count") or game_over:
        player.draw_hp_rage(screen, 40)
        bot.draw_hp_rage(screen, WIDTH - 40 - BAR_W, align_right=True)
        sec = max(0, (match_frames + FPS - 1) // FPS)
        tcol = YELLOW if sec > 10 else RED
        tstr = font_timer.render("%d" % sec, True, tcol)
        screen.blit(tstr, (WIDTH // 2 - tstr.get_width() // 2, 40))
        
        # 左上角：J键、I键、L奥义 CD
        def _cdtxt(cd, name):
            return name + " 就绪" if cd <= 0 else "%s %.1fs" % (name, cd / FPS)
        j_name = "J粘液" if player.name == "大包" else "J斩击"
        i_name = "I面包" if player.name == "大包" else "I重砸"
        l_name = "L冲锋" if player.name == "大包" else "L奥义"
        tip = font_lab.render(
            f"{_cdtxt(player.cd_full, j_name)}   {_cdtxt(player.cd_slam, i_name)}   {_cdtxt(player.cd_ult, l_name)}", 
            True, WHITE)
        screen.blit(tip, (44, BAR_TOP + BAR_H + RAGE_H + STA_H + 34))
        
        # 下方文字修改 & 上移
        tip2 = font_tip.render("空格跳跃 | K普攻 | J一技能 | I二技能 | L奥义", True, WHITE)
        screen.blit(tip2, (20, HEIGHT - 60))
        
        # AI难度位置上移，保持对齐
        dtxt = font_num.render("AI难度：" + selected_diff, True, DIFFICULTIES[selected_diff]["color"])
        screen.blit(dtxt, (WIDTH - dtxt.get_width() - 40, HEIGHT - 60))
        
        # 暂停按钮
        if state == "battle" and not game_over:
            pr = _pause_btn_rect()
            pygame.draw.rect(screen, GREY, pr, border_radius=5)
            pygame.draw.rect(screen, WHITE, pr, 2, border_radius=5)
            pygame.draw.line(screen, WHITE, (pr.centerx-5, pr.centery-8), (pr.centerx-5, pr.centery+8), 3)
            pygame.draw.line(screen, WHITE, (pr.centerx+5, pr.centery-8), (pr.centerx+5, pr.centery+8), 3)

    # ===== UI 各界面 =====
    if state == "menu":
        title = font_title.render("格斗之王", True, GOLD)
        glow = font_title.render("格斗之王", True, ORANGE)
        tx, ty = WIDTH // 2 - title.get_width() // 2, int(HEIGHT * 0.09)
        for ox, oy in ((-4, 0), (4, 0), (0, -4), (0, 4)): screen.blit(glow, (tx + ox, ty + oy))
        screen.blit(title, (tx, ty))
        
        train, skin_btn = _menu_buttons()
        draw_button(screen, train, "人机训练", font_mid, ORANGE, selected=True, hovered=train.collidepoint(mouse))
        draw_button(screen, skin_btn, "英雄", font_tip, CYAN, selected=False, hovered=skin_btn.collidepoint(mouse))
        hint = font_tip.render("回车/空格 = 人机训练   S = 英雄   鼠标点击操作", True, (200, 200, 200))
        screen.blit(hint, (WIDTH // 2 - hint.get_width() // 2, HEIGHT - 60))

    elif state == "skin":
        # 1. 标题改名为“英雄”，并且位置往上移（从 0.12 改到 0.08）
        title = font_big.render("英雄", True, GOLD)
        screen.blit(title, (WIDTH // 2 - title.get_width() // 2, int(HEIGHT * 0.0)))
        
        cards = _skin_cards()
        for idx, r in enumerate(cards):
            sk = SKINS[idx]; sel = (idx == selected_skin); hov = r.collidepoint(mouse)
            bgc = (60, 70, 95) if sel else (40, 44, 60)
            pygame.draw.rect(screen, bgc, r, border_radius=14)
            pygame.draw.rect(screen, YELLOW if sel else (WHITE if hov else GREY), r, 4 if sel else 2, border_radius=14)
            
            sk_sheet = SKIN_SHEETS.get(sk["name"], PLAYER_SHEET)
            img_to_draw = None
            if sk_sheet and sk_sheet.ok():
                frames = sk_sheet.rows.get("idle")
                if frames: img_to_draw = frames[0]
            
            if img_to_draw:
                w, h = img_to_draw.get_size()
                sc = 160 / max(w, h)
                img_to_draw = pygame.transform.smoothscale(img_to_draw, (int(w*sc), int(h*sc)))
                screen.blit(img_to_draw, (r.centerx - img_to_draw.get_width()//2, r.y + 20))
            
            def draw_t(txt, fnt, col, cx, cy):
                t = fnt.render(txt, True, col)
                bb = t.get_bounding_rect()
                if bb: screen.blit(t, (cx - (bb.x + bb.width//2), cy - (bb.y + bb.height//2)))
                else: screen.blit(t, (cx - t.get_width()//2, cy - t.get_height()//2))
                
            # 2. 缩小文字：把名字改用 font_lab (22号)，标签改用 font_num (26号)
            # 并且把名字的位置稍微往下挪了一点 (r.y + 200)，避免挡住脚
            draw_t(sk["name"], font_lab, WHITE, r.centerx, r.y + 195)
            draw_t(sk["tag"], font_num, GOLD if sel else (180, 180, 180), r.centerx, r.y + 235)
            if sel: draw_t("已选择", font_num, YELLOW, r.centerx, r.bottom - 25)
            
        draw_button(screen, _back_button(), "返回", font_mid_small, GREY, hovered=_back_button().collidepoint(mouse))
    elif state == "difficulty":
        title = font_big.render("人机训练", True, GOLD)
        screen.blit(title, (WIDTH // 2 - title.get_width() // 2, int(HEIGHT * 0.16)))
        sub = font_tip.render("选择 AI 难度", True, WHITE)
        screen.blit(sub, (WIDTH // 2 - sub.get_width() // 2, int(HEIGHT * 0.30)))
        rects = _diff_buttons()
        for idx, nm in enumerate(DIFF_NAMES):
            r = rects[idx]
            draw_button(screen, r, nm, font_mid_small, DIFFICULTIES[nm]["color"], selected=(nm == selected_diff), hovered=r.collidepoint(mouse))
        start = _diff_start_button()
        draw_button(screen, start, "开始训练", font_mid_small, ORANGE, selected=True, hovered=start.collidepoint(mouse))
        draw_button(screen, _back_button(), "返回", font_mid_small, GREY, hovered=_back_button().collidepoint(mouse))
        hint = font_tip.render("↑↓←→ / 数字1-4 选难度   回车/空格 开始训练", True, (200, 200, 200))
        screen.blit(hint, (WIDTH // 2 - hint.get_width() // 2, HEIGHT - 70))

    elif state == "count":
        num = font_big.render(str(count_num), True, WHITE)
        screen.blit(num, (WIDTH // 2 - num.get_width() // 2, HEIGHT // 2 - 100))
        count_timer -= 1
        if count_timer <= 0:
            count_num -= 1
            if count_num <= 0: state = "battle"; ko_timer = 0
            else: count_timer = FPS

    elif state == "pause":
        overlay = pygame.Surface((WIDTH, HEIGHT)); overlay.set_alpha(180); overlay.fill(BLACK)
        screen.blit(overlay, (0, 0))
        title = font_big.render("游戏暂停", True, WHITE)
        screen.blit(title, (WIDTH // 2 - title.get_width() // 2, int(HEIGHT * 0.15)))
        
        rects = _pause_menu_rects()
        items = _pause_items()
        for i, r in enumerate(rects):
            sel = (i == pause_sel)
            draw_button(screen, r, items[i], font_mid_small, ORANGE, selected=sel, hovered=r.collidepoint(mouse))
            
        vr = _pause_vol_rect()
        pygame.draw.rect(screen, GREY, vr, border_radius=10)
        pygame.draw.rect(screen, WHITE, vr, 2, border_radius=10)
        vol_t = font_mid_small.render("音量调节 (%d%%)" % int(BG_VOLUME * 100), True, WHITE)
        screen.blit(vol_t, (vr.centerx - vol_t.get_width() // 2, vr.centery - vol_t.get_height() // 2))
        
        if quit_confirm:
            warn = font_tip.render("再次点击退出游戏以确认", True, RED)
            screen.blit(warn, (WIDTH // 2 - warn.get_width() // 2, rects[-1].bottom + 20))

    if game_over:
        overlay = pygame.Surface((WIDTH, HEIGHT)); overlay.set_alpha(120); overlay.fill(BLACK)
        screen.blit(overlay, (0, 0))
        txt = font_big.render(win_text, True, YELLOW if "你赢了" in win_text else RED)
        sub = font_tip.render("按 R 返回菜单", True, WHITE)
        screen.blit(txt, (WIDTH // 2 - txt.get_width() // 2, HEIGHT // 2 - 170))
        
        box_w = sub.get_width() + 40
        box_h = sub.get_height() + 24
        box = pygame.Rect(WIDTH // 2 - box_w // 2, HEIGHT // 2 + 90 - box_h // 2, box_w, box_h)
        
        pygame.draw.rect(screen, (60, 60, 80), box, border_radius=10)
        pygame.draw.rect(screen, WHITE, box, 2, border_radius=10)
        screen.blit(sub, (box.centerx - sub.get_width() // 2, box.centery - sub.get_height() // 2))

    if gshake[0] > 6:
        flash = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        flash.fill((255, 40, 40, int(28 * gshake[0] / 16)))
        screen.blit(flash, (0, 0))

    pygame.display.flip()
    clock.tick(FPS)
    frame += 1
    if _TEST_FRAMES and frame >= _TEST_FRAMES: break

pygame.quit()
sys.exit()