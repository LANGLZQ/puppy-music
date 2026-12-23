"""小狗音乐核心：纯标准库合成、音序、导出与音频编辑。无广告无捆绑。"""
import json, math, os, random, shutil, struct, subprocess, tempfile, wave
from pathlib import Path

VERSION = "1.5.0"
SAMPLE_RATE = 44100
STEPS = 16
SCALES = {
    "major": [0, 2, 4, 5, 7, 9, 11],
    "minor": [0, 2, 3, 5, 7, 8, 10],
    "pentatonic": [0, 2, 4, 7, 9],          # 五声音阶（中国风常用）
    "minor_pentatonic": [0, 3, 5, 7, 10],
    "dorian": [0, 2, 3, 5, 7, 9, 10],
}
SCALE_NAMES = {"major": "大调", "minor": "小调", "pentatonic": "五声音阶",
               "minor_pentatonic": "小调五声", "dorian": "多利亚"}
WAVEFORMS = ("sine", "square", "triangle", "sawtooth")
NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
DRUMS = ("kick", "snare", "hat")
# v1.4 效果预设（学 LMMS FX Mixer 预设 / Audacity 效果预设）：命名整套 EQ/混响/延迟，可再微调
FX_PRESETS = {
    "dry": {"name": "干声清爽", "reverb": 0.0, "delay": 0.0, "eq_low": 0.0, "eq_mid": 0.0, "eq_high": 0.0, "normalize": True},
    "warm_hall": {"name": "温暖大厅", "reverb": 0.38, "delay": 0.08, "eq_low": 2.0, "eq_mid": -1.0, "eq_high": -1.5, "normalize": True},
    "bright_pop": {"name": "明亮流行", "reverb": 0.16, "delay": 0.14, "eq_low": 1.5, "eq_mid": 0.5, "eq_high": 3.0, "normalize": True},
    "echo_stage": {"name": "舞台回声", "reverb": 0.28, "delay": 0.32, "eq_low": 0.0, "eq_mid": 1.0, "eq_high": 1.0, "normalize": True},
    "lofi_tape": {"name": "Lo-fi 磁带", "reverb": 0.22, "delay": 0.10, "eq_low": 2.5, "eq_mid": -0.5, "eq_high": -4.0, "normalize": True},
    "bass_boost": {"name": "低音增强", "reverb": 0.10, "delay": 0.05, "eq_low": 6.0, "eq_mid": -1.0, "eq_high": 0.5, "normalize": True},
    "airy": {"name": "空灵通透", "reverb": 0.45, "delay": 0.20, "eq_low": -2.0, "eq_mid": 0.0, "eq_high": 4.0, "normalize": True},
    "intimate_room": {"name": "亲密小房间", "reverb": 0.12, "delay": 0.04, "eq_low": 1.0, "eq_mid": 1.5, "eq_high": -0.5, "normalize": True},
}
PAN_DEFAULTS = {"melody": 0.0, "bass": 0.0, "pad": -0.2, "drums": 0.15, "click": 0.0}


def _finite(value, label):
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} 必须是数字")
    if not math.isfinite(v):
        raise ValueError(f"{label} 不能是无穷/NaN")
    return v


def _check_range(value, lo, hi, label):
    v = _finite(value, label)
    if not lo <= v <= hi:
        raise ValueError(f"{label} 要在 {lo} 到 {hi} 之间（收到 {v}）")
    return v


def _sanitize_samples(samples):
    """非有限采样清零，防溢出/爆音写入 WAV。"""
    return [v if isinstance(v, (int, float)) and math.isfinite(v) else 0.0 for v in samples]


def _safe_prefix(prefix):
    """分轨文件名前缀防路径穿越：只留安全字符，拒绝 .. 与路径分隔符。"""
    name = str(prefix or "song").strip()
    if not name or name in (".", "..") or "/" in name or "\\" in name or ".." in name:
        raise ValueError("文件名前缀不能包含路径或 ..")
    safe = "".join(ch if (ch.isalnum() or ch in "-_") else "-" for ch in name)[:60].strip("-")
    return safe or "song"


def midi_freq(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def note_name(midi):
    return f"{NOTE_NAMES[midi % 12]}{midi // 12 - 1}"


def scale_notes(root=60, scale="major", octaves=2):
    iv = SCALES[scale]
    return [root + 12 * o + i for o in range(octaves) for i in iv] + [root + 12 * octaves]


def empty_pattern(name="A"):
    """一个 pattern = 一小节 16 步（学 FL/LMMS 的 pattern 积木）。含音长/力度（钢琴卷帘）。"""
    return {"name": name, "melody": [None] * STEPS, "bass": [None] * STEPS,
            "pad": [None] * STEPS, "drums": {d: [False] * STEPS for d in DRUMS},
            "lengths": {t: [1] * STEPS for t in ("melody", "bass", "pad")},
            "velocity": {t: [0.8] * STEPS for t in ("melody", "bass", "pad")},
            # 每步和弦音程（相对 pad 根音）；None=默认大三和弦，伴奏生成会按音阶写大小三和弦/单音琶音
            "chord_intervals": [None] * STEPS}


def new_project(bpm=120, root=60, scale="major", waveform="triangle"):
    pat = empty_pattern("A")
    return {
        "version": VERSION, "bpm": bpm, "root": root, "scale": scale,
        "waveform": waveform, "volume": 0.9, "bars": 4, "swing": 0.0,
        "fx": {"reverb": 0.18, "delay": 0.12, "eq_low": 0.0, "eq_mid": 0.0,
               "eq_high": 0.0, "normalize": True},
        "synth": {"detune": 6.0, "sub": 0.25, "cutoff": 8000.0,
                  "attack": 0.01, "decay": 0.08, "sustain": 0.65, "release": 0.12},
        "mixer": {"melody": 1.0, "bass": 1.0, "pad": 1.0, "drums": 1.0},
        "pan": dict(PAN_DEFAULTS),  # v1.4 立体声声像 -1左..1右（学 Ardour/FL 混音台）
        "fx_preset": "custom",
        "instrument": "electric_piano",
        "sample": {"path": "", "root": 60},   # 用户 WAV 采样音色（学 BandLab Sampler 简化版）
        "metronome": {"enabled": False, "count_in_bars": 0, "volume": 0.5},
        # 自动化包络（学 FL Automation Clips/Cakewalk 自动化轨）：轨名 -> [[小节,增益],...] 线性插值
        "automation": {"master": [], "melody": [], "bass": [], "pad": [], "drums": []},
        "lyrics": [],  # 歌词轨：一小节一行（学歌词轨/LRC 同步歌词）
        "melody": pat["melody"], "bass": pat["bass"], "pad": pat["pad"],
        "drums": pat["drums"],
        "patterns": [pat], "arrangement": [0, 0, 0, 0],
    }


def _validate_pattern(pat, idx=0):
    base = empty_pattern(chr(65 + idx % 26))
    if isinstance(pat, dict):
        for k in base:
            if k in pat:
                base[k] = pat[k]
    base["name"] = str(base["name"])[:12] or chr(65 + idx % 26)
    for track in ("melody", "bass", "pad"):
        seq = list(base[track])[:STEPS] + [None] * STEPS
        base[track] = [None if n is None else max(0, min(127, int(n))) for n in seq[:STEPS]]
        lens = list((base.get("lengths") or {}).get(track, []))[:STEPS] + [1] * STEPS
        vels = list((base.get("velocity") or {}).get(track, []))[:STEPS] + [0.8] * STEPS
        base.setdefault("lengths", {})[track] = [max(1, min(STEPS, int(x))) for x in lens[:STEPS]]
        base.setdefault("velocity", {})[track] = [max(0.05, min(1.0, float(x))) for x in vels[:STEPS]]
    ivs = list(base.get("chord_intervals") or [])[:STEPS] + [None] * STEPS
    clean_ivs = []
    for iv in ivs[:STEPS]:
        if iv is None:
            clean_ivs.append(None)
        else:
            clean_ivs.append([max(-12, min(24, int(x))) for x in list(iv)[:6]] or [0])
    base["chord_intervals"] = clean_ivs
    drums = base.get("drums") or {}
    base["drums"] = {d: [bool(x) for x in (list(drums.get(d, [])) + [False] * STEPS)[:STEPS]]
                     for d in DRUMS}
    return base


def validate_project(p):
    if not isinstance(p, dict):
        raise ValueError("工程格式不对：不是对象")
    q = new_project()
    q.update({k: p[k] for k in q if k in p})
    if not (30 <= q["bpm"] <= 300):
        raise ValueError("BPM 要在 30-300 之间")
    if q["scale"] not in SCALES:
        raise ValueError(f"未知音阶：{q['scale']}")
    if q["waveform"] not in WAVEFORMS:
        raise ValueError(f"未知波形：{q['waveform']}")
    q["root"] = max(24, min(96, int(q["root"])))
    q["bars"] = max(1, min(64, int(q["bars"])))
    q["volume"] = max(0.0, min(1.5, float(q["volume"])))
    q["swing"] = max(0.0, min(0.6, float(q.get("swing", 0.0))))
    fx = dict(new_project()["fx"]); fx.update(p.get("fx") or {})
    q["fx"] = {"reverb": max(0.0, min(1.0, float(fx["reverb"]))),
               "delay": max(0.0, min(1.0, float(fx["delay"]))),
               "eq_low": max(-12.0, min(12.0, float(fx["eq_low"]))),
               "eq_mid": max(-12.0, min(12.0, float(fx["eq_mid"]))),
               "eq_high": max(-12.0, min(12.0, float(fx["eq_high"]))),
               "normalize": bool(fx["normalize"])}
    syn = dict(new_project()["synth"]); syn.update(p.get("synth") or {})
    q["synth"] = {"detune": max(0.0, min(50.0, float(syn["detune"]))),
                  "sub": max(0.0, min(1.0, float(syn["sub"]))),
                  "cutoff": max(200.0, min(18000.0, float(syn["cutoff"]))),
                  "attack": max(0.001, min(1.0, float(syn.get("attack", 0.01)))),
                  "decay": max(0.01, min(2.0, float(syn.get("decay", 0.08)))),
                  "sustain": max(0.0, min(1.0, float(syn.get("sustain", 0.65)))),
                  "release": max(0.01, min(2.0, float(syn.get("release", 0.12))))}
    if q.get("instrument") not in INSTRUMENTS:
        q["instrument"] = "electric_piano"
    smp = dict(new_project()["sample"]); smp.update(p.get("sample") or {})
    q["sample"] = {"path": str(smp.get("path") or "")[:500],
                   "root": max(0, min(127, int(smp.get("root", 60))))}
    met = dict(new_project()["metronome"]); met.update(p.get("metronome") or {})
    q["metronome"] = {"enabled": bool(met.get("enabled")),
                      "count_in_bars": max(0, min(4, int(met.get("count_in_bars", 0)))),
                      "volume": max(0.0, min(1.0, float(met.get("volume", 0.5))))}
    auto_in = p.get("automation") or {}
    q["automation"] = {}
    for track in ("master", "melody", "bass", "pad", "drums"):
        pts = []
        for pt in list(auto_in.get(track) or [])[:128]:
            try:
                bar, gain = float(pt[0]), float(pt[1])
            except (TypeError, ValueError, IndexError):
                raise ValueError(f"自动化点格式不对：{pt}（应为 [小节, 增益]）")
            pts.append([max(0.0, min(64.0, bar)), max(0.0, min(2.0, gain))])
        q["automation"][track] = sorted(pts)
    mix = dict(new_project()["mixer"]); mix.update(p.get("mixer") or {})
    q["mixer"] = {k: max(0.0, min(1.5, float(mix[k]))) for k in mix}
    pan_in = dict(PAN_DEFAULTS); pan_in.update(p.get("pan") or {})
    q["pan"] = {k: _check_range(pan_in[k], -1.0, 1.0, f"声像 {k}") for k in PAN_DEFAULTS}
    q["fx_preset"] = q.get("fx_preset") if q.get("fx_preset") in FX_PRESETS or q.get("fx_preset") == "custom" else "custom"
    # 多 pattern 编排（v1.1）；旧工程无 patterns 时用顶层旋律/鼓点拼出 pattern A，向后兼容
    raw_pats = p.get("patterns") if isinstance(p, dict) else None
    if raw_pats:
        q["patterns"] = [_validate_pattern(pat, i) for i, pat in enumerate(list(raw_pats)[:16])]
    else:
        legacy = {"name": "A", "melody": q["melody"], "bass": q["bass"], "pad": q["pad"],
                  "drums": q["drums"]}
        q["patterns"] = [_validate_pattern(legacy, 0)]
    arr = p.get("arrangement") if isinstance(p, dict) else None
    if arr:
        q["arrangement"] = [max(0, min(len(q["patterns"]) - 1, int(i))) for i in list(arr)[:64]]
        q["bars"] = len(q["arrangement"])
    else:
        q["arrangement"] = [0] * q["bars"]
    lyr = p.get("lyrics") or []
    if isinstance(lyr, str):
        lyr = lyr.splitlines()
    q["lyrics"] = [str(x)[:200] for x in list(lyr)[:len(q["arrangement"])]]
    q["lyrics"] += [""] * (len(q["arrangement"]) - len(q["lyrics"]))
    # 顶层字段镜像 pattern A，旧代码/GUI 网格继续可用
    first = q["patterns"][0]
    q["melody"], q["bass"], q["pad"], q["drums"] = (first["melody"], first["bass"],
                                                    first["pad"], first["drums"])
    q["version"] = VERSION
    return q


# ---------- 多 pattern 编排（学 FL Playlist / LMMS Song Editor / Ableton Clips） ----------
def sync_top(p):
    """把顶层 melody/bass/pad/drums 写回 pattern A（GUI 网格编辑后调用）。"""
    p = validate_project(p) if "patterns" not in p else p
    first = p["patterns"][0]
    first["melody"], first["bass"], first["pad"], first["drums"] = (
        p["melody"], p["bass"], p["pad"], p["drums"])
    return p


def add_pattern(p, clone_from=None):
    p = validate_project(p)
    if len(p["patterns"]) >= 16:
        raise ValueError("最多 16 个 pattern")
    import copy as _copy
    pat = _copy.deepcopy(p["patterns"][clone_from]) if clone_from is not None else empty_pattern()
    pat["name"] = chr(65 + len(p["patterns"]) % 26)
    p["patterns"].append(pat)
    return validate_project(p)


def delete_pattern(p, idx):
    p = validate_project(p)
    if len(p["patterns"]) <= 1:
        raise ValueError("至少保留一个 pattern")
    if not 0 <= idx < len(p["patterns"]):
        raise ValueError("pattern 编号不对")
    del p["patterns"][idx]
    p["arrangement"] = [i if i < idx else max(0, i - 1) for i in p["arrangement"]]
    return validate_project(p)


def set_arrangement(p, arrangement):
    """arrangement: pattern 编号列表，如 [0,0,1,0]；也接受 'A A B A' 字符串。"""
    p = validate_project(p)
    if isinstance(arrangement, str):
        toks = arrangement.replace(",", " ").split()
        if not toks:
            raise ValueError("编排不能为空")
        idxs = []
        for t in toks:
            if t.isdigit():
                idxs.append(int(t))
            elif len(t) == 1 and t.isalpha():
                idxs.append(ord(t.upper()) - 65)
            else:
                raise ValueError(f"编排写法不对：{t}（用 A B C 或数字，空格分隔）")
        arrangement = idxs
    arrangement = list(arrangement)
    if not arrangement:
        raise ValueError("编排不能为空")
    if any(not 0 <= int(i) < len(p["patterns"]) for i in arrangement):
        raise ValueError(f"编排引用了不存在的 pattern（现有 {len(p['patterns'])} 个：A 起）")
    p["arrangement"] = [int(i) for i in arrangement[:64]]
    p["bars"] = len(p["arrangement"])
    return validate_project(p)


def arrangement_text(p):
    p = validate_project(p)
    return " ".join(chr(65 + i) for i in p["arrangement"])


def make_song_structure(p):
    """一键整曲结构（学 GarageBand 段落/BandLab 模板）：前奏→主歌→副歌→主歌→副歌→尾奏。
    由当前 pattern A 派生 B=前奏(去鼓稀疏) C=副歌(旋律升八度感+鼓加密) D=尾奏(只留 pad/bass)。"""
    import copy as _copy
    p = validate_project(p)
    base = _copy.deepcopy(p["patterns"][0]); base["name"] = "A"
    intro = _copy.deepcopy(base); intro["name"] = "B"
    intro["drums"] = {d: [False] * STEPS for d in DRUMS}
    intro["melody"] = [n if s % 4 == 0 else None for s, n in enumerate(intro["melody"])]
    chorus = _copy.deepcopy(base); chorus["name"] = "C"
    chorus["melody"] = [None if n is None else min(127, n + 12) for n in chorus["melody"]]
    chorus["drums"]["hat"] = [True] * STEPS
    chorus["drums"]["kick"] = [s % 4 in (0, 2) or chorus["drums"]["kick"][s] for s in range(STEPS)]
    outro = _copy.deepcopy(base); outro["name"] = "D"
    outro["melody"] = [None] * STEPS
    outro["drums"] = {d: [False] * STEPS for d in DRUMS}
    p["patterns"] = [base, intro, chorus, outro]
    # B 前奏 A 主歌 C 副歌 A 主歌 C 副歌 D 尾奏（每段 2 小节，共 12 小节）
    p["arrangement"] = [1, 1, 0, 0, 2, 2, 0, 0, 2, 2, 3, 3]
    p["bars"] = len(p["arrangement"])
    return validate_project(p)


def set_note(p, pattern_idx, track, step, midi, length=1, velocity=0.8):
    """钢琴卷帘写音：指定 pattern/轨道/步的音高、音长(步)、力度。midi=None 删除。"""
    p = validate_project(p)
    if track not in ("melody", "bass", "pad"):
        raise ValueError(f"未知轨道：{track}")
    if not 0 <= pattern_idx < len(p["patterns"]) or not 0 <= step < STEPS:
        raise ValueError("pattern 或步数不对")
    pat = p["patterns"][pattern_idx]
    pat[track][step] = None if midi is None else max(0, min(127, int(midi)))
    pat["lengths"][track][step] = max(1, min(STEPS - step, int(length)))
    pat["velocity"][track][step] = max(0.05, min(1.0, float(velocity)))
    return validate_project(p)


def transpose_pattern(p, pattern_idx, semitones, track=None):
    """移调整个 pattern，或只移调一轨（track=melody/bass/pad，v1.4 钢琴卷帘）。"""
    semitones = int(_check_range(semitones, -24, 24, "移调半音数"))
    if track is not None and track not in ("melody", "bass", "pad"):
        raise ValueError(f"未知轨道：{track}")
    p = validate_project(p)
    if not 0 <= pattern_idx < len(p["patterns"]):
        raise ValueError("pattern 编号不对")
    pat = p["patterns"][pattern_idx]
    for track in ((track,) if track else ("melody", "bass", "pad")):
        pat[track] = [None if n is None else max(0, min(127, n + semitones)) for n in pat[track]]
    return validate_project(p)


def save_project(p, path):
    Path(path).write_text(json.dumps(validate_project(p), ensure_ascii=False, indent=1),
                          encoding="utf-8")
    return str(path)


def load_project(path):
    return validate_project(json.loads(Path(path).read_text(encoding="utf-8")))


# ---------- 合成 ----------
def _wave(kind, phase):
    x = phase % 1.0
    if kind == "sine":
        return math.sin(2 * math.pi * x)
    if kind == "square":
        return 0.6 if x < 0.5 else -0.6
    if kind == "sawtooth":
        return 2 * x - 1
    return 4 * abs(x - 0.5) - 1  # triangle


def adsr(i, n, a=0.01, d=0.08, s=0.65, r=0.12, sr=SAMPLE_RATE):
    t = i / sr
    total = n / sr
    if t < a:
        return t / a
    if t < a + d:
        return 1 - (1 - s) * (t - a) / d
    if t > total - r:
        return max(0.0, s * (total - t) / r)
    return s


def synth_note(midi, seconds, waveform="triangle", velocity=0.8, sr=SAMPLE_RATE,
               detune=0.0, sub=0.0, cutoff=18000.0, adsr_params=None):
    """双振荡器失谐 + 次低音正弦 + 一阶低通（学 LMMS TripleOscillator 的简化版）。"""
    n = max(1, int(seconds * sr))
    f = midi_freq(midi)
    f2 = f * 2 ** (detune / 1200.0)
    alpha = 1.0 - math.exp(-2 * math.pi * min(cutoff, sr / 2) / sr)
    norm = 1.0 / (1.0 + (0.5 if detune else 0.0) + sub)
    out, lp = [], 0.0
    for i in range(n):
        v = _wave(waveform, f * i / sr)
        if detune:
            v += 0.5 * _wave(waveform, f2 * i / sr)
        if sub:
            v += sub * math.sin(math.pi * f * i / sr)  # 低八度
        lp += alpha * (v * norm - lp)
        a_, d_, s_, r_ = adsr_params or (0.01, 0.08, 0.65, 0.12)
        out.append(velocity * adsr(i, n, a_, d_, s_, r_, sr=sr) * lp)
    return out


def synth_drum(kind, sr=SAMPLE_RATE, seed=7):
    rng = random.Random(seed + hash(kind) % 997)
    if kind == "kick":
        n = int(0.25 * sr)
        out, phase = [], 0.0
        for i in range(n):
            f = 45 + 105 * math.exp(-i / (0.03 * sr))
            phase += f / sr
            out.append(0.95 * math.exp(-i / (0.09 * sr)) * math.sin(2 * math.pi * phase))
        return out
    if kind == "snare":
        n = int(0.18 * sr)
        return [0.7 * math.exp(-i / (0.05 * sr)) *
                (0.7 * rng.uniform(-1, 1) + 0.3 * math.sin(2 * math.pi * 190 * i / sr))
                for i in range(n)]
    n = int(0.06 * sr)  # hat：高通感噪声（差分）
    prev, out = 0.0, []
    for i in range(n):
        v = rng.uniform(-1, 1)
        out.append(0.45 * math.exp(-i / (0.02 * sr)) * (v - prev))
        prev = v
    return out


def step_seconds(bpm):
    return 60.0 / bpm / 4  # 16 分音符


def automation_gain(points, bar):
    """自动化包络在某小节位置的增益（线性插值，两端钳住）。无点=1.0。"""
    if not points:
        return 1.0
    if bar <= points[0][0]:
        return points[0][1]
    if bar >= points[-1][0]:
        return points[-1][1]
    for (b0, g0), (b1, g1) in zip(points, points[1:]):
        if b0 <= bar <= b1:
            return g0 if b1 == b0 else g0 + (g1 - g0) * (bar - b0) / (b1 - b0)
    return 1.0


def set_automation(p, track, points):
    """设某轨自动化包络：points=[[小节,增益],...]，空列表清除。学 FL Automation Clips。"""
    if track not in ("master", "melody", "bass", "pad", "drums"):
        raise ValueError(f"未知自动化轨道：{track}")
    p = validate_project(p)
    p["automation"][track] = [list(pt) for pt in points]
    return validate_project(p)


def apply_automation_preset(p, name, track="master"):
    """一键自动化预设：fade-in 淡入 / fade-out 淡出 / swell 先弱后强 / chorus 副歌抬升 / clear 清除。"""
    p = validate_project(p)
    bars = len(p["arrangement"])
    presets = {
        "fade-in": [[0, 0.15], [min(2, bars), 1.0]],
        "fade-out": [[max(0, bars - 2), 1.0], [bars, 0.1]],
        "swell": [[0, 0.5], [bars / 2, 1.15], [bars, 0.7]],
        "chorus": [[0, 0.8], [min(4, bars), 1.2], [bars, 0.9]],
        "clear": [],
    }
    if name not in presets:
        raise ValueError(f"未知自动化预设：{name}（可选 {'/'.join(presets)}）")
    return set_automation(p, track, presets[name])


AUTOMATION_PRESETS = ("fade-in", "fade-out", "swell", "chorus", "clear")


def synth_click(accent=False, sr=SAMPLE_RATE):
    """节拍器咔哒声：首拍高音重音（学 GarageBand 节拍器/倒数）。"""
    f = 2000.0 if accent else 1400.0
    n = int(0.045 * sr)
    return [(0.7 if accent else 0.5) * math.exp(-i / (0.012 * sr)) *
            math.sin(2 * math.pi * f * i / sr) for i in range(n)]


def metronome_samples(bpm=120, bars=4, beats_per_bar=4, volume=0.5, sr=SAMPLE_RATE):
    """独立节拍器轨：每拍一咔哒、每小节首拍重音。"""
    if not (30 <= bpm <= 300):
        raise ValueError("BPM 要在 30-300 之间")
    beat = 60.0 / bpm
    buf = [0.0] * int(beat * beats_per_bar * bars * sr)
    for bar in range(bars):
        for b in range(beats_per_bar):
            start = int((bar * beats_per_bar + b) * beat * sr)
            for i, v in enumerate(synth_click(b == 0, sr)):
                if start + i < len(buf):
                    buf[start + i] += v * volume
    return buf


def export_metronome(path, bpm=120, bars=4, volume=0.5):
    return write_wav(metronome_samples(bpm, bars, volume=volume), path)


_SAMPLE_CACHE = {}


def _load_sample(path):
    fp = Path(path)
    if not fp.exists():
        raise ValueError(f"采样文件不存在：{path}（工程里记的是路径，换电脑要重新选采样 WAV）")
    key = (str(fp.resolve()), fp.stat().st_mtime, fp.stat().st_size)
    if key not in _SAMPLE_CACHE:
        samples, sr = read_wav(fp)
        if sr != SAMPLE_RATE:  # 简单重采样到工程采样率
            n = int(len(samples) * SAMPLE_RATE / sr)
            samples = [samples[min(len(samples) - 1, int(i * sr / SAMPLE_RATE))]
                       for i in range(n)]
        if not samples or max(abs(v) for v in samples) < 1e-4:
            raise ValueError(f"采样文件是静音或为空：{path}")
        _SAMPLE_CACHE.clear()
        _SAMPLE_CACHE[key] = samples
    return _SAMPLE_CACHE[key]


def synth_sample_note(sample, root_midi, midi, seconds, velocity=0.8, sr=SAMPLE_RATE):
    """采样音色：按音高差变速重采样播放用户 WAV（学 BandLab Sampler 简化版，变调也变长）。"""
    factor = 2 ** ((midi - root_midi) / 12)
    n = min(int(seconds * sr), int(len(sample) / factor), int(2.5 * sr))
    if n <= 0:
        return []
    out = []
    for i in range(n):
        pos = i * factor
        j = int(pos); frac = pos - j
        a = sample[j]; b = sample[j + 1] if j + 1 < len(sample) else a
        fade = min(1.0, (n - i) / max(1, int(0.01 * sr)))  # 尾部淡出防咔哒
        out.append(velocity * fade * (a + (b - a) * frac))
    peak = max((abs(v) for v in out), default=0)
    if peak > 0.9:
        out = [v * 0.9 / peak for v in out]
    return out


def set_sample(p, path, root=60):
    """把用户 WAV 设为旋律采样音色；path 为空则清除、回到合成音色。"""
    p = validate_project(p)
    if path:
        _load_sample(path)  # 先校验，坏文件立刻诚实报错
    p["sample"] = {"path": str(path or ""), "root": int(root)}
    return validate_project(p)


TRACKS = ("melody", "bass", "pad", "drums")


def _render_tracks(p, sr=SAMPLE_RATE):
    """分轨渲染（干声、含混音台/自动化/倒数与节拍器），返回 {轨名: samples}。
    导出分轨与整曲混音共用，保证分轨与整曲时间对齐。"""
    p = validate_project(p)
    step = step_seconds(p["bpm"])
    count_bars = p["metronome"]["count_in_bars"]
    total_bars = count_bars + len(p["arrangement"])
    tail = int(sr * (1.2 if p["fx"]["reverb"] > 0.01 or p["fx"]["delay"] > 0.01 else 0.25))
    total = int(step * STEPS * total_bars * sr) + tail
    bufs = {t: [0.0] * total for t in TRACKS + ("click",)}
    sample = _load_sample(p["sample"]["path"]) if p["sample"]["path"] else None
    adsr_p = (p["synth"]["attack"], p["synth"]["decay"],
              p["synth"]["sustain"], p["synth"]["release"])

    def add(track, samples, start):
        buf = bufs[track]
        for i, v in enumerate(samples):
            j = start + i
            if 0 <= j < total:
                buf[j] += v

    # 倒数 + 节拍器（首拍重音；倒数只在开头，节拍器贯穿全曲）
    vol = p["metronome"]["volume"]
    for bar in range(total_bars):
        if bar >= count_bars and not p["metronome"]["enabled"]:
            break
        for beat in range(4):
            start = int((bar * STEPS + beat * 4) * step * sr)
            add("click", [v * vol for v in synth_click(beat == 0, sr)], start)

    for bar, pat_idx in enumerate(p["arrangement"]):
        pat = p["patterns"][pat_idx]
        for s in range(STEPS):
            swing_off = step * p["swing"] * 0.5 if s % 2 == 1 else 0.0
            start = int((((count_bars + bar) * STEPS + s) * step + swing_off) * sr)
            if pat["melody"][s] is not None:
                ln = pat["lengths"]["melody"][s]
                vel = 0.55 * p["mixer"]["melody"] * pat["velocity"]["melody"][s] / 0.8
                if sample is not None:
                    add("melody", synth_sample_note(sample, p["sample"]["root"],
                        pat["melody"][s], step * max(1.8, ln * 0.95), vel, sr), start)
                else:
                    add("melody", synth_note(pat["melody"][s], step * max(1.8, ln * 0.95),
                        p["waveform"], vel, sr, detune=p["synth"]["detune"],
                        sub=p["synth"]["sub"], cutoff=p["synth"]["cutoff"],
                        adsr_params=adsr_p), start)
            if pat["bass"][s] is not None:
                ln = pat["lengths"]["bass"][s]
                add("bass", synth_note(pat["bass"][s], step * max(1.9, ln * 0.95), "sine",
                    0.6 * p["mixer"]["bass"] * pat["velocity"]["bass"][s] / 0.8, sr,
                    sub=p["synth"]["sub"] * 0.5, cutoff=p["synth"]["cutoff"]), start)
            if pat["pad"][s] is not None:
                ln = pat["lengths"]["pad"][s]
                intervals = pat["chord_intervals"][s]
                if intervals is None:
                    intervals = (0, 4, 7)
                for iv in intervals:
                    add("pad", synth_note(pat["pad"][s] + iv, step * max(3.8, ln * 0.95),
                        "triangle", 0.16 * p["mixer"]["pad"] * pat["velocity"]["pad"][s] / 0.8,
                        sr, detune=p["synth"]["detune"] * 1.5,
                        cutoff=p["synth"]["cutoff"]), start)
            for d in DRUMS:
                if pat["drums"][d][s]:
                    add("drums", [v * p["mixer"]["drums"] for v in synth_drum(d, sr)], start)
    # 自动化包络：按步分段乘增益（轨包络 × 主包络），倒数段不衰减
    step_n = max(1, int(step * sr))
    for track in TRACKS:
        pts, master = p["automation"][track], p["automation"]["master"]
        if not pts and not master:
            continue
        buf = bufs[track]
        for bar in range(len(p["arrangement"])):
            for s in range(STEPS):
                gain = (automation_gain(pts, bar + s / STEPS) *
                        automation_gain(master, bar + s / STEPS))
                if abs(gain - 1.0) < 1e-9:
                    continue
                a = int(((count_bars + bar) * STEPS + s) * step * sr)
                for j in range(a, min(total, a + step_n)):
                    buf[j] *= gain
    return bufs


def render(p, sr=SAMPLE_RATE):
    """按编排渲染整曲为单声道 float：分轨求和→效果链→标准化/防削波，含 swing/音长/力度/
    自动化/倒数节拍器/采样音色。"""
    p = validate_project(p)
    bufs = _render_tracks(p, sr)
    total = len(bufs["melody"])
    buf = [bufs["melody"][i] + bufs["bass"][i] + bufs["pad"][i] +
           bufs["drums"][i] + bufs["click"][i] for i in range(total)]
    buf = apply_fx(buf, sr, p["fx"], bpm=p["bpm"])
    peak = max((abs(v) for v in buf), default=0)
    if p["fx"]["normalize"] and peak > 0:
        gain = p["volume"] * 0.89 / peak
    else:
        gain = p["volume"] * (0.89 / peak if peak > 0.89 else 1.0)
    buf = [v * gain for v in buf]
    fade = min(int(0.02 * sr), len(buf) // 2)
    for i in range(fade):
        buf[i] *= i / fade
        buf[-1 - i] *= i / fade
    return buf


def export_stems(p, out_dir, prefix="song", wet=False):
    """导出分轨（学 FL Split mixer tracks / BandLab Download Tracks）：旋律/低音/和弦/鼓
    (+节拍器) 各一个 WAV，与整曲同长同起点，可拖进别的 DAW 继续混。
    wet=False 为干声（无效果链，专业分轨惯例）；wet=True 每轨带效果链。"""
    p = validate_project(p)
    prefix = _safe_prefix(prefix)
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    bufs = _render_tracks(p)
    names = {"melody": "旋律", "bass": "低音", "pad": "和弦", "drums": "鼓", "click": "节拍器"}
    result = {}
    for track in TRACKS + ("click",):
        samples = bufs[track]
        if track == "click" and max((abs(v) for v in samples), default=0) == 0:
            continue
        if wet:
            samples = apply_fx(samples, SAMPLE_RATE, p["fx"], bpm=p["bpm"])
        peak = max((abs(v) for v in samples), default=0)
        if peak > 0.95:
            samples = [v * 0.95 / peak for v in samples]
        result[track] = write_wav(samples, out / f"{prefix}-{track}-{names[track]}.wav")
    return result


# ---------- 效果链（纯标准库 DSP，学 LMMS FX Mixer / Audacity 效果菜单的简化版） ----------
def _biquad(samples, sr, kind, freq, gain_db, q=0.9):
    """RBJ biquad：lowshelf / peaking / highshelf。"""
    if abs(gain_db) < 0.01:
        return list(samples)
    a_ = 10 ** (gain_db / 40)
    w = 2 * math.pi * freq / sr
    alpha = math.sin(w) / (2 * q)
    cw = math.cos(w)
    if kind == "peaking":
        b0, b1, b2 = 1 + alpha * a_, -2 * cw, 1 - alpha * a_
        a0, a1, a2 = 1 + alpha / a_, -2 * cw, 1 - alpha / a_
    elif kind == "lowshelf":
        t = 2 * math.sqrt(a_) * alpha
        b0 = a_ * ((a_ + 1) - (a_ - 1) * cw + t); b1 = 2 * a_ * ((a_ - 1) - (a_ + 1) * cw)
        b2 = a_ * ((a_ + 1) - (a_ - 1) * cw - t)
        a0 = (a_ + 1) + (a_ - 1) * cw + t; a1 = -2 * ((a_ - 1) + (a_ + 1) * cw)
        a2 = (a_ + 1) + (a_ - 1) * cw - t
    else:  # highshelf
        t = 2 * math.sqrt(a_) * alpha
        b0 = a_ * ((a_ + 1) + (a_ - 1) * cw + t); b1 = -2 * a_ * ((a_ - 1) + (a_ + 1) * cw)
        b2 = a_ * ((a_ + 1) + (a_ - 1) * cw - t)
        a0 = (a_ + 1) - (a_ - 1) * cw + t; a1 = 2 * ((a_ - 1) - (a_ + 1) * cw)
        a2 = (a_ + 1) - (a_ - 1) * cw - t
    b0, b1, b2, a1, a2 = b0 / a0, b1 / a0, b2 / a0, a1 / a0, a2 / a0
    out, x1, x2, y1, y2 = [], 0.0, 0.0, 0.0, 0.0
    for x in samples:
        y = b0 * x + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        out.append(y); x2, x1, y2, y1 = x1, x, y1, y
    return out


def fx_eq(samples, sr, low=0.0, mid=0.0, high=0.0):
    """三段 EQ（低架 200Hz / 峰值 1kHz / 高架 6kHz，单位 dB）。"""
    out = _biquad(samples, sr, "lowshelf", 200, low)
    out = _biquad(out, sr, "peaking", 1000, mid)
    return _biquad(out, sr, "highshelf", 6000, high)


def fx_delay(samples, sr, mix=0.12, bpm=120):
    """反馈延迟：附点八分音符间隔（跟 BPM 走），反馈 0.35。"""
    if mix <= 0.001:
        return list(samples)
    d = max(1, int(sr * 60.0 / bpm * 0.75))
    line = [0.0] * d
    idx = 0
    out = []
    for x in samples:
        delayed = line[idx]
        out.append(x + mix * delayed)
        line[idx] = x + 0.35 * delayed
        idx = idx + 1 if idx + 1 < d else 0
    return out


def fx_reverb(samples, sr, mix=0.18):
    """Schroeder 混响简化版：4 路并联梳状滤波 + 2 路串联全通。"""
    if mix <= 0.001:
        return list(samples)
    wet = [0.0] * len(samples)
    for delay_ms, fb in ((29.7, 0.78), (31.1, 0.76), (34.5, 0.74), (36.9, 0.72)):
        d = max(1, int(sr * delay_ms / 1000))
        buf = [0.0] * d
        idx, lp = 0, 0.0
        for i, x in enumerate(samples):
            y = buf[idx]
            lp += 0.35 * (y - lp)  # 阻尼低通，尾巴变暗
            buf[idx] = x + fb * lp
            wet[i] += y * 0.25
            idx = idx + 1 if idx + 1 < d else 0
    for delay_ms in (5.0, 1.7):
        d = max(1, int(sr * delay_ms / 1000))
        buf = [0.0] * d
        idx = 0
        for i in range(len(wet)):
            x = wet[i]; y = buf[idx]
            wet[i] = y - 0.5 * x
            buf[idx] = x + 0.5 * y
            idx = idx + 1 if idx + 1 < d else 0
    return [x + mix * w for x, w in zip(samples, wet)]


def fx_limiter(samples, ceiling=0.95):
    """软限幅（tanh），防效果链把峰值顶爆。"""
    ceiling = _check_range(ceiling, 0.1, 0.99, "限幅上限")
    samples = _sanitize_samples(samples)
    knee = ceiling * 0.9  # 软拐点：以下原样通过，以上渐近 ceiling 不削波也不压扁正常电平
    def limit(v):
        a = abs(v)
        if a <= knee:
            return v
        return math.copysign(knee + (ceiling - knee) * math.tanh((a - knee) / (ceiling - knee)), v)
    return [limit(v) for v in samples]


def apply_fx(samples, sr, fx, bpm=120):
    """效果链顺序：EQ → 延迟 → 混响 → 软限幅（学混音台 insert 链）。参数严格校验防爆音。"""
    fx = fx or {}
    _check_range(sr, 4000, 192000, "采样率")
    _check_range(bpm, 30, 300, "BPM")
    fx = {"reverb": _check_range(fx.get("reverb", 0), 0, 1, "混响量"),
          "delay": _check_range(fx.get("delay", 0), 0, 1, "延迟量"),
          "eq_low": _check_range(fx.get("eq_low", 0), -12, 12, "EQ低音dB"),
          "eq_mid": _check_range(fx.get("eq_mid", 0), -12, 12, "EQ中音dB"),
          "eq_high": _check_range(fx.get("eq_high", 0), -12, 12, "EQ高音dB")}
    samples = _sanitize_samples(samples)
    out = fx_eq(samples, sr, fx.get("eq_low", 0), fx.get("eq_mid", 0), fx.get("eq_high", 0))
    out = fx_delay(out, sr, fx.get("delay", 0), bpm)
    out = fx_reverb(out, sr, fx.get("reverb", 0))
    return fx_limiter(out)



def write_wav(samples, path, sr=SAMPLE_RATE):
    _check_range(sr, 4000, 192000, "采样率")
    frames = b"".join(struct.pack("<h", max(-32767, min(32767, int(v * 32767))))
                       for v in _sanitize_samples(samples))
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(frames)
    return str(path)


def write_wav_stereo(left, right, path, sr=SAMPLE_RATE):
    """写立体声 16 位 WAV（v1.4 多轨声像混音）；两声道等长，限幅防削波。"""
    _check_range(sr, 4000, 192000, "采样率")
    left, right = _sanitize_samples(left), _sanitize_samples(right)
    if len(left) != len(right):
        raise ValueError("左右声道长度不一致")
    left, right = fx_limiter(left, 0.97), fx_limiter(right, 0.97)
    frames = b"".join(struct.pack("<hh", max(-32767, min(32767, int(l * 32767))),
                                   max(-32767, min(32767, int(r * 32767))))
                       for l, r in zip(left, right))
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(int(sr))
        w.writeframes(frames)
    return str(path)


def export_wav(p, path):
    return write_wav(render(p), path)


# ---------- 生成 ----------
# 和弦进行（音阶级数，0=I）：流行/悲伤/电子/中国风 + 卡农/安达卢西亚/爵士 ii-V-I/Lo-fi/摇滚
PROGRESSIONS = {"pop": [0, 4, 5, 3], "sad": [5, 3, 0, 4], "electronic": [0, 0, 5, 3],
                "chinese": [0, 2, 3, 4], "canon": [0, 4, 5, 2, 3, 0, 3, 4],
                "andalusian": [0, 6, 5, 4], "jazz": [1, 4, 0, 5],
                "lofi": [3, 4, 2, 5], "rock": [0, 3, 4, 3]}
PROGRESSION_NAMES = {"pop": "流行 I–V–vi–IV", "sad": "悲伤 vi–IV–I–V",
                     "electronic": "电子 I–I–vi–IV", "chinese": "中国风五声",
                     "canon": "卡农进行", "andalusian": "安达卢西亚（小调）",
                     "jazz": "爵士 ii–V–I–vi", "lofi": "Lo-fi IV–V–iii–vi",
                     "rock": "摇滚 I–IV–V–IV"}
ACCOMPANIMENT_STYLES = ("block", "arp", "driving", "ballad")
ACCOMPANIMENT_NAMES = {"block": "柱式和弦", "arp": "琶音分解", "driving": "律动低音",
                       "ballad": "抒情长音"}


def degree_note(root, scale, degree):
    """音阶级数 -> MIDI（可跨八度，degree 可为负）。"""
    iv = SCALES[scale]
    return root + 12 * (degree // len(iv)) + iv[degree % len(iv)]


def chord_for_degree(root, scale, degree):
    """某级数的三和弦：返回 (根音, 音程列表)，大小三和弦按音阶自动判定。"""
    base = degree_note(root, scale, degree)
    return base, [0, degree_note(root, scale, degree + 2) - base,
                  degree_note(root, scale, degree + 4) - base]


def apply_accompaniment(p, progression="pop", style="block"):
    """自动伴奏增强（学 FL 和弦进行工具/GarageBand Smart Instruments/BandLab SongStarter）：
    选进行+伴奏型，一键铺满 pattern A 的和弦+低音，和弦大小三按音阶自动对。
    style: block 柱式 / arp 琶音分解(根-三-五-三) / driving 八分律动低音 / ballad 抒情长音。"""
    if progression not in PROGRESSIONS:
        raise ValueError(f"未知和弦进行：{progression}（可选 {'/'.join(PROGRESSIONS)}）")
    if style not in ACCOMPANIMENT_STYLES:
        raise ValueError(f"未知伴奏型：{style}（可选 {'/'.join(ACCOMPANIMENT_STYLES)}）")
    p = validate_project(p)
    prog = PROGRESSIONS[progression]
    pat = p["patterns"][0]
    pat["pad"] = [None] * STEPS; pat["bass"] = [None] * STEPS
    pat["chord_intervals"] = [None] * STEPS
    for beat in range(4):  # 每拍一个和弦（16 步 = 4 拍）
        deg = prog[beat % len(prog)]
        root_note, intervals = chord_for_degree(p["root"], p["scale"], deg)
        s0 = beat * 4
        if style == "block":
            pat["pad"][s0] = root_note; pat["chord_intervals"][s0] = intervals
            pat["lengths"]["pad"][s0] = 4
            pat["bass"][s0] = root_note - 12; pat["bass"][s0 + 2] = root_note - 12
        elif style == "arp":
            for i, iv in enumerate((intervals[0], intervals[1], intervals[2], intervals[1])):
                pat["pad"][s0 + i] = root_note + iv
                pat["chord_intervals"][s0 + i] = [0]  # 单音琶音，不再展开三和弦
                pat["velocity"]["pad"][s0 + i] = 0.9 if i == 0 else 0.65
            pat["bass"][s0] = root_note - 12
        elif style == "driving":
            pat["pad"][s0] = root_note; pat["chord_intervals"][s0] = intervals
            pat["pad"][s0 + 3] = root_note; pat["chord_intervals"][s0 + 3] = intervals
            for i in range(4):
                pat["bass"][s0 + i] = root_note - 12 + (7 if i == 3 else 0)  # 拍尾跳五度
        else:  # ballad
            if beat % 2 == 0:
                pat["pad"][s0] = root_note; pat["chord_intervals"][s0] = intervals
                pat["lengths"]["pad"][s0] = 8
            pat["bass"][s0] = root_note - 12
            pat["lengths"]["bass"][s0] = 4
    p["melody"], p["bass"], p["pad"], p["drums"] = (pat["melody"], pat["bass"],
                                                    pat["pad"], pat["drums"])
    return validate_project(p)


def apply_chord_progression(p, name="pop"):
    """兼容旧接口：柱式和弦进行。"""
    return apply_accompaniment(p, name, "block")


def random_melody(p, seed=None, density=0.65):
    p = validate_project(p)
    rng = random.Random(seed)
    notes = scale_notes(p["root"], p["scale"], 2)
    idx = len(notes) // 3
    for s in range(STEPS):
        if rng.random() < density:
            idx = max(0, min(len(notes) - 1, idx + rng.choice([-2, -1, -1, 0, 1, 1, 2])))
            p["melody"][s] = notes[idx]
        else:
            p["melody"][s] = None
    return validate_project(sync_top(p))


def preset(name):
    if name == "electronic":
        p = new_project(bpm=128, scale="minor", waveform="sawtooth")
        p = apply_chord_progression(p, "electronic")
        p["drums"]["kick"] = [s % 4 == 0 for s in range(STEPS)]
        p["drums"]["hat"] = [s % 2 == 0 for s in range(STEPS)]
        p["drums"]["snare"] = [s % 8 == 4 for s in range(STEPS)]
    elif name == "chinese":
        p = new_project(bpm=92, root=62, scale="pentatonic", waveform="sine")
        p = apply_chord_progression(p, "chinese")
        p["drums"]["kick"] = [s in (0, 8) for s in range(STEPS)]
        p["drums"]["hat"] = [s % 4 == 2 for s in range(STEPS)]
    elif name == "rock":
        p = new_project(bpm=140, scale="minor_pentatonic", waveform="square")
        p = apply_chord_progression(p, "pop")
        p["drums"]["kick"] = [s % 4 in (0, 2) for s in range(STEPS)]
        p["drums"]["snare"] = [s % 8 == 4 for s in range(STEPS)]
        p["drums"]["hat"] = [True] * STEPS
    else:  # pop
        p = new_project(bpm=112, scale="major", waveform="triangle")
        p = apply_chord_progression(p, "pop")
        p["drums"]["kick"] = [s % 4 == 0 for s in range(STEPS)]
        p["drums"]["snare"] = [s % 8 == 4 for s in range(STEPS)]
        p["drums"]["hat"] = [s % 2 == 0 for s in range(STEPS)]
    p = validate_project(sync_top(p))
    if name == "electronic":
        p["fx"].update(reverb=0.25, delay=0.22, eq_low=3.0, eq_high=2.0)
        p["synth"].update(detune=14.0, sub=0.4, cutoff=6500.0)
    elif name == "chinese":
        p["fx"].update(reverb=0.32, delay=0.08, eq_high=1.5)
        p["synth"].update(detune=3.0, sub=0.1, cutoff=9000.0)
    elif name == "rock":
        p["fx"].update(reverb=0.12, delay=0.06, eq_mid=2.0)
        p["synth"].update(detune=10.0, sub=0.3, cutoff=5000.0)
    return random_melody(p, seed=42)


PRESETS = ("pop", "electronic", "chinese", "rock")

# ---------- 音色库（学 GarageBand/BandLab 虚拟乐器预设的简化版：波形+ADSR+失谐/次低音/低通） ----------
INSTRUMENTS = {
    "electric_piano": {"name": "电钢琴", "waveform": "triangle", "detune": 4, "sub": 0.15,
                       "cutoff": 7000, "adsr": (0.005, 0.25, 0.45, 0.25)},
    "piano": {"name": "钢琴感", "waveform": "triangle", "detune": 2, "sub": 0.2,
              "cutoff": 9000, "adsr": (0.003, 0.35, 0.3, 0.3)},
    "music_box": {"name": "八音盒", "waveform": "sine", "detune": 0, "sub": 0.0,
                  "cutoff": 12000, "adsr": (0.002, 0.5, 0.15, 0.6)},
    "flute": {"name": "长笛感", "waveform": "sine", "detune": 3, "sub": 0.05,
              "cutoff": 5000, "adsr": (0.08, 0.1, 0.8, 0.15)},
    "strings": {"name": "弦乐垫", "waveform": "sawtooth", "detune": 18, "sub": 0.1,
                "cutoff": 3500, "adsr": (0.25, 0.2, 0.85, 0.4)},
    "pluck": {"name": "拨弦", "waveform": "square", "detune": 0, "sub": 0.1,
              "cutoff": 6000, "adsr": (0.002, 0.18, 0.1, 0.12)},
    "synth_lead": {"name": "合成主音", "waveform": "sawtooth", "detune": 12, "sub": 0.3,
                   "cutoff": 8000, "adsr": (0.01, 0.08, 0.7, 0.12)},
    "bass_synth": {"name": "合成贝斯感", "waveform": "square", "detune": 0, "sub": 0.6,
                   "cutoff": 2500, "adsr": (0.005, 0.12, 0.55, 0.1)},
}


def apply_instrument(p, name):
    """一键换音色（旋律轨）：波形+ADSR+合成参数整套切换。"""
    if name not in INSTRUMENTS:
        raise ValueError(f"未知音色：{name}（可选 {'/'.join(INSTRUMENTS)}）")
    p = validate_project(p)
    inst = INSTRUMENTS[name]
    p["instrument"] = name
    p["waveform"] = inst["waveform"]
    a, d, s_, r = inst["adsr"]
    p["synth"].update(detune=float(inst["detune"]), sub=float(inst["sub"]),
                      cutoff=float(inst["cutoff"]), attack=a, decay=d, sustain=s_, release=r)
    return validate_project(p)


# ---------- 工程模板（学 GarageBand/Cakewalk 工程模板：一键整套起点） ----------
TEMPLATES = ("pop_song", "electronic_loop", "chinese_ballad", "rock_band", "lofi_chill", "jazz_cafe")
TEMPLATE_NAMES = {"pop_song": "流行整曲", "electronic_loop": "电子循环", "chinese_ballad": "中国风抒情",
                  "rock_band": "摇滚乐队", "lofi_chill": "Lo-fi 放松", "jazz_cafe": "爵士咖啡馆"}


def template(name):
    """工程模板：预设+伴奏型+音色+整曲结构+自动化+歌词占位，一键开工。"""
    if name not in TEMPLATES:
        raise ValueError(f"未知模板：{name}（可选 {'/'.join(TEMPLATES)}）")
    if name == "pop_song":
        p = apply_instrument(apply_accompaniment(preset("pop"), "pop", "block"), "electric_piano")
        p = make_song_structure(p)
        p = apply_automation_preset(p, "fade-out")
        p = set_lyrics(p, ["（前奏）", "", "主歌第一句…", "主歌第二句…", "副歌唱起来…",
                           "副歌第二句…", "主歌再来…", "", "副歌再来…", "副歌收尾…",
                           "（尾奏）", ""])
    elif name == "electronic_loop":
        p = apply_instrument(apply_accompaniment(preset("electronic"), "electronic", "driving"),
                             "synth_lead")
        p["arrangement"] = [0] * 8; p = validate_project(p)
        p = apply_automation_preset(p, "swell")
    elif name == "chinese_ballad":
        p = apply_instrument(apply_accompaniment(preset("chinese"), "chinese", "arp"), "music_box")
        p = make_song_structure(p)
        p = set_lyrics(p, ["（引子）", "", "山水之间…", "清风徐来…", "明月当空…", "",
                           "山水之间…", "", "明月当空…", "", "（尾声）", ""])
    elif name == "rock_band":
        p = apply_instrument(apply_accompaniment(preset("rock"), "rock", "driving"), "pluck")
        p = make_song_structure(p)
        p = apply_automation_preset(p, "chorus")
    elif name == "lofi_chill":
        p = preset("pop"); p["bpm"] = 76; p["swing"] = 0.35
        p = apply_accompaniment(validate_project(p), "lofi", "ballad")
        p = apply_instrument(p, "electric_piano")
        p["fx"].update(reverb=0.3, delay=0.15, eq_high=-3.0)
        p["arrangement"] = [0] * 8; p = validate_project(p)
    else:  # jazz_cafe
        p = new_project(bpm=96, scale="dorian", waveform="triangle")
        p = apply_accompaniment(p, "jazz", "arp")
        p = random_melody(p, seed=7, density=0.5)
        p["drums"]["hat"] = [s % 2 == 0 for s in range(STEPS)]
        p["drums"]["kick"] = [s in (0, 10) for s in range(STEPS)]
        p = apply_instrument(validate_project(sync_top(p)), "electric_piano")
        p["swing"] = 0.4; p["arrangement"] = [0] * 8
        p = validate_project(p)
    return validate_project(p)


# ---------- 歌词轨（学歌词轨 + 同步歌词导出 LRC） ----------
def set_lyrics(p, lyrics):
    """设歌词轨：一小节一行（列表或多行文本），自动按编排小节数对齐。"""
    p = validate_project(p)
    if isinstance(lyrics, str):
        lyrics = lyrics.splitlines()
    p["lyrics"] = [str(x) for x in lyrics]
    return validate_project(p)


def bar_seconds(p):
    return step_seconds(p["bpm"]) * STEPS


def song_seconds(p):
    """整曲时长估算（秒，含倒数、不含混响尾巴）。"""
    p = validate_project(p)
    return round(bar_seconds(p) * (len(p["arrangement"]) + p["metronome"]["count_in_bars"]), 2)


def export_lrc(p, path):
    """导出同步歌词 .lrc：一小节一行，时间含倒数偏移，可配播放器滚动歌词。"""
    p = validate_project(p)
    offset = bar_seconds(p) * p["metronome"]["count_in_bars"]
    lines = ["[ti:小狗音乐]", f"[by:puppy-music v{VERSION}]"]
    for i, text in enumerate(p["lyrics"]):
        t = offset + i * bar_seconds(p)
        lines.append(f"[{int(t // 60):02d}:{t % 60:05.2f}]{text}")
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return str(path)



# ---------- MIDI ----------
def _vlq(n):
    out = [n & 0x7F]
    n >>= 7
    while n:
        out.append(0x80 | (n & 0x7F)); n >>= 7
    return bytes(reversed(out))


def export_midi(p, path):
    """多轨 MIDI：按编排逐小节取 pattern，含音长/力度/swing/和弦音程/歌词事件/倒数偏移。
    （v1.3 修复：旧版只重复 pattern A，编排和钢琴卷帘音长力度进不了 MIDI。）"""
    p = validate_project(p)
    tpq = 480
    step_ticks = tpq // 4
    tracks = []
    tempo = int(60_000_000 / p["bpm"])
    count_ticks = p["metronome"]["count_in_bars"] * STEPS * step_ticks
    # 指挥轨：速度 + 歌词 meta 事件（FF 05）
    conductor = [(0, b"\xff\x51\x03" + tempo.to_bytes(3, "big"))]
    for i, text in enumerate(p["lyrics"]):
        if text.strip():
            data = text.encode("utf-8")
            conductor.append((count_ticks + i * STEPS * step_ticks,
                              b"\xff\x05" + _vlq(len(data)) + data))
    drum_notes = {"kick": 36, "snare": 38, "hat": 42}

    def make_track(events):
        out, last = b"", 0
        for tick, data in sorted(events, key=lambda e: (e[0], e[1][0] & 0xF0)):
            out += _vlq(tick - last) + data
            last = tick
        return out + b"\x00\xff\x2f\x00"

    tracks.append(make_track(conductor))
    for ch, name in ((0, "melody"), (1, "bass"), (2, "pad")):
        ev = []
        for bar, pat_idx in enumerate(p["arrangement"]):
            pat = p["patterns"][pat_idx]
            for s in range(STEPS):
                note = pat[name][s]
                if note is None:
                    continue
                if name == "pad":
                    intervals = pat["chord_intervals"][s] or (0, 4, 7)
                    notes = [note + iv for iv in intervals]
                else:
                    notes = [note]
                swing_ticks = int(step_ticks * p["swing"] * 0.5) if s % 2 == 1 else 0
                t = count_ticks + (bar * STEPS + s) * step_ticks + swing_ticks
                ln = pat["lengths"][name][s]
                dur = step_ticks * (max(4, ln) if name == "pad" else max(1, ln))
                vel = max(1, min(127, int(110 * pat["velocity"][name][s])))
                for nn in notes:
                    nn = max(0, min(127, nn))
                    ev.append((t, bytes([0x90 | ch, nn, vel])))
                    ev.append((t + dur - 10, bytes([0x80 | ch, nn, 0])))
        tracks.append(make_track(ev))
    ev = []
    for bar, pat_idx in enumerate(p["arrangement"]):
        pat = p["patterns"][pat_idx]
        for s in range(STEPS):
            for d in DRUMS:
                if pat["drums"][d][s]:
                    swing_ticks = int(step_ticks * p["swing"] * 0.5) if s % 2 == 1 else 0
                    t = count_ticks + (bar * STEPS + s) * step_ticks + swing_ticks
                    ev.append((t, bytes([0x99, drum_notes[d], 110])))
                    ev.append((t + step_ticks // 2, bytes([0x89, drum_notes[d], 0])))
    tracks.append(make_track(ev))
    data = b"MThd" + struct.pack(">IHHH", 6, 1, len(tracks), tpq)
    for t in tracks:
        data += b"MTrk" + struct.pack(">I", len(t)) + t
    Path(path).write_bytes(data)
    return str(path)


# ---------- 音频编辑 ----------
def read_wav(path):
    with wave.open(str(path), "rb") as w:
        ch, width, sr, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        raw = w.readframes(n)
    if width != 2:
        raise ValueError("只支持 16 位 WAV")
    vals = struct.unpack(f"<{len(raw) // 2}h", raw)
    mono = [sum(vals[i:i + ch]) / ch / 32767 for i in range(0, len(vals), ch)]
    return mono, sr


def read_wav_stereo(path):
    """读 WAV 为 (左, 右, 采样率)；单声道复制到两边，多声道取前两路。"""
    if not Path(path).exists():
        raise ValueError(f"WAV 文件不存在：{path}")
    with wave.open(str(path), "rb") as w:
        ch, width, sr, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        raw = w.readframes(n)
    if width != 2:
        raise ValueError("只支持 16 位 WAV")
    if ch < 1:
        raise ValueError("WAV 声道数不对")
    vals = struct.unpack(f"<{len(raw) // 2}h", raw)
    if ch == 1:
        mono = [v / 32767 for v in vals]
        return mono, list(mono), sr
    left = [vals[i] / 32767 for i in range(0, len(vals), ch)]
    right = [vals[i + 1] / 32767 for i in range(0, len(vals), ch)]
    return left, right, sr


def wav_info(path):
    if not Path(path).exists():
        raise ValueError(f"WAV 文件不存在：{path}")
    with wave.open(str(path), "rb") as w:
        channels = w.getnchannels()
    samples, sr = read_wav(path)
    peak = max((abs(v) for v in samples), default=0)
    rms = (sum(v * v for v in samples) / len(samples)) ** 0.5 if samples else 0.0
    return {"path": str(path), "sample_rate": sr, "channels": channels,
            "seconds": round(len(samples) / sr, 3) if sr else 0,
            "peak": round(peak, 4),
            "peak_db": round(20 * math.log10(peak), 2) if peak > 0 else None,
            "rms": round(rms, 4),
            "dc_offset": round(sum(samples) / len(samples), 5) if samples else 0.0}


def concat_wav(paths, out):
    if not paths:
        raise ValueError("至少给一个 WAV 文件")
    all_s, sr = [], None
    for path in paths:
        s, r = read_wav(path)
        if sr is None:
            sr = r
        elif r != sr:
            raise ValueError("采样率不一致，不能直接拼接")
        all_s += s
    return write_wav(all_s, out, sr)


def trim_wav(path, out, start=0.0, end=None, fade_ms=0.0):
    """裁剪 WAV（学 Audacity Trim）；fade_ms>0 时两端微淡化防咔哒声。"""
    start = _check_range(start, 0, 86400, "裁剪起点秒")
    fade_ms = _check_range(fade_ms, 0, 1000, "微淡化毫秒")
    s, sr = read_wav(path)
    a = max(0, int(start * sr))
    if end is not None:
        end = _check_range(end, 0, 86400, "裁剪终点秒")
    b = len(s) if end is None else min(len(s), int(end * sr))
    if b <= a:
        raise ValueError("裁剪范围为空")
    seg = list(s[a:b])
    n = min(int(fade_ms / 1000 * sr), len(seg) // 2)
    for i in range(n):
        seg[i] *= i / n; seg[-1 - i] *= i / n
    return write_wav(seg, out, sr)


def volume_wav(path, out, gain=1.0):
    gain = _check_range(gain, -4, 4, "音量增益")
    if gain == 0:
        raise ValueError("音量增益不能为 0")
    s, sr = read_wav(path)
    peak = max((abs(v) for v in s), default=0) * abs(gain)
    g = gain * (0.95 / peak if peak > 0.95 else 1.0)
    return write_wav([v * g for v in s], out, sr)


def speed_wav(path, out, factor=1.5):
    """变速（重采样简化版：速度与音高一起变，诚实说明）。"""
    factor = _check_range(factor, 0.1, 4.0, "倍速")
    s, sr = read_wav(path)
    n = int(len(s) / factor)
    out_s = []
    for i in range(n):
        pos = i * factor
        j = int(pos)
        frac = pos - j
        a = s[j]
        b = s[j + 1] if j + 1 < len(s) else a
        out_s.append(a + (b - a) * frac)
    return write_wav(out_s, out, sr)


# ---------- MP3 导出（靠系统编码器，诚实说明） ----------
def find_mp3_encoder():
    """返回 ('ffmpeg'|'lame'|None)：纯标准库没有 MP3 编码器，必须借系统工具。"""
    if shutil.which("ffmpeg"):
        return "ffmpeg"
    if shutil.which("lame"):
        return "lame"
    return None


def convert_wav_to_mp3(wav_path, mp3_path, bitrate=192):
    enc = find_mp3_encoder()
    if enc is None:
        raise ValueError("这台电脑没有 ffmpeg/lame，无法导出 MP3（纯标准库无 MP3 编码器）；"
                         "请先导出 WAV，或安装 ffmpeg 后重试")
    if enc == "ffmpeg":
        cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(wav_path),
               "-codec:a", "libmp3lame", "-b:a", f"{int(bitrate)}k", str(mp3_path)]
    else:
        cmd = ["lame", "--quiet", "-b", str(int(bitrate)), str(wav_path), str(mp3_path)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if r.returncode != 0 or not Path(mp3_path).exists():
        raise ValueError(f"MP3 编码失败（{enc}）：{(r.stderr or '').strip()[:200]}")
    return str(mp3_path)


def export_mp3(p, path, bitrate=192):
    with tempfile.TemporaryDirectory() as td:
        wav = Path(td) / "render.wav"
        export_wav(p, wav)
        return convert_wav_to_mp3(wav, path, bitrate)


# ---------- 录音（能落地的部分：借系统工具，失败诚实报错） ----------
def record_wav(path, seconds=5.0):
    """用 ffmpeg 录麦克风到 WAV。无麦克风/无 ffmpeg 时明确报错，不假装录上。"""
    if seconds <= 0 or seconds > 600:
        raise ValueError("录音时长要在 0-600 秒之间")
    if not shutil.which("ffmpeg"):
        raise ValueError("没有 ffmpeg，无法录音；可先用系统录音机录好 WAV，再用混轨功能叠加")
    import sys as _sys
    if _sys.platform.startswith("win"):
        inputs = [["-f", "dshow", "-i", "audio=default"]]
    elif _sys.platform == "darwin":
        inputs = [["-f", "avfoundation", "-i", ":0"]]
    else:
        inputs = [["-f", "pulse", "-i", "default"], ["-f", "alsa", "-i", "default"]]
    last = ""
    for inp in inputs:
        cmd = ["ffmpeg", "-y", "-v", "error"] + inp + ["-t", str(seconds),
               "-ac", "1", "-ar", str(SAMPLE_RATE), str(path)]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=seconds + 30)
        except subprocess.TimeoutExpired:
            raise ValueError("录音超时")
        if r.returncode == 0 and Path(path).exists() and Path(path).stat().st_size > 1000:
            return str(path)
        last = (r.stderr or "").strip().splitlines()[0][:160] if (r.stderr or "").strip() else ""
    raise ValueError(f"录音失败（可能没有麦克风或权限）：{last or '未知错误'}；"
                     "可先用系统录音机录好 WAV，再用混轨功能叠加")


# ---------- 更多音频编辑（学 Audacity：标准化/淡入淡出/反转/混轨/效果） ----------
def normalize_wav(path, out, target=0.89, remove_dc=False):
    """标准化到目标峰值（学 Audacity Normalize，默认留余量）；remove_dc 去直流偏移防咔哒。"""
    target = _check_range(target, 0.01, 0.99, "标准化目标峰值")
    s, sr = read_wav(path)
    if remove_dc and s:
        dc = sum(s) / len(s)
        s = [v - dc for v in s]
    peak = max((abs(v) for v in s), default=0)
    if peak == 0:
        raise ValueError("音频是静音，没法标准化")
    return write_wav(fx_limiter([v * target / peak for v in s], 0.97), out, sr)


def fade_wav(path, out, fade_in=0.5, fade_out=0.5, curve="linear"):
    """淡入淡出（学 Audacity Fade/Adjustable Fade）：linear 线性 / equal_power 等功率 / exponential 指数。"""
    fade_in = _check_range(fade_in, 0, 3600, "淡入秒数")
    fade_out = _check_range(fade_out, 0, 3600, "淡出秒数")
    if curve not in ("linear", "equal_power", "exponential"):
        raise ValueError(f"未知淡化曲线：{curve}（linear/equal_power/exponential）")
    s, sr = read_wav(path)
    s = list(s)
    def shape(x):
        return {"linear": x, "equal_power": math.sin(x * math.pi / 2),
                "exponential": x * x}[curve]
    a, b = int(fade_in * sr), int(fade_out * sr)
    for i in range(min(a, len(s))):
        s[i] *= shape(i / a) if a else 1
    for i in range(min(b, len(s))):
        s[-1 - i] *= shape(i / b) if b else 1
    return write_wav(s, out, sr)


def reverse_wav(path, out):
    s, sr = read_wav(path)
    return write_wav(list(reversed(s)), out, sr)


def mix_wav(base, overlay, out, offset=0.0, gain=0.8):
    """混轨叠加（录好的人声/乐器 WAV 叠到伴奏上，学 Audacity 多轨混音）。"""
    offset = _check_range(offset, 0, 3600, "混轨偏移秒")
    gain = _check_range(gain, 0, 2, "混轨增益")
    a, sr = read_wav(base)
    b, sr2 = read_wav(overlay)
    if sr != sr2:
        raise ValueError("采样率不一致，不能直接混轨")
    start = int(offset * sr)
    total = max(len(a), start + len(b))
    buf = a + [0.0] * (total - len(a))
    for i, v in enumerate(b):
        buf[start + i] += v * gain
    peak = max((abs(v) for v in buf), default=0)
    if peak > 0.95:
        buf = [v * 0.95 / peak for v in buf]
    return write_wav(buf, out, sr)


def effect_wav(path, out, reverb=0.2, delay=0.1, eq_low=0.0, eq_mid=0.0, eq_high=0.0, bpm=120):
    """给已有 WAV 加效果链（尾巴会延长 1.2 秒容纳混响/延迟）。参数校验+限幅防爆音。"""
    _check_range(reverb, 0, 1, "混响量"); _check_range(delay, 0, 1, "延迟量")
    _check_range(eq_low, -12, 12, "EQ低音dB"); _check_range(eq_mid, -12, 12, "EQ中音dB")
    _check_range(eq_high, -12, 12, "EQ高音dB"); _check_range(bpm, 30, 300, "BPM")
    s, sr = read_wav(path)
    s = s + [0.0] * int(sr * 1.2)
    fx = {"reverb": reverb, "delay": delay, "eq_low": eq_low,
          "eq_mid": eq_mid, "eq_high": eq_high}
    out_s = apply_fx(s, sr, fx, bpm=bpm)
    peak = max((abs(v) for v in out_s), default=0)
    if peak > 0.95:
        out_s = [v * 0.95 / peak for v in out_s]
    return write_wav(out_s, out, sr)


# ---------- v1.4 效果预设 / 波形 / 钢琴卷帘 / 多轨混音 / 节拍音阶助手 ----------
def get_fx_preset(name, **overrides):
    """取命名效果预设并可微调参数（学 LMMS/Audacity 预设）；未知预设/越界参数诚实报错。"""
    if name not in FX_PRESETS:
        raise ValueError(f"未知效果预设：{name}（可选 {'/'.join(FX_PRESETS)}）")
    fx = {k: v for k, v in FX_PRESETS[name].items() if k != "name"}
    for k, v in overrides.items():
        if v is None:
            continue
        if k not in fx:
            raise ValueError(f"未知效果参数：{k}")
        fx[k] = v
    return {"reverb": _check_range(fx["reverb"], 0, 1, "混响量"),
            "delay": _check_range(fx["delay"], 0, 1, "延迟量"),
            "eq_low": _check_range(fx["eq_low"], -12, 12, "EQ低音dB"),
            "eq_mid": _check_range(fx["eq_mid"], -12, 12, "EQ中音dB"),
            "eq_high": _check_range(fx["eq_high"], -12, 12, "EQ高音dB"),
            "normalize": bool(fx.get("normalize", True))}


def apply_fx_preset(p, name, **overrides):
    """把效果预设应用到工程（之后仍可在混音页滑杆微调）。"""
    p = validate_project(p)
    p["fx"] = get_fx_preset(name, **overrides)
    p["fx_preset"] = name
    return validate_project(p)


def effect_wav_preset(path, out, preset="warm_hall", bpm=120, **overrides):
    fx = get_fx_preset(preset, **overrides)
    return effect_wav(path, out, fx["reverb"], fx["delay"], fx["eq_low"],
                      fx["eq_mid"], fx["eq_high"], bpm)


def waveform_peaks(path_or_samples, buckets=64):
    """波形峰值包络（学 Audacity 波形显示的数据层）：每桶 (min,max)，供 GUI/CLI 预览。"""
    buckets = int(_check_range(buckets, 1, 4096, "波形桶数"))
    if isinstance(path_or_samples, (str, Path)):
        samples, _sr = read_wav(path_or_samples)
    else:
        samples = _sanitize_samples(list(path_or_samples))
    if not samples:
        return [(0.0, 0.0)] * buckets
    out = []
    for i in range(buckets):
        a = i * len(samples) // buckets
        b = max(a + 1, (i + 1) * len(samples) // buckets)
        seg = samples[a:b]
        out.append((round(min(seg), 4), round(max(seg), 4)))
    return out


def _roll_track(track):
    if track not in ("melody", "bass", "pad"):
        raise ValueError(f"未知轨道：{track}（melody/bass/pad）")
    return track


def quantize_pattern(p, pattern_idx=0, grid=2, track="melody"):
    """钢琴卷帘量化（学 LMMS/FL Quantize）：把音符吸附到 grid 步网格（1/2/4/8），
    碰撞时保留力度大者（同力度保留长音），音长/力度/和弦音程随音移动。"""
    grid = int(_check_range(grid, 1, 8, "量化网格"))
    if grid not in (1, 2, 4, 8):
        raise ValueError("量化网格只能是 1/2/4/8 步")
    _roll_track(track)
    p = validate_project(p)
    if not 0 <= pattern_idx < len(p["patterns"]):
        raise ValueError("pattern 编号不对")
    pat = p["patterns"][pattern_idx]
    placed = {}
    for s in range(STEPS):
        note = pat[track][s]
        if note is None:
            continue
        dest = min(STEPS - 1, int((s + grid / 2) // grid) * grid)  # 半步向上吸附
        cand = (pat["velocity"][track][s], pat["lengths"][track][s], note,
                pat["chord_intervals"][s] if track == "pad" else None)
        if dest not in placed or cand[:2] > placed[dest][:2]:
            placed[dest] = cand
    pat[track] = [None] * STEPS
    if track == "pad":
        pat["chord_intervals"] = [None] * STEPS
    for dest, (vel, ln, note, iv) in placed.items():
        pat[track][dest] = note
        pat["velocity"][track][dest] = vel
        pat["lengths"][track][dest] = max(1, min(STEPS - dest, ln))
        if track == "pad":
            pat["chord_intervals"][dest] = iv
    return validate_project(p)


def copy_steps(p, pattern_idx=0, track="melody", src_start=0, src_end=8,
               dest_start=8, transpose=0):
    """钢琴卷帘复制一段音符到别处（学 LMMS/FL 复制粘贴），可同时移调；越界报错不静默截断。"""
    _roll_track(track)
    src_start = int(_check_range(src_start, 0, STEPS - 1, "复制起点"))
    src_end = int(_check_range(src_end, 1, STEPS, "复制终点"))
    dest_start = int(_check_range(dest_start, 0, STEPS - 1, "粘贴起点"))
    transpose = int(_check_range(transpose, -24, 24, "复制移调"))
    if src_end <= src_start:
        raise ValueError("复制范围为空（终点要大于起点）")
    if dest_start + (src_end - src_start) > STEPS:
        raise ValueError("粘贴位置放不下这一段（超出 16 步）")
    p = validate_project(p)
    if not 0 <= pattern_idx < len(p["patterns"]):
        raise ValueError("pattern 编号不对")
    pat = p["patterns"][pattern_idx]
    seg = [(pat[track][s], pat["lengths"][track][s], pat["velocity"][track][s],
            list(pat["chord_intervals"][s]) if pat["chord_intervals"][s] else None)
           for s in range(src_start, src_end)]
    for i, (note, ln, vel, iv) in enumerate(seg):
        d = dest_start + i
        pat[track][d] = None if note is None else max(0, min(127, note + transpose))
        pat["lengths"][track][d] = max(1, min(STEPS - d, ln))
        pat["velocity"][track][d] = vel
        if track == "pad":
            pat["chord_intervals"][d] = iv
    return validate_project(p)


def edit_velocity(p, pattern_idx=0, track="melody", mode="accent", value=0.8, seed=42):
    """力度编辑（学 LMMS/FL 力度轨）：accent 重拍强 / crescendo 渐强 / decrescendo 渐弱 /
    humanize 人性化微扰(种子可复现) / flatten 统一力度。只改有音的步。"""
    _roll_track(track)
    if mode not in ("accent", "crescendo", "decrescendo", "humanize", "flatten"):
        raise ValueError(f"未知力度模式：{mode}")
    value = _check_range(value, 0.05, 1.0, "力度值")
    p = validate_project(p)
    if not 0 <= pattern_idx < len(p["patterns"]):
        raise ValueError("pattern 编号不对")
    pat = p["patterns"][pattern_idx]
    rng = random.Random(seed)
    for s in range(STEPS):
        if pat[track][s] is None:
            continue
        if mode == "accent":
            v = 1.0 if s % 4 == 0 else 0.85 if s % 2 == 0 else 0.65
        elif mode == "crescendo":
            v = 0.45 + 0.55 * s / (STEPS - 1)
        elif mode == "decrescendo":
            v = 1.0 - 0.55 * s / (STEPS - 1)
        elif mode == "humanize":
            v = pat["velocity"][track][s] + rng.uniform(-0.12, 0.12)
        else:
            v = value
        pat["velocity"][track][s] = max(0.05, min(1.0, v))
    return validate_project(p)


def snap_to_scale(p, pattern_idx=0, track="melody"):
    """把跑调音吸附到最近的音阶音（学 FL Scale Highlighting/Limit to scale；同距取低音）。"""
    _roll_track(track)
    p = validate_project(p)
    if not 0 <= pattern_idx < len(p["patterns"]):
        raise ValueError("pattern 编号不对")
    allowed = sorted(set(scale_notes(p["root"] - 12, p["scale"], 5)))
    pat = p["patterns"][pattern_idx]
    pat[track] = [None if n is None else min(allowed, key=lambda a: (abs(a - n), a))
                  for n in pat[track]]
    return validate_project(p)


def pan_gains(pan):
    """等功率声像律：pan -1全左 / 0中间 / 1全右，返回 (左增益, 右增益)。"""
    pan = _check_range(pan, -1, 1, "声像")
    angle = (pan + 1) * math.pi / 4
    return math.cos(angle), math.sin(angle)


def mix_tracks_wav(tracks, out, master_gain=1.0, ceiling=0.95):
    """多轨混音导出立体声 WAV（学 Ardour/FL 混音台：每轨音量+声像+偏移，软限幅防削波）。
    tracks: [{path, volume=1, pan=0, offset=0}, ...] 或 [(path, volume, pan, offset), ...]"""
    if not tracks:
        raise ValueError("至少给一条轨道")
    if len(tracks) > 64:
        raise ValueError("最多 64 条轨道")
    master_gain = _check_range(master_gain, 0, 2, "主音量增益")
    ceiling = _check_range(ceiling, 0.1, 0.99, "限幅上限")
    left, right, sr = [], [], None
    for spec in tracks:
        if isinstance(spec, dict):
            path = spec.get("path"); volume = spec.get("volume", 1.0)
            pan = spec.get("pan", 0.0); offset = spec.get("offset", 0.0)
        else:
            vals = list(spec) + [1.0, 0.0, 0.0]
            path, volume, pan, offset = vals[0], vals[1], vals[2], vals[3]
        volume = _check_range(volume, 0, 2, "轨道音量")
        offset = _check_range(offset, 0, 3600, "轨道偏移秒")
        lg, rg = pan_gains(pan)
        tl, tr, tsr = read_wav_stereo(path)
        if sr is None:
            sr = tsr
        elif tsr != sr:
            raise ValueError("各轨采样率不一致，不能直接混音")
        start = int(offset * sr)
        total = max(len(left), start + len(tl))
        left += [0.0] * (total - len(left)); right += [0.0] * (total - len(right))
        for i in range(len(tl)):
            left[start + i] += tl[i] * volume * lg
            right[start + i] += tr[i] * volume * rg
    left = fx_limiter([v * master_gain for v in left], ceiling)
    right = fx_limiter([v * master_gain for v in right], ceiling)
    peak = max([abs(v) for v in left + right], default=0)
    if peak > ceiling:
        left = [v * ceiling / peak for v in left]
        right = [v * ceiling / peak for v in right]
    return write_wav_stereo(left, right, out, sr)


def export_stereo_mix(p, path, pans=None, volumes=None):
    """工程多轨立体声混音导出：分轨渲染→每轨音量/声像→效果链→限幅/标准化。"""
    p = validate_project(p)
    pans = dict(p["pan"]); pans.update(pans or {})
    volumes = volumes or {}
    bufs = _render_tracks(p)
    total = len(bufs["melody"])
    left, right = [0.0] * total, [0.0] * total
    for track in TRACKS + ("click",):
        lg, rg = pan_gains(_check_range(pans.get(track, 0.0), -1, 1, f"声像 {track}"))
        vol = _check_range(volumes.get(track, 1.0), 0, 2, f"音量 {track}")
        buf = bufs[track]
        for i in range(total):
            left[i] += buf[i] * vol * lg
            right[i] += buf[i] * vol * rg
    left = apply_fx(left, SAMPLE_RATE, p["fx"], bpm=p["bpm"])
    right = apply_fx(right, SAMPLE_RATE, p["fx"], bpm=p["bpm"])
    peak = max([abs(v) for v in left + right], default=0)
    if peak > 0:
        gain = p["volume"] * 0.89 / peak if p["fx"]["normalize"] else \
            p["volume"] * (0.89 / peak if peak > 0.89 else 1.0)
        left = [v * gain for v in left]; right = [v * gain for v in right]
    return write_wav_stereo(left, right, path)


def tempo_table(bpm):
    """节拍助手（学 LMMS Tap Tempo/延迟同步）：各音符时值毫秒/秒/Hz，附点与三连音。"""
    bpm = _check_range(bpm, 30, 300, "BPM")
    quarter_ms = 60000.0 / bpm
    def entry(factor):
        ms = quarter_ms * factor
        return {"ms": round(ms, 2), "seconds": round(ms / 1000, 4),
                "hz": round(1000 / ms, 3) if ms else None}
    return {"bpm": bpm, "bar_4_4": entry(4), "whole": entry(4), "half": entry(2),
            "quarter": entry(1), "eighth": entry(0.5), "sixteenth": entry(0.25),
            "dotted_eighth": entry(0.75), "eighth_triplet": entry(1 / 3),
            "dotted_quarter": entry(1.5), "step_16th": entry(0.25),
            "reverb_predelay_64th": entry(0.0625)}


def tap_tempo(timestamps):
    """敲击测速：给一串敲击时刻(秒)，返回 BPM（学 LMMS Tap Tempo）。"""
    ts = [_finite(t, "敲击时刻") for t in timestamps]
    if len(ts) < 2:
        raise ValueError("至少敲两下才能测 BPM")
    intervals = [b - a for a, b in zip(ts, ts[1:])]
    if any(i <= 0 for i in intervals):
        raise ValueError("敲击时刻要递增")
    bpm = 60.0 / (sum(intervals) / len(intervals))
    return round(_check_range(bpm, 30, 300, "测得 BPM"), 1)


def chord_quality(intervals):
    iv = tuple(intervals)
    return {(0, 4, 7): "major", (0, 3, 7): "minor", (0, 3, 6): "diminished",
            (0, 4, 8): "augmented"}.get(iv, "other")


def scale_helper(root=60, scale="major"):
    """音阶助手（学 FL/LMMS 音阶高亮+和弦提示）：音阶音、每级三和弦与常用走向。"""
    if scale not in SCALES:
        raise ValueError(f"未知音阶：{scale}")
    root = int(_check_range(root, 0, 127, "根音 MIDI"))
    notes = scale_notes(root, scale, 1)
    roman = ["I", "II", "III", "IV", "V", "VI", "VII"]
    chords = []
    for degree in range(len(SCALES[scale])):
        base, intervals = chord_for_degree(root, scale, degree)
        quality = chord_quality(intervals)
        suffix = {"major": "", "minor": "m", "diminished": "dim", "augmented": "aug"}.get(quality, "")
        chords.append({"degree": degree, "roman": roman[degree],
                       "name": NOTE_NAMES[base % 12] + suffix, "quality": quality,
                       "root": base, "notes": [base + iv for iv in intervals],
                       "note_names": [note_name(base + iv) for iv in intervals]})
    return {"root": root, "root_name": note_name(root), "scale": scale,
            "scale_name": SCALE_NAMES[scale], "notes": notes,
            "note_names": [note_name(n) for n in notes], "chords": chords,
            "suggested_progressions": [k for k in PROGRESSIONS]}


# ---------- v1.5 MIDI 导入 / 音频分析 / 和弦检测 ----------
# 学 LMMS 的 MIDI 导入导出与频谱分析仪、FL Studio 2026 的 Chord Detection、
# Ardour 9 的频谱分析窗、Audacity 的频谱/响度分析、libsonare 的分析思路；
# 全部纯标准库自写，不抄代码（见 RESEARCH.md v1.5 节）。

_DRUM_MAP = {35: "kick", 36: "kick", 38: "snare", 39: "snare", 37: "snare",
             40: "snare", 41: "snare", 43: "snare", 45: "snare", 47: "snare",
             48: "snare", 50: "snare", 42: "hat", 44: "hat", 46: "hat",
             49: "hat", 57: "hat", 51: "hat", 59: "hat"}


def _read_vlq(data, pos, end):
    """读 MIDI 变长量；截断/过长抛人话 ValueError。返回 (值, 新位置)。"""
    value = 0
    for _ in range(4):
        if pos >= end:
            raise ValueError("MIDI 文件截断：变长量还没读完就到结尾了")
        byte = data[pos]; pos += 1
        value = (value << 7) | (byte & 0x7F)
        if not byte & 0x80:
            return value, pos
    raise ValueError("MIDI 文件损坏：变长量超过 4 字节")


def _parse_midi_tracks(data):
    """解析 SMF 头与各轨事件。返回 (ppq, tempo_us或None, notes, lyrics, warnings)。
    notes: [(起始tick, 结束tick, 通道, 音高, 力度)]；lyrics: [(tick, 文本)]。"""
    if len(data) < 14 or data[:4] != b"MThd":
        raise ValueError("这不是 MIDI 文件（缺少 MThd 文件头）")
    header_len = struct.unpack(">I", data[4:8])[0]
    if header_len < 6 or 8 + header_len > len(data):
        raise ValueError("MIDI 文件截断：文件头不完整")
    fmt, n_tracks, division = struct.unpack(">HHH", data[8:14])
    if fmt not in (0, 1):
        raise ValueError(f"不支持的 MIDI 格式 type {fmt}（只支持 type 0/1）")
    if division & 0x8000:
        raise ValueError("不支持 SMPTE 时间码 division 的 MIDI（只支持 PPQ 每拍 tick 数）")
    if division == 0:
        raise ValueError("MIDI 文件损坏：PPQ division 为 0")
    pos = 8 + header_len
    tempo_us, tempo_tick = None, None
    notes, lyrics, warnings = [], [], []
    tracks_seen = 0
    while pos + 8 <= len(data) and tracks_seen < max(n_tracks, 1):
        chunk_type = data[pos:pos + 4]
        chunk_len = struct.unpack(">I", data[pos + 4:pos + 8])[0]
        pos += 8
        if pos + chunk_len > len(data):
            raise ValueError("MIDI 文件截断：轨道数据不完整（文件可能没下载完）")
        if chunk_type != b"MTrk":
            pos += chunk_len  # 跳过未知块
            continue
        tracks_seen += 1
        end = pos + chunk_len
        tick, running = 0, None
        active = {}  # (通道, 音高) -> [(起始tick, 力度), ...] 先进先出配对
        while pos < end:
            delta, pos = _read_vlq(data, pos, end)
            tick += delta
            if pos >= end:
                raise ValueError("MIDI 文件截断：事件还没读完")
            status = data[pos]
            if status < 0x80:
                if running is None:
                    raise ValueError("MIDI 文件损坏：running status 前没有状态字节")
                status = running
            else:
                pos += 1
                running = status if status < 0xF0 else None
            if status == 0xFF:  # meta 事件
                if pos >= end:
                    raise ValueError("MIDI 文件截断：meta 事件不完整")
                meta_type = data[pos]; pos += 1
                meta_len, pos = _read_vlq(data, pos, end)
                if pos + meta_len > end:
                    raise ValueError("MIDI 文件截断：meta 事件数据不完整")
                payload = data[pos:pos + meta_len]; pos += meta_len
                if meta_type == 0x51 and meta_len == 3:
                    us = int.from_bytes(payload, "big")
                    if us > 0 and (tempo_tick is None or tick < tempo_tick):
                        tempo_us, tempo_tick = us, tick
                elif meta_type == 0x05 and payload:
                    try:
                        lyrics.append((tick, payload.decode("utf-8", "replace")))
                    except Exception:
                        pass
                elif meta_type == 0x58 and meta_len >= 2:
                    if payload[0] != 4 or payload[1] != 2:
                        warnings.append("原曲不是 4/4 拍，按 4/4（16 步/小节）量化，节奏可能错位")
                elif meta_type == 0x2F:
                    pos = end
                    break
            elif status in (0xF0, 0xF7):  # SysEx，跳过
                sysex_len, pos = _read_vlq(data, pos, end)
                if pos + sysex_len > end:
                    raise ValueError("MIDI 文件截断：SysEx 数据不完整")
                pos += sysex_len
            elif 0x80 <= status <= 0xEF:  # 通道事件
                kind, channel = status & 0xF0, status & 0x0F
                n_data = 1 if kind in (0xC0, 0xD0) else 2
                if pos + n_data > end:
                    raise ValueError("MIDI 文件截断：通道事件不完整")
                d1, d2 = data[pos], (data[pos + 1] if n_data == 2 else 0)
                if d1 >= 0x80 or (n_data == 2 and d2 >= 0x80):
                    raise ValueError("MIDI 文件损坏：数据字节不该带最高位")
                pos += n_data
                if kind == 0x90 and d2 > 0:  # note on
                    active.setdefault((channel, d1), []).append((tick, d2))
                elif kind == 0x80 or (kind == 0x90 and d2 == 0):  # note off（含力度0）
                    queue = active.get((channel, d1))
                    if queue:
                        start, vel = queue.pop(0)
                        notes.append((start, max(tick, start + 1), channel, d1, vel))
            else:
                raise ValueError(f"MIDI 文件损坏：未知状态字节 0x{status:02X}")
        for (channel, pitch), queue in active.items():  # 没关的音关在轨尾
            for start, vel in queue:
                notes.append((start, max(tick, start + 1), channel, pitch, vel))
        pos = end
    if tracks_seen == 0:
        raise ValueError("MIDI 文件里没有轨道数据（MTrk）")
    return division, tempo_us, notes, lyrics, warnings


def import_midi_info(path):
    """导入 MIDI 为工程，返回 (project, info)。info 说明截断/忽略/警告，不静默丢东西。
    量化到 16 步/小节、每小节一个 pattern（上限 16 小节，超出截断并在 info 说明）；
    通道 10(索引9) 鼓映射 kick/snare/hat；自家导出式多通道(0旋律/1低音/2和弦齐全)
    按通道分轨，其余情况按音高分轨（<55 低音、>=55 旋律，和弦轨留空）。"""
    if not Path(path).exists():
        raise ValueError(f"MIDI 文件不存在：{path}")
    data = Path(path).read_bytes()
    if not data:
        raise ValueError("MIDI 文件是空的")
    ppq, tempo_us, notes, lyrics, warnings = _parse_midi_tracks(data)
    bpm = round(60_000_000 / tempo_us) if tempo_us else 120
    if not tempo_us:
        warnings.append("文件里没有 tempo 标记，BPM 按 120")
    if not 30 <= bpm <= 300:
        warnings.append(f"原曲 BPM {bpm} 超出 30-300，已钳到 {max(30, min(300, bpm))}")
        bpm = max(30, min(300, bpm))
    step_ticks = ppq / 4.0  # 16 分音符一步
    melodic_channels = {ch for (_, _, ch, _, _) in notes if ch != 9}
    channel_mode = {0, 1, 2} <= melodic_channels
    placed = {}   # (小节, 轨, 步) -> (音高, 音长步, 力度)；pad 存音高列表
    drums = {}    # (小节, 鼓, 步) -> True
    total_bars = 1
    ignored_drums = collisions = 0
    for start, stop, channel, pitch, vel in sorted(notes):
        step = int(round(start / step_ticks))
        bar, in_bar = divmod(step, STEPS)
        total_bars = max(total_bars, bar + 1)
        if bar >= 16:
            continue
        dur_steps = max(1.0, (stop - start) / step_ticks)
        length = 1 if dur_steps < 1.5 else (2 if dur_steps < 3 else 4)
        velocity = round(max(0.05, min(1.0, vel / 110.0)), 3)
        if channel == 9:
            drum = _DRUM_MAP.get(pitch)
            if drum is None:
                ignored_drums += 1
                continue
            drums[(bar, drum, in_bar)] = True
            continue
        if channel_mode and channel in (0, 1, 2):
            track = ("melody", "bass", "pad")[channel]
        else:
            track = "bass" if pitch < 55 else "melody"
        key = (bar, track, in_bar)
        if track == "pad":
            cur = placed.setdefault(key, ([], length, velocity))
            if pitch not in cur[0]:
                cur[0].append(pitch)
            placed[key] = (cur[0], max(cur[1], length), max(cur[2], velocity))
        else:
            cur = placed.get(key)
            if cur is not None:
                collisions += 1
                if velocity <= cur[2]:
                    continue
            placed[key] = (pitch, length, velocity)
    n_bars = min(total_bars, 16)
    truncated = total_bars > 16
    if truncated:
        warnings.append(f"原曲 {total_bars} 小节超过上限 16，只导入前 16 小节")
    if ignored_drums:
        warnings.append(f"{ignored_drums} 个不认识的鼓音被忽略（只映射底鼓/军鼓/踩镲类）")
    if collisions:
        warnings.append(f"{collisions} 处同一步多音重叠，每步只保留力度最大的一个")
    patterns = []
    for bar in range(n_bars):
        pat = empty_pattern(chr(65 + bar % 26))
        for track in ("melody", "bass", "pad"):
            for step in range(STEPS):
                got = placed.get((bar, track, step))
                if got is None:
                    continue
                pitches, length, velocity = got
                if track == "pad":
                    pitches = sorted(pitches)
                    pat["pad"][step] = pitches[0]
                    pat["chord_intervals"][step] = [p - pitches[0] for p in pitches]
                else:
                    pat[track][step] = pitches
                pat["lengths"][track][step] = length
                pat["velocity"][track][step] = velocity
        for drum in DRUMS:
            for step in range(STEPS):
                pat["drums"][drum][step] = bool(drums.get((bar, drum, step)))
        patterns.append(pat)
    project = new_project(bpm=bpm)
    project["patterns"] = patterns
    project["arrangement"] = list(range(n_bars))
    project["bars"] = n_bars
    lyric_lines = [""] * n_bars
    for tick, text in lyrics:
        bar = int(round(tick / step_ticks)) // STEPS
        if 0 <= bar < n_bars and text.strip():
            lyric_lines[bar] = (lyric_lines[bar] + " " + text.strip()).strip()
    project["lyrics"] = lyric_lines
    project = validate_project(project)
    info = {"bpm": bpm, "ppq": ppq, "notes": len(notes), "bars": n_bars,
            "total_bars": total_bars, "truncated": truncated,
            "channel_mode": channel_mode, "warnings": warnings}
    return project, info


def import_midi(path):
    """导入 MIDI（type 0/1、PPQ）为工程 dict；细节/警告见 import_midi_info。"""
    return import_midi_info(path)[0]


def _fft(values):
    """迭代 radix-2 FFT（自写，标准库 cmath 级别运算）；len 须为 2 的幂。"""
    n = len(values)
    if n == 1:
        return list(values)
    j = 0
    a = list(values)
    for i in range(1, n):  # 位反转置换
        bit = n >> 1
        while j & bit:
            j ^= bit; bit >>= 1
        j |= bit
        if i < j:
            a[i], a[j] = a[j], a[i]
    size = 2
    while size <= n:
        ang = -2 * math.pi / size
        wlen = complex(math.cos(ang), math.sin(ang))
        for i in range(0, n, size):
            w = 1 + 0j
            half = size // 2
            for k in range(half):
                u, v = a[i + k], a[i + k + half] * w
                a[i + k], a[i + k + half] = u + v, u - v
                w *= wlen
        size <<= 1
    return a


def analyze_wav(path):
    """音频分析（学 LMMS/Ardour 频谱分析仪、Audacity 频谱与响度、libsonare 分析思路）：
    中段 Hann 窗 FFT 频段能量、主频、峰值/RMS dBFS、近似响度、波峰因数、静音占比、过零率。
    近似响度是 RMS 近似，不是 EBU R128 认证 LUFS，别拿去当广播交付标准。"""
    if not Path(path).exists():
        raise ValueError(f"WAV 文件不存在：{path}")
    try:
        samples, sr = read_wav(path)
    except (wave.Error, EOFError, OSError) as exc:
        raise ValueError(f"WAV 读不了（可能不是 16 位 WAV）：{exc}")
    if not samples or sr <= 0:
        raise ValueError("WAV 是空的（没有采样），没法分析")
    n = len(samples)
    peak = max(abs(v) for v in samples)
    rms = (sum(v * v for v in samples) / n) ** 0.5
    def db(v):
        return round(20 * math.log10(v), 2) if v > 0 else None
    silence_ratio = sum(1 for v in samples if abs(v) < 0.001) / n
    crossings = sum(1 for a, b in zip(samples, samples[1:]) if (a < 0) != (b < 0))
    # 中段窗口 FFT（避开开头/结尾淡化），最多 8192 点
    size = 1
    while size * 2 <= min(n, 8192):
        size *= 2
    if size < 256:
        size = 256
    start = max(0, (n - min(n, size)) // 2)
    segment = samples[start:start + size]
    windowed = [complex(v * (0.5 - 0.5 * math.cos(2 * math.pi * i / max(1, len(segment) - 1))), 0)
                for i, v in enumerate(segment)]
    windowed += [0j] * (size - len(windowed))
    spectrum = _fft(windowed)
    half = size // 2
    power = [(spectrum[k].real ** 2 + spectrum[k].imag ** 2) for k in range(half + 1)]
    band_defs = (("low", 0, 250), ("mid_low", 250, 2000),
                 ("mid_high", 2000, 6000), ("high", 6000, float("inf")))
    bands = {name: 0.0 for name, _, _ in band_defs}
    total_power = 0.0
    for k in range(1, half + 1):  # 跳过 DC，免直流偏移污染低频
        freq = k * sr / size
        total_power += power[k]
        for name, lo, hi in band_defs:
            if lo <= freq < hi:
                bands[name] += power[k]
                break
    if total_power > 0:
        bands = {name: round(v / total_power, 4) for name, v in bands.items()}
        peak_bin = max(range(1, half + 1), key=lambda k: power[k])
        # 抛物线插值细化主频
        offset = 0.0
        if 1 < peak_bin < half:
            a, b, c = power[peak_bin - 1], power[peak_bin], power[peak_bin + 1]
            denom = a - 2 * b + c
            if denom:
                offset = max(-0.5, min(0.5, 0.5 * (a - c) / denom))
        dominant_hz = round((peak_bin + offset) * sr / size, 1)
    else:
        bands = {name: 0.0 for name in bands}
        dominant_hz = None
    return {"path": str(path), "sample_rate": sr, "seconds": round(n / sr, 3),
            "peak": round(peak, 4), "peak_dbfs": db(peak),
            "rms": round(rms, 4), "rms_dbfs": db(rms),
            "approx_loudness_dbfs_rms": db(rms),
            "loudness_note": "RMS 近似响度，非 EBU R128 认证 LUFS",
            "crest_db": round(db(peak) - db(rms), 2) if peak > 0 and rms > 0 else None,
            "dominant_hz": dominant_hz, "bands": bands,
            "band_labels": {"low": "低频<250Hz", "mid_low": "中低250-2000Hz",
                            "mid_high": "中高2000-6000Hz", "high": "高频>6000Hz"},
            "silence_ratio": round(silence_ratio, 4),
            "zero_crossing_rate": round(crossings / n, 5),
            "fft_size": size}


_CHORD_TEMPLATES = [
    ((0, 4, 7), "", "大三和弦"), ((0, 3, 7), "m", "小三和弦"),
    ((0, 3, 6), "dim", "减三和弦"), ((0, 4, 8), "aug", "增三和弦"),
    ((0, 5, 7), "sus4", "挂四和弦"), ((0, 2, 7), "sus2", "挂二和弦"),
    ((0, 7), "5", "五和弦(强力和弦)"),
    ((0, 4, 7, 11), "maj7", "大七和弦"), ((0, 4, 7, 10), "7", "属七和弦"),
    ((0, 3, 7, 10), "m7", "小七和弦"), ((0, 3, 7, 11), "mMaj7", "小大七和弦"),
    ((0, 3, 6, 10), "m7b5", "半减七和弦"), ((0, 3, 6, 9), "dim7", "减七和弦"),
    ((0, 4, 8, 10), "aug7", "增属七和弦"), ((0, 4, 8, 11), "augMaj7", "增大七和弦"),
    ((0, 4, 7, 9), "6", "六和弦"), ((0, 3, 7, 9), "m6", "小六和弦"),
    ((0, 2, 4, 7), "add9", "加九和弦"), ((0, 2, 3, 7), "madd9", "小加九和弦"),
    ((0, 2, 4, 7, 10), "9", "属九和弦"), ((0, 2, 3, 7, 10), "m9", "小九和弦"),
    ((0, 2, 4, 7, 11), "maj9", "大九和弦"),
    ((0, 5, 7, 10), "7sus4", "属七挂四和弦"),
]
_INVERSION_NAMES = {0: "原位", 1: "第一转位", 2: "第二转位", 3: "第三转位", 4: "第四转位"}


def parse_note_name(text):
    """音名转 MIDI：C / C# / Db / Eb4 / F#3（无八度按 4 组，C=60）。"""
    t = str(text).strip()
    if not t or t[0].upper() not in "CDEFGAB":
        raise ValueError(f"音名不对：{text}（如 C、E、G#、Db4）")
    base = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}[t[0].upper()]
    rest = t[1:]
    if rest[:1] == "#":
        base += 1; rest = rest[1:]
    elif rest[:1] in ("b", "B"):
        base -= 1; rest = rest[1:]
    octave = 4
    if rest:
        try:
            octave = int(rest)
        except ValueError:
            raise ValueError(f"音名不对：{text}（如 C、E、G#、Db4）")
    midi = (octave + 1) * 12 + base
    if not 0 <= midi <= 127:
        raise ValueError(f"音高超出 MIDI 范围：{text}")
    return midi


def detect_chord(midis):
    """和弦检测（学 FL Studio 2026 Chord Detection）：给音高集合（MIDI 数或音名），
    识别常见三/七/九/挂留和弦名+根音+转位；认不出诚实返回 unknown+音级集合。"""
    notes = []
    for item in midis or []:
        if isinstance(item, str) and not item.strip().lstrip("-").isdigit():
            notes.append(parse_note_name(item))
        else:
            try:
                notes.append(int(item))
            except (TypeError, ValueError):
                raise ValueError(f"音高不对：{item}（给 MIDI 数如 60 或音名如 C）")
    if not notes:
        raise ValueError("至少给一个音才能检测和弦")
    if any(not 0 <= n <= 127 for n in notes):
        raise ValueError("MIDI 音高要在 0-127 之间")
    bass = min(notes)
    pcs = sorted({n % 12 for n in notes})
    result = {"known": False, "name": "unknown", "root": None, "root_name": None,
              "quality": None, "suffix": None, "bass": bass,
              "bass_name": note_name(bass), "inversion": None,
              "inversion_name": None, "pitch_classes": pcs,
              "pitch_class_names": [NOTE_NAMES[p] for p in pcs],
              "notes": sorted(set(notes)),
              "note_names": [note_name(n) for n in sorted(set(notes))]}
    if len(pcs) == 1:
        result.update(known=True, name=NOTE_NAMES[pcs[0]], root=bass,
                      root_name=NOTE_NAMES[pcs[0]], quality="单音", suffix="",
                      inversion=0, inversion_name="原位")
        return result
    candidates = []
    for root_pc in pcs:
        intervals = tuple(sorted((p - root_pc) % 12 for p in pcs))
        for priority, (template, suffix, quality) in enumerate(_CHORD_TEMPLATES):
            if intervals == template:
                candidates.append((0 if root_pc == bass % 12 else 1, priority,
                                   root_pc, template, suffix, quality))
    if not candidates:
        return result
    candidates.sort()
    _, _, root_pc, template, suffix, quality = candidates[0]
    bass_interval = (bass % 12 - root_pc) % 12
    inversion = template.index(bass_interval) if bass_interval in template else None
    name = NOTE_NAMES[root_pc] + suffix
    if inversion:
        name += "/" + NOTE_NAMES[bass % 12]
    result.update(known=True, name=name, root=root_pc, root_name=NOTE_NAMES[root_pc],
                  quality=quality, suffix=suffix, inversion=inversion,
                  inversion_name=_INVERSION_NAMES.get(inversion))
    return result
