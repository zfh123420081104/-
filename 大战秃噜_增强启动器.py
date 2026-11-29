# -*- coding: utf-8 -*-
"""增强版启动器：保留原始 大战秃噜.py 不变，在内存中应用战斗表现增强后运行。

将本文件放在 大战秃噜.py 同一目录，执行本文件启动增强版。
背景图可放在 backgrounds/、assets/ 或游戏根目录。
"""
import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SOURCE_PATH = os.path.join(BASE_DIR, "大战秃噜.py")


def replace_once(source, old, new, label):
    if old not in source:
        raise RuntimeError("增强补丁无法应用（源代码片段未找到）：" + label)
    return source.replace(old, new, 1)


def enhanced_source(source):
    # 让 backgrounds/ 成为专用背景图目录，原有根目录和 assets/ 仍然有效。
    source = replace_once(
        source,
        'for folder in (".", "assets"):',
        'for folder in (".", "assets", "backgrounds"):',
        "背景图目录",
    )

    # 普攻仍然由玩家每次按 K 逐���触发；每一段只播放攻击帧序列中对应的一截，
    # 并按该段自身时长推进，不会把整套攻击帧一次性播完。
    source = replace_once(
        source,
        '''            if action == "attack": idx = min(len(seq)-1, (3-self.attack_stage)*max(1,len(seq)//3)+self.anim_time//3 % max(1,len(seq)//3))
            elif action == "jump": idx = min(len(seq)-1, self.jump_anim_time//5); self.jump_anim_time += 1
            else: idx = (self.anim_time//7) % len(seq)
            img = pygame.transform.smoothscale(seq[idx], (self.w+45,self.h+25))''',
        '''            if action == "attack":
                chunk = max(1, len(seq)//3)
                start = min(len(seq)-1, (self.attack_stage-1)*chunk)
                end = len(seq) if self.attack_stage == 3 else min(len(seq), start+chunk)
                clip = seq[start:end] or seq
                duration = (24,27,34)[self.attack_stage-1]
                frame = clip[min(len(clip)-1, self.anim_time*len(clip)//max(1,duration))]
            elif action == "jump":
                frame = seq[min(len(seq)-1, self.jump_anim_time//5)]
                self.jump_anim_time += 1
            else:
                frame = seq[(self.anim_time//7) % len(seq)]
            img = pygame.transform.smoothscale(frame, (self.w+45,self.h+25))''',
        "普攻分段动画",
    )

    # 没有跳跃帧图时，使用随上升/下落速度变化的姿势，而不是静止的空中造型。
    source = replace_once(
        source,
        '''            body_y = self.y + (18 if not self.grounded else 0)
            pygame.draw.ellipse(surface, self.color, (self.x+15,body_y+45,70,100))
            pygame.draw.circle(surface, (245,205,160), (int(self.x+50),int(body_y+28)), 27)
            leg_y = body_y+140 if self.grounded else body_y+135
            pygame.draw.line(surface, BLACK, (self.x+35,leg_y),(self.x+25,body_y+205),12)
            pygame.draw.line(surface, BLACK, (self.x+65,leg_y),(self.x+78,body_y+195),12)
            if not self.grounded:
                pygame.draw.line(surface, self.color,(self.x+50,body_y+90),(self.x+50+self.facing*58,body_y+62),14)''',
        '''            airborne = not self.grounded
            phase = math.sin(self.jump_anim_time * 0.38) if airborne else 0
            body_y = self.y + (12 + int(abs(phase)*5) if airborne else 0)
            pygame.draw.ellipse(surface, self.color, (self.x+15,body_y+45,70,100))
            pygame.draw.circle(surface, (245,205,160), (int(self.x+50),int(body_y+28)), 27)
            if airborne:
                kick = int(phase*18)
                pygame.draw.line(surface, BLACK, (self.x+38,body_y+135),(self.x+18-kick,body_y+190),12)
                pygame.draw.line(surface, BLACK, (self.x+63,body_y+135),(self.x+83+kick,body_y+180),12)
                arm_y = int(65 + phase*10)
                pygame.draw.line(surface, self.color,(self.x+50,body_y+90),(self.x+50+self.facing*58,body_y+arm_y),14)
                pygame.draw.line(surface, self.color,(self.x+48,body_y+92),(self.x-self.facing*22,body_y+75),12)
                self.jump_anim_time += 1
            else:
                pygame.draw.line(surface, BLACK, (self.x+35,body_y+140),(self.x+25,body_y+205),12)
                pygame.draw.line(surface, BLACK, (self.x+65,body_y+140),(self.x+78,body_y+195),12)''',
        "大包程序化跳跃姿态",
    )

    # 原程序没有背景音乐素材；生成轻量循环氛围音，让暂停菜单的音乐滑块真正生效。
    source = replace_once(
        source,
        "def collect_backgrounds():",
        '''# 由程序合成的循环背景音，不依赖额外音频文件。
MUSIC_SOUND = make_tone(110, 2.0, volume=0.16, noise=0.03)
if MUSIC_SOUND:
    try:
        MUSIC_SOUND.set_volume(BG_VOLUME)
        MUSIC_SOUND.play(-1)
    except pygame.error:
        MUSIC_SOUND = None

def collect_backgrounds():''',
        "循环背景音乐",
    )

    # 拖动音乐滑块时立即更新正在播放的循环音轨；音效音量继续由 play_sfx 实时读取。
    source = replace_once(
        source,
        '''    if which=="bg": BG_VOLUME=value
    else: SFX_VOLUME=value''',
        '''    if which=="bg":
        BG_VOLUME=value
        if MUSIC_SOUND:
            try: MUSIC_SOUND.set_volume(BG_VOLUME)
            except pygame.error: pass
    else:
        SFX_VOLUME=value''',
        "暂停菜单音乐音量",
    )

    # 完美格挡成功后给出明确视觉提示，提示玩家按 J 释放追击。
    source = replace_once(
        source,
        '''        text(screen,"雨之奚流 完美格挡后按 J 释放追击",(WIDTH//2,90),CYAN,F_SMALL,True)''',
        '''        text(screen,"雨之奚流 完美格挡后按 J 释放追击",(WIDTH//2,90),CYAN,F_SMALL,True)
        if player.parry_skill_ready:
            text(screen,"完美格挡！按 J 追击",(WIDTH//2,130),GOLD,F_MED,True)''',
        "完美格挡提示",
    )
    return source


if not os.path.isfile(SOURCE_PATH):
    raise SystemExit("找不到原始游戏文件：" + SOURCE_PATH)

with open(SOURCE_PATH, "r", encoding="utf-8") as source_file:
    original = source_file.read()

# 仅执行经过内存补丁处理的副本；不会写回或修改原始 大战秃噜.py。
code = enhanced_source(original)
os.chdir(BASE_DIR)
exec(compile(code, SOURCE_PATH, "exec"), {"__name__": "__main__", "__file__": SOURCE_PATH})
