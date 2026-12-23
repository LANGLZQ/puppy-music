import json, math, struct, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from musiccore import core


class TestMusic(unittest.TestCase):
    def test_freq_and_name(self):
        self.assertAlmostEqual(core.midi_freq(69), 440.0)
        self.assertEqual(core.note_name(60), "C4")

    def test_scales(self):
        self.assertEqual(core.scale_notes(60, "pentatonic", 1), [60, 62, 64, 67, 69, 72])

    def test_validate_rejects(self):
        with self.assertRaises(ValueError):
            core.validate_project({"bpm": 999})
        with self.assertRaises(ValueError):
            core.validate_project({"scale": "nope"})

    def test_waveforms_and_adsr(self):
        for w in core.WAVEFORMS:
            s = core.synth_note(60, 0.1, w)
            self.assertEqual(len(s), 4410)
            self.assertLessEqual(max(abs(v) for v in s), 0.81)

    def test_drums(self):
        for d in core.DRUMS:
            s = core.synth_drum(d)
            self.assertGreater(len(s), 1000)
            self.assertGreater(max(abs(v) for v in s), 0.1)

    def test_presets_in_scale(self):
        for name in core.PRESETS:
            p = core.preset(name)
            allowed = set(core.scale_notes(p["root"], p["scale"], 2))
            self.assertTrue(all(n in allowed for n in p["melody"] if n is not None), name)
            self.assertTrue(any(p["drums"]["kick"]), name)

    def test_random_melody_seed(self):
        a = core.random_melody(core.new_project(), seed=1)["melody"]
        b = core.random_melody(core.new_project(), seed=1)["melody"]
        self.assertEqual(a, b)

    def test_chord_progression(self):
        p = core.apply_chord_progression(core.new_project())
        self.assertIsNotNone(p["pad"][0]); self.assertIsNotNone(p["bass"][0])

    def test_render_no_clip_and_duration(self):
        p = core.preset("pop")
        s = core.render(p)
        self.assertLessEqual(max(abs(v) for v in s), 0.9)
        expect = core.step_seconds(p["bpm"]) * 16 * p["bars"]
        self.assertAlmostEqual(len(s) / core.SAMPLE_RATE, expect + 1.2, delta=0.3)  # +混响尾巴

    def test_export_wav_midi_project(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td); p = core.preset("chinese")
            core.export_wav(p, td / "a.wav"); core.export_midi(p, td / "a.mid")
            core.save_project(p, td / "a.json")
            self.assertEqual((td / "a.wav").read_bytes()[:4], b"RIFF")
            self.assertEqual((td / "a.mid").read_bytes()[:4], b"MThd")
            self.assertEqual(core.load_project(td / "a.json")["bpm"], p["bpm"])
            info = core.wav_info(td / "a.wav")
            self.assertGreater(info["seconds"], 1); self.assertLessEqual(info["peak"], 0.9)

    def test_midi_tracks(self):
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "a.mid"
            core.export_midi(core.preset("electronic"), f)
            data = f.read_bytes()
            fmt, ntrk, tpq = struct.unpack(">HHH", data[8:14])
            self.assertEqual((fmt, tpq), (1, 480)); self.assertEqual(ntrk, 5)

    def test_audio_edit(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            core.export_wav(core.preset("pop"), td / "a.wav")
            core.concat_wav([td / "a.wav", td / "a.wav"], td / "c.wav")
            self.assertAlmostEqual(core.wav_info(td / "c.wav")["seconds"],
                                   core.wav_info(td / "a.wav")["seconds"] * 2, delta=0.05)
            core.trim_wav(td / "a.wav", td / "t.wav", 0, 1.0)
            self.assertAlmostEqual(core.wav_info(td / "t.wav")["seconds"], 1.0, delta=0.02)
            core.volume_wav(td / "a.wav", td / "v.wav", 0.5)
            self.assertLess(core.wav_info(td / "v.wav")["peak"], core.wav_info(td / "a.wav")["peak"])
            core.speed_wav(td / "a.wav", td / "s.wav", 2.0)
            self.assertAlmostEqual(core.wav_info(td / "s.wav")["seconds"],
                                   core.wav_info(td / "a.wav")["seconds"] / 2, delta=0.05)
            with self.assertRaises(ValueError):
                core.trim_wav(td / "a.wav", td / "x.wav", 5, 4)



class TestV11Arrangement(unittest.TestCase):
    def test_legacy_project_compat(self):
        old = {"bpm": 100, "melody": [60] + [None] * 15,
               "drums": {"kick": [True] + [False] * 15}}
        p = core.validate_project(old)
        self.assertEqual(len(p["patterns"]), 1)
        self.assertEqual(p["patterns"][0]["melody"][0], 60)
        self.assertTrue(p["patterns"][0]["drums"]["kick"][0])

    def test_arrangement_and_structure(self):
        p = core.make_song_structure(core.preset("pop"))
        self.assertEqual(len(p["patterns"]), 4)
        self.assertEqual(core.arrangement_text(p), "B B A A C C A A C C D D")
        self.assertFalse(any(p["patterns"][1]["drums"]["kick"]))  # 前奏去鼓
        self.assertEqual([n for n in p["patterns"][3]["melody"] if n], [])  # 尾奏无旋律
        q = core.set_arrangement(p, "A C")
        self.assertEqual(q["bars"], 2)
        with self.assertRaises(ValueError):
            core.set_arrangement(p, "A Z")
        with self.assertRaises(ValueError):
            core.set_arrangement(p, "")

    def test_pattern_ops(self):
        p = core.add_pattern(core.preset("pop"), clone_from=0)
        self.assertEqual(len(p["patterns"]), 2)
        p = core.transpose_pattern(p, 1, 2)
        a = [n for n in p["patterns"][0]["melody"] if n]
        b = [n for n in p["patterns"][1]["melody"] if n]
        self.assertEqual(b, [n + 2 for n in a])
        p = core.delete_pattern(p, 1)
        self.assertEqual(len(p["patterns"]), 1)
        with self.assertRaises(ValueError):
            core.delete_pattern(p, 0)

    def test_piano_roll_note_length_velocity(self):
        p = core.set_note(core.new_project(), 0, "melody", 0, 72, length=4, velocity=0.5)
        pat = p["patterns"][0]
        self.assertEqual((pat["melody"][0], pat["lengths"]["melody"][0]), (72, 4))
        self.assertAlmostEqual(pat["velocity"]["melody"][0], 0.5)
        p2 = core.set_note(p, 0, "melody", 0, None)
        self.assertIsNone(p2["patterns"][0]["melody"][0])

    def test_render_arrangement_duration_and_swing(self):
        p = core.make_song_structure(core.preset("electronic"))
        s = core.render(p)
        expect = core.step_seconds(p["bpm"]) * 16 * 12
        self.assertAlmostEqual(len(s) / core.SAMPLE_RATE, expect + 1.2, delta=0.3)  # +混响尾巴
        self.assertLessEqual(max(abs(v) for v in s), 0.9)
        p["swing"] = 0.5
        s2 = core.render(core.validate_project(p))
        self.assertTrue(any(abs(a-b) > 1e-6 for a, b in zip(s, s2)))

    def test_midi_arrangement_longer(self):
        with tempfile.TemporaryDirectory() as td:
            a, b = Path(td) / "a.mid", Path(td) / "b.mid"
            core.export_midi(core.preset("pop"), a)
            core.export_midi(core.make_song_structure(core.preset("pop")), b)
            self.assertGreater(b.stat().st_size, a.stat().st_size)


class TestV12FxSynthExport(unittest.TestCase):
    def test_delay_echo_position(self):
        imp = [1.0] + [0.0] * 44100
        d = core.fx_delay(imp, 44100, 0.5, bpm=120)
        echo = max(range(1000, len(d)), key=lambda i: abs(d[i]))
        self.assertEqual(echo, int(44100 * 0.375))  # 附点八分 @120BPM
        self.assertGreater(d[echo], 0.4)

    def test_reverb_tail_and_limiter(self):
        imp = [1.0] + [0.0] * 44100
        r = core.fx_reverb(imp, 44100, 0.5)
        self.assertGreater(sum(v * v for v in r[2000:]), 0.01)  # 有混响尾巴
        self.assertLessEqual(max(abs(v) for v in core.fx_limiter([5.0, -5.0])), 0.96)

    def test_eq_boosts_low(self):
        sr = 44100
        low = [0.5 * __import__("math").sin(2 * 3.14159 * 100 * i / sr) for i in range(sr // 2)]
        boosted = core.fx_eq(low, sr, low=12)
        rms = lambda x: (sum(v * v for v in x[5000:]) / len(x[5000:])) ** 0.5
        self.assertGreater(rms(boosted), rms(low) * 1.5)

    def test_synth_detune_sub_filter(self):
        plain = core.synth_note(60, 0.2, "sawtooth")
        rich = core.synth_note(60, 0.2, "sawtooth", detune=15, sub=0.4, cutoff=2000)
        self.assertNotEqual(plain, rich)
        self.assertLessEqual(max(abs(v) for v in rich), 0.81)

    def test_mixer_and_fx_in_render(self):
        p = core.preset("pop")
        p["mixer"]["drums"] = 0.0
        p = core.validate_project(p)
        a = core.render(p)
        p["fx"]["reverb"] = 0.0; p["fx"]["delay"] = 0.0
        b = core.render(core.validate_project(p))
        self.assertTrue(any(abs(x - y) > 1e-6 for x, y in zip(a, b)))
        self.assertLessEqual(max(abs(v) for v in a), 0.9)

    def test_mp3_export_or_honest_error(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "a.mp3"
            if core.find_mp3_encoder():
                core.export_mp3(core.preset("chinese"), out)
                head = out.read_bytes()[:3]
                self.assertTrue(head == b"ID3" or head[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"), head)
                self.assertGreater(out.stat().st_size, 10000)
            else:
                with self.assertRaises(ValueError):
                    core.export_mp3(core.preset("chinese"), out)

    def test_audio_edit_v12(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            core.write_wav([0.1, -0.2, 0.3] * 1000, td / "a.wav")
            core.normalize_wav(td / "a.wav", td / "n.wav")
            self.assertAlmostEqual(core.wav_info(td / "n.wav")["peak"], 0.89, delta=0.01)
            core.reverse_wav(td / "a.wav", td / "r.wav")
            s, _ = core.read_wav(td / "r.wav")
            self.assertAlmostEqual(s[0], 0.3, delta=0.01)
            core.fade_wav(td / "n.wav", td / "f.wav", 0.01, 0.01)
            sf, _ = core.read_wav(td / "f.wav")
            self.assertAlmostEqual(sf[0], 0.0, delta=0.01)
            core.mix_wav(td / "a.wav", td / "a.wav", td / "m.wav", offset=0.05)
            self.assertGreater(core.wav_info(td / "m.wav")["seconds"],
                               core.wav_info(td / "a.wav")["seconds"])
            core.effect_wav(td / "a.wav", td / "fx.wav", reverb=0.3, delay=0.2)
            self.assertAlmostEqual(core.wav_info(td / "fx.wav")["seconds"],
                                   core.wav_info(td / "a.wav")["seconds"] + 1.2, delta=0.05)
            core.write_wav([0.0] * 100, td / "silence.wav")
            with self.assertRaises(ValueError):
                core.normalize_wav(td / "silence.wav", td / "x.wav")

    def test_record_without_ffmpeg_honest(self):
        orig = core.shutil.which
        core.shutil.which = lambda name: None
        try:
            with self.assertRaises(ValueError) as ctx:
                core.record_wav("/tmp/should-not-exist.wav", 1)
            self.assertIn("ffmpeg", str(ctx.exception))
        finally:
            core.shutil.which = orig


def _fast(p):
    """加速渲染的工程：240BPM 单小节无效果。"""
    p = core.validate_project(p)
    p["arrangement"] = [0]
    p["bpm"] = 240
    p["fx"].update(reverb=0.0, delay=0.0)
    return core.validate_project(p)


class TestV13(unittest.TestCase):
    def test_accompaniment_styles_and_chord_quality(self):
        # 大调 vi 是小三和弦（3 半音），旧版一律大三是错的
        self.assertEqual(core.chord_for_degree(60, "major", 5), (69, [0, 3, 7]))
        self.assertEqual(core.chord_for_degree(60, "major", 0), (60, [0, 4, 7]))
        for prog in core.PROGRESSIONS:
            for style in core.ACCOMPANIMENT_STYLES:
                p = core.apply_accompaniment(core.new_project(), prog, style)
                self.assertTrue(any(n is not None for n in p["pad"]), (prog, style))
                self.assertTrue(any(n is not None for n in p["bass"]), (prog, style))
        arp = core.apply_accompaniment(core.new_project(), "pop", "arp")
        self.assertEqual(arp["patterns"][0]["chord_intervals"][0], [0])  # 琶音单音
        with self.assertRaises(ValueError):
            core.apply_accompaniment(core.new_project(), "nope")
        with self.assertRaises(ValueError):
            core.apply_accompaniment(core.new_project(), "pop", "nope")

    def test_instruments_and_templates(self):
        for name in core.INSTRUMENTS:
            p = core.apply_instrument(core.new_project(), name)
            self.assertEqual(p["instrument"], name)
            self.assertEqual(p["waveform"], core.INSTRUMENTS[name]["waveform"])
        with self.assertRaises(ValueError):
            core.apply_instrument(core.new_project(), "nope")
        for name in core.TEMPLATES:
            p = core.template(name)
            self.assertEqual(len(p["lyrics"]), len(p["arrangement"]), name)
            self.assertTrue(any(n is not None for n in p["patterns"][0]["melody"]), name)
        self.assertEqual(len(core.template("pop_song")["arrangement"]), 12)
        self.assertTrue(core.template("pop_song")["automation"]["master"])

    def test_automation_envelope(self):
        self.assertEqual(core.automation_gain([], 3), 1.0)
        self.assertAlmostEqual(core.automation_gain([[0, 0.0], [2, 1.0]], 1), 0.5)
        self.assertAlmostEqual(core.automation_gain([[0, 0.0], [2, 1.0]], 9), 1.0)
        p = _fast(core.preset("pop"))
        quiet = core.render(core.set_automation(p, "master", [[0, 0.0], [1, 0.0]]))
        loud = core.render(p)
        rms = lambda x: (sum(v * v for v in x) / len(x)) ** 0.5
        self.assertLess(rms(quiet), rms(loud) * 0.5)
        with self.assertRaises(ValueError):
            core.set_automation(p, "nope", [[0, 1]])
        with self.assertRaises(ValueError):
            core.validate_project({"automation": {"master": [["x"]]}})

    def test_metronome_countin_and_stems(self):
        click = core.metronome_samples(240, 2)
        self.assertAlmostEqual(len(click) / core.SAMPLE_RATE, 2.0, delta=0.05)
        self.assertGreater(max(abs(v) for v in click[:2000]), 0.1)  # 首拍重音在开头
        p = _fast(core.preset("pop"))
        base = core.render(p)
        p["metronome"] = {"enabled": True, "count_in_bars": 1, "volume": 0.5}
        p = core.validate_project(p)
        with_count = core.render(p)
        self.assertAlmostEqual((len(with_count) - len(base)) / core.SAMPLE_RATE,
                               core.bar_seconds(p), delta=0.05)
        with tempfile.TemporaryDirectory() as td:
            stems = core.export_stems(p, td, prefix="x")
            self.assertEqual(set(stems), {"melody", "bass", "pad", "drums", "click"})
            secs = {core.wav_info(v)["seconds"] for v in stems.values()}
            self.assertEqual(len(secs), 1)  # 分轨同长对齐
            for v in stems.values():
                self.assertLessEqual(core.wav_info(v)["peak"], 0.96)

    def test_sample_instrument(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            core.write_wav(core.synth_note(60, 0.4, "sine", 0.8), td / "s.wav")
            p = _fast(core.preset("pop"))
            sampled = core.render(core.set_sample(p, str(td / "s.wav"), 60))
            self.assertGreater(max(abs(v) for v in sampled), 0.1)
            self.assertNotEqual(sampled, core.render(p))
            with self.assertRaises(ValueError):
                core.set_sample(p, str(td / "missing.wav"))
            core.write_wav([0.0] * 1000, td / "silence.wav")
            with self.assertRaises(ValueError):
                core.set_sample(p, str(td / "silence.wav"))

    def test_lyrics_lrc_and_midi_arrangement(self):
        p = core.make_song_structure(core.preset("pop"))
        p = core.set_lyrics(p, ["第一句", "第二句"])
        self.assertEqual(len(p["lyrics"]), 12)
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            core.export_lrc(p, td / "a.lrc")
            text = (td / "a.lrc").read_text(encoding="utf-8")
            self.assertIn("[00:00.00]第一句", text)
            self.assertIn("第二句", text)
            # MIDI 跟编排：副歌 pattern C 旋律升八度应出现在 MIDI 里，旧版只有 pattern A
            core.export_midi(p, td / "a.mid")
            data = (td / "a.mid").read_bytes()
            chorus_notes = [n for n in p["patterns"][2]["melody"] if n is not None]
            self.assertTrue(chorus_notes)
            self.assertIn(bytes([0x90, chorus_notes[0]]), data)
            self.assertIn("第一句".encode("utf-8"), data)  # 歌词 meta 事件
            # 音长/力度进 MIDI：长音力度 0.5 -> velocity 55
            q = core.set_note(core.new_project(), 0, "melody", 0, 72, length=4, velocity=0.5)
            core.export_midi(q, td / "b.mid")
            self.assertIn(bytes([0x90, 72, 55]), (td / "b.mid").read_bytes())

    def test_old_project_compat_v13(self):
        old = {"bpm": 100, "version": "1.2.0", "melody": [60] + [None] * 15}
        p = core.validate_project(old)
        self.assertEqual(p["version"], "1.5.0")
        self.assertEqual(p["lyrics"], [""] * 4)
        self.assertEqual(p["automation"]["master"], [])
        self.assertFalse(p["metronome"]["enabled"])


class TestV14(unittest.TestCase):
    def test_fx_presets_apply_and_override(self):
        for name in core.FX_PRESETS:
            p = core.apply_fx_preset(core.new_project(), name)
            self.assertEqual(p["fx_preset"], name)
            self.assertEqual(p["fx"]["reverb"], core.FX_PRESETS[name]["reverb"])
        p = core.apply_fx_preset(core.new_project(), "warm_hall", reverb=0.1)
        self.assertEqual(p["fx"]["reverb"], 0.1)  # 预设可微调
        with self.assertRaises(ValueError):
            core.apply_fx_preset(core.new_project(), "nope")
        with self.assertRaises(ValueError):
            core.get_fx_preset("dry", reverb=9)  # 越界防爆音
        with self.assertRaises(ValueError):
            core.apply_fx([0.1] * 10, 44100, {"eq_low": float("nan")})

    def test_waveform_edit_roundtrip(self):
        import math as _m
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            sr = 8000
            tone = [0.25 * _m.sin(2 * _m.pi * 440 * i / sr) + 0.1 for i in range(sr)]  # 带 DC
            core.write_wav(tone, td / "a.wav", sr)
            core.trim_wav(td / "a.wav", td / "t.wav", 0.25, 0.75, fade_ms=10)
            seg, _ = core.read_wav(td / "t.wav")
            self.assertAlmostEqual(len(seg) / sr, 0.5, delta=0.01)
            self.assertAlmostEqual(seg[0], 0.0, delta=0.02)  # 微淡化防咔哒
            core.fade_wav(td / "a.wav", td / "f.wav", 0.2, 0.2, curve="equal_power")
            faded, _ = core.read_wav(td / "f.wav")
            self.assertAlmostEqual(faded[0], 0.0, delta=0.01)
            self.assertLess(abs(faded[-1]), 0.02)
            core.normalize_wav(td / "a.wav", td / "n.wav", target=0.89, remove_dc=True)
            info = core.wav_info(td / "n.wav")
            self.assertAlmostEqual(info["peak"], 0.89, delta=0.01)
            self.assertAlmostEqual(info["dc_offset"], 0.0, delta=0.01)
            peaks = core.waveform_peaks(td / "a.wav", 8)
            self.assertEqual(len(peaks), 8)
            self.assertGreater(max(hi for _lo, hi in peaks), 0.3)
            with self.assertRaises(ValueError):
                core.trim_wav(td / "a.wav", td / "x.wav", -1, 0.5)
            with self.assertRaises(ValueError):
                core.fade_wav(td / "a.wav", td / "x.wav", 0.1, 0.1, curve="nope")
            with self.assertRaises(ValueError):
                core.normalize_wav(td / "a.wav", td / "x.wav", target=2)

    def test_piano_roll_quantize_copy_velocity_snap(self):
        p = core.new_project()
        p = core.set_note(p, 0, "melody", 1, 61, velocity=0.6)   # C# 跑调+ off-grid
        p = core.set_note(p, 0, "melody", 5, 64, velocity=0.9)
        p = core.snap_to_scale(p, 0, "melody")
        self.assertEqual(p["patterns"][0]["melody"][1], 60)  # 吸附到 C
        p = core.quantize_pattern(p, 0, grid=2, track="melody")
        mel = p["patterns"][0]["melody"]
        self.assertEqual(mel[2], 60); self.assertEqual(mel[6], 64)
        self.assertIsNone(mel[1]); self.assertIsNone(mel[5])
        p = core.copy_steps(p, 0, "melody", 0, 8, 8, transpose=12)
        self.assertEqual(p["patterns"][0]["melody"][10], 72)
        self.assertEqual(p["patterns"][0]["melody"][14], 76)
        p = core.edit_velocity(p, 0, "melody", "accent")
        self.assertGreater(p["patterns"][0]["velocity"]["melody"][14],
                           p["patterns"][0]["velocity"]["melody"][10] - 0.4)
        a = core.edit_velocity(p, 0, "melody", "humanize", seed=3)
        b = core.edit_velocity(p, 0, "melody", "humanize", seed=3)
        self.assertEqual(a["patterns"][0]["velocity"], b["patterns"][0]["velocity"])
        p = core.transpose_pattern(p, 0, -12, track="melody")
        self.assertEqual(p["patterns"][0]["melody"][10], 60)
        with self.assertRaises(ValueError):
            core.copy_steps(p, 0, "melody", 0, 8, 12)
        with self.assertRaises(ValueError):
            core.quantize_pattern(p, 0, grid=3)

    def test_multitrack_mix_pan_and_no_clip(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td); sr = 8000
            core.write_wav([0.9] * sr, td / "l.wav", sr)
            core.write_wav([0.9] * sr, td / "r.wav", sr)
            core.mix_tracks_wav(
                [{"path": td / "l.wav", "volume": 1.0, "pan": -1.0},
                 {"path": td / "r.wav", "volume": 1.0, "pan": 1.0, "offset": 0.5}],
                td / "mix.wav")
            left, right, out_sr = core.read_wav_stereo(td / "mix.wav")
            self.assertEqual(out_sr, sr)
            self.assertAlmostEqual(len(left) / sr, 1.5, delta=0.01)
            self.assertGreater(left[100], 0.8); self.assertLess(abs(right[100]), 0.01)  # 全左
            self.assertGreater(right[-100], 0.8)  # 偏移后全右
            self.assertLessEqual(max(abs(v) for v in left + right), 0.96)  # 限幅防削波
            self.assertEqual(core.wav_info(td / "mix.wav")["channels"], 2)
            with self.assertRaises(ValueError):
                core.mix_tracks_wav([{"path": td / "l.wav", "pan": 2}], td / "x.wav")
            with self.assertRaises(ValueError):
                core.export_stems(core.new_project(), td, prefix="../evil")

    def test_stereo_mix_export_fast(self):
        p = _fast(core.preset("pop"))
        p = core.apply_fx_preset(p, "bright_pop")
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "stereo.wav"
            core.export_stereo_mix(p, out, pans={"melody": -0.8, "drums": 0.8})
            left, right, _sr = core.read_wav_stereo(out)
            self.assertEqual(len(left), len(right))
            self.assertNotEqual(left, right)  # 声像真生效
            self.assertLessEqual(max(abs(v) for v in left + right), 0.91)

    def test_tempo_scale_helper(self):
        table = core.tempo_table(120)
        self.assertEqual(table["quarter"]["ms"], 500.0)
        self.assertEqual(table["dotted_eighth"]["ms"], 375.0)
        self.assertAlmostEqual(table["eighth_triplet"]["ms"], 166.67, delta=0.01)
        self.assertEqual(core.tap_tempo([0, 0.5, 1.0, 1.5]), 120.0)
        helper = core.scale_helper(60, "major")
        self.assertEqual(helper["note_names"][:3], ["C4", "D4", "E4"])
        self.assertEqual([c["name"] for c in helper["chords"]],
                         ["C", "Dm", "Em", "F", "G", "Am", "Bdim"])
        with self.assertRaises(ValueError):
            core.tempo_table(999)
        with self.assertRaises(ValueError):
            core.scale_helper(60, "nope")

    def test_old_project_compat_v14(self):
        old = {"bpm": 100, "version": "1.3.0", "melody": [60] + [None] * 15}
        p = core.validate_project(old)
        self.assertEqual(p["version"], "1.5.0")
        self.assertEqual(p["pan"]["pad"], -0.2)
        self.assertEqual(p["fx_preset"], "custom")
        with self.assertRaises(ValueError):
            core.validate_project({"pan": {"melody": 5}})


    def test_midi_import_roundtrip(self):
        p = core.preset("pop")
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            core.export_midi(p, td / "a.mid")
            q, info = core.import_midi_info(td / "a.mid")
            self.assertEqual(q["bpm"], p["bpm"])
            self.assertEqual(info["bars"], 4)
            self.assertFalse(info["truncated"])
            for track in ("melody", "bass", "pad"):
                self.assertEqual(q["patterns"][0][track], p["patterns"][0][track], track)
            self.assertEqual(q["patterns"][0]["drums"], p["patterns"][0]["drums"])
            # 导入后再导出不崩，往返稳定
            core.export_midi(q, td / "b.mid")
            r = core.import_midi(td / "b.mid")
            self.assertEqual(r["patterns"][0]["melody"], p["patterns"][0]["melody"])
            self.assertEqual(r["patterns"][0]["drums"], p["patterns"][0]["drums"])

    def test_midi_import_pitch_split_running_status_and_errors(self):
        # 手写 type0：tempo 100BPM、running status、velocity0 关音、鼓通道、长音
        def vlq(n):
            return core._vlq(n)
        ev = b"\x00\xff\x51\x03" + (600000).to_bytes(3, "big")  # 100 BPM
        ev += vlq(0) + bytes([0x90, 72, 100])          # 旋律 C5 起
        ev += vlq(120) + bytes([76, 90])               # running status E5
        ev += vlq(120) + bytes([72, 0])                # velocity0 关 C5（长 2 步）
        ev += vlq(0) + bytes([0x80, 76, 0])
        ev += vlq(0) + bytes([0x90, 40, 100])          # 低音 E2 -> bass
        ev += vlq(480) + bytes([0x80, 40, 0])          # 长 4 步
        ev += vlq(0) + bytes([0x99, 36, 110]) + vlq(60) + bytes([0x89, 36, 0])
        ev += vlq(0) + bytes([0x99, 38, 110]) + vlq(60) + bytes([0x89, 38, 0])
        ev += vlq(0) + bytes([0x99, 46, 110]) + vlq(60) + bytes([0x89, 46, 0])
        ev += vlq(0) + bytes([0x99, 60, 110]) + vlq(60) + bytes([0x89, 60, 0])  # 未知鼓忽略
        ev += b"\x00\xff\x2f\x00"
        data = b"MThd" + struct.pack(">IHHH", 6, 0, 1, 480) + b"MTrk" + struct.pack(">I", len(ev)) + ev
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            (td / "x.mid").write_bytes(data)
            q, info = core.import_midi_info(td / "x.mid")
            self.assertEqual(q["bpm"], 100)
            pat = q["patterns"][0]
            self.assertEqual(pat["melody"][0], 72)
            self.assertEqual(pat["lengths"]["melody"][0], 2)
            self.assertEqual(pat["melody"][1], 76)
            self.assertEqual(pat["bass"][2], 40)
            self.assertEqual(pat["lengths"]["bass"][2], 4)
            self.assertTrue(any(pat["drums"]["kick"]))
            self.assertTrue(any(pat["drums"]["snare"]))
            self.assertTrue(any(pat["drums"]["hat"]))
            self.assertTrue(any("忽略" in w for w in info["warnings"]))
            # 非法/截断/空/不存在都抛人话 ValueError
            (td / "bad.mid").write_bytes(b"not midi at all")
            (td / "cut.mid").write_bytes(data[:20])
            (td / "empty.mid").write_bytes(b"")
            for name in ("bad.mid", "cut.mid", "empty.mid", "nope.mid"):
                with self.assertRaises(ValueError, msg=name):
                    core.import_midi(td / name)

    def test_analyze_wav_sine_silence_and_errors(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            core.write_wav([0.5 * math.sin(2 * math.pi * 440 * i / 44100)
                            for i in range(44100)], td / "sine.wav")
            r = core.analyze_wav(td / "sine.wav")
            self.assertAlmostEqual(r["dominant_hz"], 440, delta=15)
            self.assertGreater(r["bands"]["mid_low"], 0.9)
            self.assertAlmostEqual(sum(r["bands"].values()), 1.0, delta=0.01)
            self.assertAlmostEqual(r["peak_dbfs"], -6.02, delta=0.1)
            self.assertAlmostEqual(r["crest_db"], 3.01, delta=0.2)
            self.assertIn("非 EBU R128", r["loudness_note"])
            self.assertLess(r["silence_ratio"], 0.05)
            self.assertGreater(r["zero_crossing_rate"], 0)
            core.write_wav([0.0] * 4410, td / "silence.wav")
            z = core.analyze_wav(td / "silence.wav")
            self.assertEqual(z["silence_ratio"], 1.0)
            self.assertIsNone(z["dominant_hz"])
            self.assertIsNone(z["peak_dbfs"])
            core.write_wav([], td / "empty.wav")
            with self.assertRaises(ValueError):
                core.analyze_wav(td / "empty.wav")
            with self.assertRaises(ValueError):
                core.analyze_wav(td / "nope.wav")

    def test_detect_chord_major_minor7_inversion_unknown(self):
        self.assertEqual(core.detect_chord([60, 64, 67])["name"], "C")
        self.assertEqual(core.detect_chord([57, 60, 64, 67])["name"], "Am7")
        self.assertEqual(core.detect_chord([55, 59, 62, 65])["name"], "G7")
        inv = core.detect_chord([64, 67, 72])
        self.assertEqual(inv["name"], "C/E")
        self.assertEqual(inv["inversion"], 1)
        self.assertEqual(core.detect_chord(["C", "E", "G"])["name"], "C")
        self.assertEqual(core.detect_chord(["E4", "G4", "C5"])["name"], "C/E")
        self.assertEqual(core.detect_chord([60, 65, 67])["name"], "Csus4")
        self.assertEqual(core.detect_chord([60, 63, 66])["name"], "Cdim")
        unk = core.detect_chord([60, 61, 66])
        self.assertFalse(unk["known"])
        self.assertEqual(unk["name"], "unknown")
        self.assertEqual(unk["pitch_class_names"], ["C", "C#", "F#"])
        with self.assertRaises(ValueError):
            core.detect_chord([])
        with self.assertRaises(ValueError):
            core.detect_chord([999])
        with self.assertRaises(ValueError):
            core.detect_chord(["H"])


if __name__ == "__main__":
    unittest.main()
