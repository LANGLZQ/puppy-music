import argparse, json, sys
from pathlib import Path
from . import core


def _add_create_options(parser):
    parser.add_argument("--template", default=None, choices=core.TEMPLATES, help="工程模板")
    parser.add_argument("--progression", default=None, choices=list(core.PROGRESSIONS), help="和弦进行")
    parser.add_argument("--style", default="block", choices=core.ACCOMPANIMENT_STYLES, help="伴奏型")
    parser.add_argument("--instrument", default=None, choices=list(core.INSTRUMENTS), help="音色")
    parser.add_argument("--sample", default=None, help="采样 WAV 作旋律音色")
    parser.add_argument("--sample-root", type=int, default=60, help="采样原音高 MIDI")
    parser.add_argument("--count-in", type=int, default=0, help="倒数小节数 0-4")
    parser.add_argument("--metronome", action="store_true", help="全曲节拍器")
    parser.add_argument("--automation", default=None, choices=core.AUTOMATION_PRESETS, help="主音量自动化预设")
    parser.add_argument("--lyrics", default=None, help="歌词轨，多行用 | 分隔，一小节一行")
    parser.add_argument("--fx-preset", default=None, choices=list(core.FX_PRESETS), help="效果预设（EQ/混响/延迟整套）")


def _apply_create_options(p, args):
    if getattr(args, "progression", None):
        p = core.apply_accompaniment(p, args.progression, args.style)
    if getattr(args, "instrument", None):
        p = core.apply_instrument(p, args.instrument)
    if getattr(args, "sample", None):
        p = core.set_sample(p, args.sample, args.sample_root)
    if getattr(args, "count_in", 0) or getattr(args, "metronome", False):
        p["metronome"] = {"enabled": bool(args.metronome),
                          "count_in_bars": int(args.count_in), "volume": 0.5}
        p = core.validate_project(p)
    if getattr(args, "automation", None):
        p = core.apply_automation_preset(p, args.automation)
    if getattr(args, "lyrics", None):
        p = core.set_lyrics(p, args.lyrics.split("|"))
    if getattr(args, "fx_preset", None):
        p = core.apply_fx_preset(p, args.fx_preset)
    return p


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    # 允许 --pans -0.6,0.6 这类负数列表（argparse 会误认成选项）
    merged, i = [], 0
    while i < len(argv):
        if argv[i] in ("--pans", "--volumes", "--offsets") and i + 1 < len(argv):
            merged.append(f"{argv[i]}={argv[i + 1]}"); i += 2
        else:
            merged.append(argv[i]); i += 1
    argv = merged
    ap = argparse.ArgumentParser(prog="puppy-music", description="小狗音乐：步进音序、多pattern编排、自动伴奏、音色/采样、自动化、歌词轨、MIDI导入、音频分析、和弦检测、导出 WAV/MP3/MIDI/分轨/LRC（无广告）")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("gui"); sub.add_parser("version"); sub.add_parser("templates", help="列出模板/进行/音色")
    d = sub.add_parser("demo", help="生成示例曲 WAV+MIDI+工程")
    d.add_argument("--preset", default="pop", choices=core.PRESETS)
    d.add_argument("--out", default="demo")
    d.add_argument("--structure", action="store_true", help="一键整曲结构 前奏主歌副歌尾奏")
    d.add_argument("--mp3", action="store_true", help="同时导出 MP3（需 ffmpeg/lame）")
    d.add_argument("--stems", default=None, help="同时导出分轨到该目录")
    d.add_argument("--lrc", action="store_true", help="同时导出同步歌词 .lrc")
    _add_create_options(d)
    g = sub.add_parser("generate", help="随机旋律+和弦生成工程 JSON")
    g.add_argument("--preset", default="pop", choices=core.PRESETS)
    g.add_argument("--seed", type=int, default=None)
    g.add_argument("--out", default="song.json")
    g.add_argument("--structure", action="store_true")
    g.add_argument("--arrangement", default=None, help="如 \"A A B A\"")
    g.add_argument("--swing", type=float, default=None)
    _add_create_options(g)
    e = sub.add_parser("export", help="工程 JSON 导出 WAV/MP3/MIDI")
    e.add_argument("project"); e.add_argument("--wav"); e.add_argument("--midi"); e.add_argument("--mp3")
    e.add_argument("--stems", default=None, help="导出分轨到该目录（干声）")
    e.add_argument("--stems-wet", action="store_true", help="分轨带效果链")
    e.add_argument("--lrc", default=None, help="导出同步歌词到该文件")
    e.add_argument("--stereo", default=None, help="导出多轨立体声混音 WAV（音量/声像/效果链/限幅）")
    e.add_argument("--fx-preset", default=None, choices=list(core.FX_PRESETS), help="导出前应用效果预设")
    i = sub.add_parser("info", help="查看 WAV 信息"); i.add_argument("file")
    c = sub.add_parser("concat", help="拼接 WAV"); c.add_argument("files", nargs="+"); c.add_argument("-o", "--out", required=True)
    t = sub.add_parser("trim", help="裁剪 WAV"); t.add_argument("file"); t.add_argument("-o", "--out", required=True)
    t.add_argument("--start", type=float, default=0); t.add_argument("--end", type=float, default=None)
    t.add_argument("--fade-ms", type=float, default=5, help="两端微淡化毫秒防咔哒（0关闭）")
    v = sub.add_parser("volume", help="调整音量"); v.add_argument("file"); v.add_argument("-o", "--out", required=True)
    v.add_argument("--gain", type=float, default=1.0)
    s = sub.add_parser("speed", help="变速（音高一起变）"); s.add_argument("file"); s.add_argument("-o", "--out", required=True)
    s.add_argument("--factor", type=float, default=1.5)
    fx = sub.add_parser("fx", help="给 WAV 加效果链 混响/延迟/EQ")
    fx.add_argument("file"); fx.add_argument("-o", "--out", required=True)
    fx.add_argument("--preset", default=None, choices=list(core.FX_PRESETS), help="效果预设，可再用下面参数微调")
    fx.add_argument("--reverb", type=float, default=None); fx.add_argument("--delay", type=float, default=None)
    fx.add_argument("--eq-low", type=float, default=None); fx.add_argument("--eq-mid", type=float, default=None)
    fx.add_argument("--eq-high", type=float, default=None); fx.add_argument("--bpm", type=float, default=120)
    q = sub.add_parser("normalize", help="标准化音量"); q.add_argument("file"); q.add_argument("-o", "--out", required=True)
    q.add_argument("--target", type=float, default=0.89); q.add_argument("--remove-dc", action="store_true", help="去直流偏移")
    q = sub.add_parser("reverse", help="反转音频"); q.add_argument("file"); q.add_argument("-o", "--out", required=True)
    fd = sub.add_parser("fade", help="淡入淡出"); fd.add_argument("file"); fd.add_argument("-o", "--out", required=True)
    fd.add_argument("--in", dest="fade_in", type=float, default=0.5); fd.add_argument("--out-sec", type=float, default=0.5)
    fd.add_argument("--curve", default="linear", choices=("linear", "equal_power", "exponential"))
    mx = sub.add_parser("mix", help="混轨叠加（人声WAV叠伴奏）")
    mx.add_argument("base"); mx.add_argument("overlay"); mx.add_argument("-o", "--out", required=True)
    mx.add_argument("--offset", type=float, default=0); mx.add_argument("--gain", type=float, default=0.8)
    rc = sub.add_parser("record", help="录麦克风到 WAV（需 ffmpeg+麦克风）")
    rc.add_argument("-o", "--out", required=True); rc.add_argument("--seconds", type=float, default=5)
    mt = sub.add_parser("metronome", help="导出节拍器 WAV（首拍重音）")
    mt.add_argument("-o", "--out", required=True); mt.add_argument("--bpm", type=float, default=120)
    mt.add_argument("--bars", type=int, default=4)
    md = sub.add_parser("mixdown", help="多轨混音导出立体声 WAV（每轨音量/声像/偏移，限幅防削波）")
    md.add_argument("files", nargs="+"); md.add_argument("-o", "--out", required=True)
    md.add_argument("--volumes", default=None, help="逗号分隔，如 1,0.8,0.6")
    md.add_argument("--pans", default=None, help="逗号分隔 -1左..1右，如 -0.5,0,0.5")
    md.add_argument("--offsets", default=None, help="逗号分隔秒，如 0,1.5")
    rl = sub.add_parser("roll", help="钢琴卷帘编辑工程：量化/吸附音阶/复制/力度/移调")
    rl.add_argument("project"); rl.add_argument("-o", "--out", required=True)
    rl.add_argument("--pattern", type=int, default=0); rl.add_argument("--track", default="melody", choices=("melody", "bass", "pad"))
    rl.add_argument("--quantize", type=int, default=None, choices=(1, 2, 4, 8))
    rl.add_argument("--snap-scale", action="store_true")
    rl.add_argument("--copy", default=None, help="起:终:粘贴点，如 0:8:8")
    rl.add_argument("--velocity", default=None, choices=("accent", "crescendo", "decrescendo", "humanize", "flatten"))
    rl.add_argument("--transpose", type=int, default=0)
    th = sub.add_parser("theory", help="节拍/音阶助手：BPM时值表+音阶音+各级和弦")
    th.add_argument("--bpm", type=float, default=120); th.add_argument("--root", type=int, default=60)
    th.add_argument("--scale", default="major", choices=list(core.SCALES))
    wp = sub.add_parser("waveform", help="波形峰值包络预览"); wp.add_argument("file")
    wp.add_argument("--buckets", type=int, default=32)
    im = sub.add_parser("import-midi", help="导入 MIDI(type0/1) 为工程 JSON，量化16步/小节（输出已存在不覆盖，加 --force 才覆盖）")
    im.add_argument("file"); im.add_argument("-o", "--out", required=True)
    im.add_argument("--force", action="store_true", help="输出已存在时也覆盖")
    an = sub.add_parser("analyze", help="音频分析：频段能量/主频/峰值RMS/近似响度/静音占比")
    an.add_argument("file")
    ch = sub.add_parser("chord", help="和弦检测：--notes 60,64,67 或 C,E,G")
    ch.add_argument("--notes", required=True, help="逗号分隔 MIDI 数或音名，如 60,64,67 或 C,E,G")
    args = ap.parse_args(argv)
    try:
        if args.cmd in (None, "gui"):
            from .gui import run_gui
            run_gui(); return 0
        if args.cmd == "version":
            print(f"小狗音乐 v{core.VERSION}"); return 0
        if args.cmd == "templates":
            print("工程模板：", "、".join(f"{k}({v})" for k, v in core.TEMPLATE_NAMES.items()))
            print("和弦进行：", "、".join(f"{k}({v})" for k, v in core.PROGRESSION_NAMES.items()))
            print("伴奏型：", "、".join(f"{k}({v})" for k, v in core.ACCOMPANIMENT_NAMES.items()))
            print("音色：", "、".join(f"{k}({v['name']})" for k, v in core.INSTRUMENTS.items()))
            print("效果预设：", "、".join(f"{k}({v['name']})" for k, v in core.FX_PRESETS.items()))
            return 0
        if args.cmd == "demo":
            p = core.template(args.template) if args.template else core.preset(args.preset)
            if args.structure and not args.template: p = core.make_song_structure(p)
            p = _apply_create_options(p, args)
            core.save_project(p, f"{args.out}.json")
            core.export_wav(p, f"{args.out}.wav"); core.export_midi(p, f"{args.out}.mid")
            if args.mp3: print("MP3：", core.export_mp3(p, f"{args.out}.mp3"))
            if args.stems: print("分轨：", core.export_stems(p, args.stems, prefix=args.out.rsplit("/", 1)[-1]))
            if args.lrc: print("歌词：", core.export_lrc(p, f"{args.out}.lrc"))
            print(json.dumps(core.wav_info(f"{args.out}.wav"), ensure_ascii=False))
            print(f"已生成 {args.out}.wav / {args.out}.mid / {args.out}.json"); return 0
        if args.cmd == "generate":
            if args.template:
                p = core.template(args.template)
                if args.seed is not None: p = core.random_melody(p, seed=args.seed)
            else:
                p = core.random_melody(core.preset(args.preset), seed=args.seed)
            if args.structure and not args.template: p = core.make_song_structure(p)
            p = _apply_create_options(p, args)
            if args.arrangement: p = core.set_arrangement(p, args.arrangement)
            if args.swing is not None:
                p["swing"] = args.swing; p = core.validate_project(p)
            core.save_project(p, args.out); print(f"工程已保存：{args.out}"); return 0
        if args.cmd == "export":
            p = core.load_project(args.project)
            if args.fx_preset: p = core.apply_fx_preset(p, args.fx_preset)
            if args.stereo: print("立体声混音：", core.export_stereo_mix(p, args.stereo))
            if args.wav: print("WAV：", core.export_wav(p, args.wav))
            if args.midi: print("MIDI：", core.export_midi(p, args.midi))
            if args.mp3: print("MP3：", core.export_mp3(p, args.mp3))
            if args.stems: print("分轨：", core.export_stems(p, args.stems, wet=args.stems_wet))
            if args.lrc: print("歌词：", core.export_lrc(p, args.lrc))
            if not any((args.wav, args.midi, args.mp3, args.stems, args.lrc, args.stereo)):
                print("请加 --wav / --mp3 / --midi / --stems / --lrc / --stereo")
            return 0
        if args.cmd == "info":
            print(json.dumps(core.wav_info(args.file), ensure_ascii=False)); return 0
        if args.cmd == "concat":
            print(core.concat_wav(args.files, args.out)); return 0
        if args.cmd == "trim":
            print(core.trim_wav(args.file, args.out, args.start, args.end, fade_ms=args.fade_ms)); return 0
        if args.cmd == "volume":
            print(core.volume_wav(args.file, args.out, args.gain)); return 0
        if args.cmd == "speed":
            print(core.speed_wav(args.file, args.out, args.factor)); return 0
        if args.cmd == "fx":
            if args.preset:
                print(core.effect_wav_preset(args.file, args.out, args.preset, args.bpm,
                      reverb=args.reverb, delay=args.delay, eq_low=args.eq_low,
                      eq_mid=args.eq_mid, eq_high=args.eq_high)); return 0
            print(core.effect_wav(args.file, args.out,
                  0.2 if args.reverb is None else args.reverb,
                  0.1 if args.delay is None else args.delay,
                  args.eq_low or 0, args.eq_mid or 0, args.eq_high or 0, args.bpm)); return 0
        if args.cmd == "normalize":
            print(core.normalize_wav(args.file, args.out, args.target, args.remove_dc)); return 0
        if args.cmd == "reverse":
            print(core.reverse_wav(args.file, args.out)); return 0
        if args.cmd == "fade":
            print(core.fade_wav(args.file, args.out, args.fade_in, args.out_sec, args.curve)); return 0
        if args.cmd == "mix":
            print(core.mix_wav(args.base, args.overlay, args.out, args.offset, args.gain)); return 0
        if args.cmd == "record":
            print(core.record_wav(args.out, args.seconds)); return 0
        if args.cmd == "metronome":
            print(core.export_metronome(args.out, args.bpm, args.bars)); return 0
        if args.cmd == "mixdown":
            def nums(text, default):
                vals = [float(x) for x in text.split(",")] if text else []
                return vals + [default] * (len(args.files) - len(vals))
            vols, pans, offs = nums(args.volumes, 1.0), nums(args.pans, 0.0), nums(args.offsets, 0.0)
            tracks = [{"path": f, "volume": vols[i], "pan": pans[i], "offset": offs[i]}
                      for i, f in enumerate(args.files)]
            print(core.mix_tracks_wav(tracks, args.out))
            print(json.dumps(core.wav_info(args.out), ensure_ascii=False)); return 0
        if args.cmd == "roll":
            p = core.load_project(args.project)
            if args.snap_scale: p = core.snap_to_scale(p, args.pattern, args.track)
            if args.quantize: p = core.quantize_pattern(p, args.pattern, args.quantize, args.track)
            if args.copy:
                a, b, d = (int(x) for x in args.copy.split(":"))
                p = core.copy_steps(p, args.pattern, args.track, a, b, d)
            if args.velocity: p = core.edit_velocity(p, args.pattern, args.track, args.velocity)
            if args.transpose: p = core.transpose_pattern(p, args.pattern, args.transpose, track=args.track)
            print(core.save_project(p, args.out)); return 0
        if args.cmd == "theory":
            print(json.dumps({"tempo": core.tempo_table(args.bpm),
                              "scale": core.scale_helper(args.root, args.scale)},
                             ensure_ascii=False, indent=1)); return 0
        if args.cmd == "import-midi":
            if Path(args.out).exists() and not args.force:
                print(f"出错：输出已存在，不静默覆盖：{args.out}（确认要覆盖加 --force）", file=sys.stderr); return 1
            project, info = core.import_midi_info(args.file)
            print(core.save_project(project, args.out))
            print(f"导入完成：BPM {info['bpm']} · {info['bars']} 小节 · {info['notes']} 个音符"
                  + ("（已截断到前16小节）" if info["truncated"] else ""))
            for warning in info["warnings"]:
                print(f"注意：{warning}")
            return 0
        if args.cmd == "analyze":
            result = core.analyze_wav(args.file)
            print(json.dumps(result, ensure_ascii=False, indent=1))
            bands = result["bands"]
            print(f"主频 {result['dominant_hz']}Hz · 峰值 {result['peak_dbfs']}dBFS · "
                  f"RMS {result['rms_dbfs']}dBFS（近似响度，非 EBU R128 LUFS）· "
                  f"频段 低{bands['low']:.0%}/中低{bands['mid_low']:.0%}/中高{bands['mid_high']:.0%}/高{bands['high']:.0%} · "
                  f"静音占比 {result['silence_ratio']:.1%}")
            return 0
        if args.cmd == "chord":
            tokens = [t.strip() for t in args.notes.replace(" ", ",").split(",") if t.strip()]
            if not tokens:
                print("出错：--notes 不能为空，如 --notes 60,64,67 或 C,E,G", file=sys.stderr); return 1
            result = core.detect_chord(tokens)
            print(json.dumps(result, ensure_ascii=False, indent=1))
            if result["known"]:
                print(f"和弦：{result['name']}（{result['quality']}，根音 {result['root_name']}，"
                      f"低音 {result['bass_name']}，{result['inversion_name']}）")
            else:
                print(f"没认出来（unknown），音级集合：{' '.join(result['pitch_class_names'])}")
            return 0
        if args.cmd == "waveform":
            print(json.dumps(core.wav_info(args.file), ensure_ascii=False))
            for lo, hi in core.waveform_peaks(args.file, args.buckets):
                bar = "#" * max(1, int(max(abs(lo), abs(hi)) * 40))
                print(f"{lo:+.3f} {hi:+.3f} {bar}")
            return 0
    except (ValueError, OSError) as exc:
        print(f"出错：{exc}", file=sys.stderr); return 1
    return 0
