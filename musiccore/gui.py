"""小狗音乐 GUI：步进网格 + 多pattern编排 + 钢琴卷帘 + 创作工具(模板/伴奏/音色/采样/节拍器/自动化/歌词) + 钢琴键盘 + 音频编辑/分析 + 和弦检测 + MIDI 导入。"""
import copy, os, subprocess, sys, tempfile
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from . import core

THEMES = {
    "light": {"bg": "#f4f4f6", "fg": "#222222", "cell": "#ffffff", "on": "#ff8c42",
              "drum": "#4a90d9", "bar": "#e2e2ea"},
    "dark": {"bg": "#23232b", "fg": "#eeeeee", "cell": "#34343f", "on": "#ff8c42",
             "drum": "#4a90d9", "bar": "#3a3a46"},
}


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"小狗音乐 v{core.VERSION}（无广告）")
        self.geometry("1120x760")
        self._undo_stack, self._redo_stack = [], []
        self.theme = "light"
        self.project = core.preset("pop")
        self.cur_pattern = 0
        self.record_step = 0
        self.recording = tk.BooleanVar(value=False)
        self._build()
        self.bind_all("<Control-z>", lambda e: self.undo())
        self.bind_all("<Control-y>", lambda e: self.redo())
        self.bind_all("<Control-s>", lambda e: self.save())
        self._refresh_grid()
        self._refresh_roll()
        self._apply_theme()
        self._refresh_tool_vars()

    # ---------- 布局 ----------
    def _build(self):
        top = tk.Frame(self); top.pack(fill="x", padx=8, pady=6)
        tk.Label(top, text="预设").pack(side="left")
        self.preset_var = tk.StringVar(value="pop")
        ttk.Combobox(top, textvariable=self.preset_var, values=core.PRESETS,
                     width=11, state="readonly").pack(side="left", padx=4)
        tk.Button(top, text="载入预设", command=self.load_preset).pack(side="left", padx=2)
        tk.Label(top, text="BPM").pack(side="left", padx=(10, 2))
        self.bpm_var = tk.IntVar(value=self.project["bpm"])
        tk.Spinbox(top, from_=40, to=240, textvariable=self.bpm_var, width=5).pack(side="left")
        tk.Label(top, text="音阶").pack(side="left", padx=(10, 2))
        self.scale_var = tk.StringVar(value=self.project["scale"])
        ttk.Combobox(top, textvariable=self.scale_var, values=list(core.SCALES),
                     width=15, state="readonly").pack(side="left", padx=4)
        tk.Label(top, text="波形").pack(side="left", padx=(10, 2))
        self.wave_var = tk.StringVar(value=self.project["waveform"])
        ttk.Combobox(top, textvariable=self.wave_var, values=core.WAVEFORMS,
                     width=10, state="readonly").pack(side="left", padx=4)
        tk.Label(top, text="Swing").pack(side="left", padx=(10, 2))
        self.swing_var = tk.DoubleVar(value=self.project["swing"])
        tk.Scale(top, from_=0, to=0.6, resolution=0.05, orient="horizontal",
                 variable=self.swing_var, length=90, showvalue=False).pack(side="left")
        tk.Button(top, text="↩撤销", command=self.undo).pack(side="right", padx=2)
        tk.Button(top, text="↪重做", command=self.redo).pack(side="right", padx=2)
        tk.Button(top, text="深/浅", command=self.toggle_theme).pack(side="right", padx=2)

        bar = tk.Frame(self); bar.pack(fill="x", padx=8, pady=2)
        for text, cmd in [("🎲 随机旋律", self.random_melody), ("🎼 和弦进行", self.chords), ("🏗 一键整曲结构", self.structure),
                          ("▶ 试听", self.play), ("导出 WAV", self.export_wav), ("导出 MP3", self.export_mp3),
                          ("导出 MIDI", self.export_midi), ("保存工程", self.save),
                          ("打开工程", self.open), ("清空", self.clear)]:
            tk.Button(bar, text=text, command=cmd).pack(side="left", padx=2)

        arr = tk.Frame(self); arr.pack(fill="x", padx=8, pady=2)
        tk.Label(arr, text="Pattern").pack(side="left")
        self.pattern_var = tk.StringVar(value="A")
        self.pattern_box = ttk.Combobox(arr, textvariable=self.pattern_var, width=5, state="readonly")
        self.pattern_box.pack(side="left", padx=4)
        self.pattern_box.bind("<<ComboboxSelected>>", lambda e: self.select_pattern())
        for txt, cmd in [("+新建", self.add_pattern), ("克隆", self.clone_pattern),
                         ("删除", self.delete_pattern), ("移调+1", lambda: self.transpose(1)),
                         ("移调-1", lambda: self.transpose(-1))]:
            tk.Button(arr, text=txt, command=cmd).pack(side="left", padx=1)
        tk.Label(arr, text="编排（如 B B A A C C）：").pack(side="left", padx=(12, 2))
        self.arr_var = tk.StringVar(value=core.arrangement_text(self.project))
        tk.Entry(arr, textvariable=self.arr_var, width=34).pack(side="left")
        tk.Button(arr, text="应用编排", command=self.apply_arrangement).pack(side="left", padx=4)

        nb = ttk.Notebook(self); nb.pack(fill="both", expand=True, padx=8, pady=6)
        seq = tk.Frame(nb); nb.add(seq, text="步进音序器")
        self.grid_frame = tk.Frame(seq); self.grid_frame.pack(padx=6, pady=6)
        roll = tk.Frame(nb); nb.add(roll, text="钢琴卷帘")
        tk.Label(roll, text="左键写/删音，右键点音循环音长 1→2→4 步；横=16步，纵=两个八度音阶音"
                 ).pack(anchor="w", padx=8, pady=4)
        rbar = tk.Frame(roll); rbar.pack(fill="x", padx=8, pady=2)
        tk.Label(rbar, text="卷帘工具：").pack(side="left")
        for txt, cmd in [("量化到八分", lambda: self.roll_tool("quantize")),
                         ("吸附音阶", lambda: self.roll_tool("snap")),
                         ("复制前半→后半", lambda: self.roll_tool("copy")),
                         ("力度·重拍", lambda: self.roll_tool("accent")),
                         ("力度·渐强", lambda: self.roll_tool("crescendo")),
                         ("力度·人性化", lambda: self.roll_tool("humanize")),
                         ("移调+12", lambda: self.roll_tool("up12")),
                         ("移调-12", lambda: self.roll_tool("down12"))]:
            tk.Button(rbar, text=txt, command=cmd).pack(side="left", padx=2)
        self.roll_canvas = tk.Canvas(roll, width=880, height=420, highlightthickness=0)
        self.roll_canvas.pack(padx=8, pady=4)
        self.roll_canvas.bind("<Button-1>", lambda e: self.roll_click(e, cycle=False))
        self.roll_canvas.bind("<Button-3>", lambda e: self.roll_click(e, cycle=True))
        mix = tk.Frame(nb); nb.add(mix, text="混音效果")
        tk.Label(mix, text="效果预设（可再微调滑杆）→ 效果链 EQ→延迟→混响→限幅 + 轨道音量/声像 + 合成器"
                 ).pack(anchor="w", padx=8, pady=4)
        prow = tk.Frame(mix); prow.pack(fill="x", padx=8, pady=3)
        tk.Label(prow, text="效果预设").pack(side="left")
        self.fx_preset_var = tk.StringVar(value="warm_hall")
        ttk.Combobox(prow, textvariable=self.fx_preset_var, values=list(core.FX_PRESETS),
                     width=16, state="readonly").pack(side="left", padx=4)
        tk.Button(prow, text="应用预设", command=self.apply_fx_preset_gui).pack(side="left", padx=2)
        tk.Button(prow, text="导出立体声混音…", command=self.export_stereo).pack(side="left", padx=8)
        self.fx_preset_label = tk.Label(prow, text="；".join(
            f"{k}={v['name']}" for k, v in core.FX_PRESETS.items()))
        self.fx_preset_label.pack(side="left", padx=6)
        self.fx_vars = {}
        fx_rows = [("混响", "fx.reverb", 0, 1, 0.01), ("延迟", "fx.delay", 0, 1, 0.01),
                   ("EQ低音dB", "fx.eq_low", -12, 12, 0.5), ("EQ中音dB", "fx.eq_mid", -12, 12, 0.5),
                   ("EQ高音dB", "fx.eq_high", -12, 12, 0.5),
                   ("旋律音量", "mixer.melody", 0, 1.5, 0.05), ("低音音量", "mixer.bass", 0, 1.5, 0.05),
                   ("和弦音量", "mixer.pad", 0, 1.5, 0.05), ("鼓音量", "mixer.drums", 0, 1.5, 0.05),
                   ("旋律声像", "pan.melody", -1, 1, 0.05), ("低音声像", "pan.bass", -1, 1, 0.05),
                   ("和弦声像", "pan.pad", -1, 1, 0.05), ("鼓声像", "pan.drums", -1, 1, 0.05),
                   ("失谐cents", "synth.detune", 0, 50, 1), ("次低音", "synth.sub", 0, 1, 0.05),
                   ("低通Hz", "synth.cutoff", 500, 16000, 100)]
        for label, key, lo, hi, res in fx_rows:
            row = tk.Frame(mix); row.pack(fill="x", padx=8, pady=1)
            tk.Label(row, text=label, width=12, anchor="e").pack(side="left")
            var = tk.DoubleVar(value=self._fx_get(key))
            self.fx_vars[key] = var
            tk.Scale(row, from_=lo, to=hi, resolution=res, orient="horizontal",
                     variable=var, length=420).pack(side="left")
        tools = tk.Frame(nb); nb.add(tools, text="创作工具")
        tk.Label(tools, text="模板 / 自动伴奏 / 音色与采样 / 节拍器倒数 / 自动化 / 歌词轨 / 分轨导出（学 FL·GarageBand·BandLab·Cakewalk）",
                 ).pack(anchor="w", padx=8, pady=6)
        row = tk.Frame(tools); row.pack(fill="x", padx=8, pady=3)
        tk.Label(row, text="工程模板").pack(side="left")
        self.template_var = tk.StringVar(value="pop_song")
        ttk.Combobox(row, textvariable=self.template_var, values=core.TEMPLATES,
                     width=16, state="readonly").pack(side="left", padx=4)
        tk.Button(row, text="载入模板", command=self.load_template).pack(side="left", padx=2)
        tk.Label(row, text="和弦进行").pack(side="left", padx=(14, 2))
        self.prog_var = tk.StringVar(value="pop")
        ttk.Combobox(row, textvariable=self.prog_var, values=list(core.PROGRESSIONS),
                     width=13, state="readonly").pack(side="left", padx=4)
        self.style_var = tk.StringVar(value="block")
        ttk.Combobox(row, textvariable=self.style_var, values=core.ACCOMPANIMENT_STYLES,
                     width=10, state="readonly").pack(side="left", padx=4)
        tk.Button(row, text="生成伴奏", command=self.accompaniment).pack(side="left", padx=2)
        row = tk.Frame(tools); row.pack(fill="x", padx=8, pady=3)
        tk.Label(row, text="旋律音色").pack(side="left")
        self.inst_var = tk.StringVar(value=self.project["instrument"])
        ttk.Combobox(row, textvariable=self.inst_var, values=list(core.INSTRUMENTS),
                     width=16, state="readonly").pack(side="left", padx=4)
        tk.Button(row, text="换音色", command=self.apply_instrument).pack(side="left", padx=2)
        tk.Button(row, text="选采样 WAV 作音色…", command=self.choose_sample).pack(side="left", padx=6)
        tk.Button(row, text="清除采样", command=self.clear_sample).pack(side="left", padx=2)
        self.sample_label = tk.Label(row, text="采样：无（合成音色）")
        self.sample_label.pack(side="left", padx=6)
        row = tk.Frame(tools); row.pack(fill="x", padx=8, pady=3)
        self.metronome_var = tk.BooleanVar(value=False)
        tk.Checkbutton(row, text="全曲节拍器", variable=self.metronome_var).pack(side="left")
        tk.Label(row, text="倒数小节").pack(side="left", padx=(12, 2))
        self.countin_var = tk.IntVar(value=0)
        tk.Spinbox(row, from_=0, to=4, textvariable=self.countin_var, width=4).pack(side="left")
        tk.Label(row, text="主音量自动化").pack(side="left", padx=(14, 2))
        self.auto_var = tk.StringVar(value="fade-out")
        ttk.Combobox(row, textvariable=self.auto_var, values=core.AUTOMATION_PRESETS,
                     width=11, state="readonly").pack(side="left", padx=4)
        tk.Button(row, text="应用自动化", command=self.apply_automation).pack(side="left", padx=2)
        tk.Button(row, text="导出分轨…", command=self.export_stems).pack(side="left", padx=8)
        tk.Button(row, text="导出歌词 LRC…", command=self.export_lrc).pack(side="left", padx=2)
        tk.Label(tools, text="歌词轨（一行一小节，试听/导出时按小节对齐；导出 LRC 可滚动）",
                 ).pack(anchor="w", padx=8, pady=(8, 2))
        self.lyrics_text = tk.Text(tools, height=9, width=88)
        self.lyrics_text.pack(padx=8, pady=2)
        tk.Button(tools, text="应用歌词到工程", command=self.apply_lyrics).pack(anchor="w", padx=8, pady=3)
        theory = tk.Frame(nb); nb.add(theory, text="节拍/音阶助手")
        tk.Label(theory, text="按当前 BPM/根音/音阶算延迟时值、音阶音与各级和弦（学 FL/LMMS 音阶助手）"
                 ).pack(anchor="w", padx=8, pady=6)
        tk.Button(theory, text="刷新助手（用当前 BPM/音阶）", command=self.refresh_theory).pack(anchor="w", padx=8, pady=3)
        chord_row = tk.Frame(theory); chord_row.pack(anchor="w", padx=8, pady=3)
        tk.Label(chord_row, text="和弦检测（学 FL Chord Detection）：音高如 60,64,67 或 C,E,G / E4,G4,C5").pack(side="left")
        self.chord_var = tk.StringVar(value="60,64,67")
        tk.Entry(chord_row, textvariable=self.chord_var, width=22).pack(side="left", padx=4)
        tk.Button(chord_row, text="检测和弦", command=self.detect_chord_gui).pack(side="left", padx=2)
        self.theory_text = tk.Text(theory, height=24, width=100)
        self.theory_text.pack(padx=8, pady=4)
        piano = tk.Frame(nb); nb.add(piano, text="钢琴键盘")
        tk.Checkbutton(piano, text="录入音序器（点琴键依次写入当前 pattern 旋律步）",
                       variable=self.recording).pack(anchor="w", padx=8, pady=6)
        keys = tk.Frame(piano); keys.pack(padx=8, pady=8)
        for midi in range(60, 84):
            black = "#" in core.note_name(midi)
            tk.Button(keys, text=core.note_name(midi), width=4, height=6,
                      bg="#333333" if black else "#ffffff",
                      fg="#ffffff" if black else "#222222",
                      command=lambda m=midi: self.piano(m)).pack(side="left", padx=1)
        edit = tk.Frame(nb); nb.add(edit, text="音频编辑")
        tk.Label(edit, text="已有 WAV：拼接 / 裁剪前半 / 音量×1.5 / 变速×1.5（音高一起变）",
                 ).pack(anchor="w", padx=8, pady=8)
        for text, cmd in [("拼接多个 WAV…", self.edit_concat), ("裁剪…", self.edit_trim),
                          ("调音量…", self.edit_volume), ("变速…", self.edit_speed),
                          ("标准化…", self.edit_normalize), ("淡入淡出…", self.edit_fade),
                          ("反转…", self.edit_reverse), ("加效果链（混响/延迟）…", self.edit_fx),
                          ("混轨叠加（人声叠伴奏）…", self.edit_mix),
                          ("多轨混音导出立体声（选多个WAV，自动左右声像）…", self.edit_mixdown),
                          ("波形信息/峰值…", self.edit_waveform),
                          ("音频分析（频段/主频/响度）…", self.edit_analyze),
                          ("导入 MIDI 为工程…", self.import_midi_gui),
                          ("🎙 录音5秒到WAV…", self.edit_record)]:
            tk.Button(edit, text=text, command=cmd).pack(anchor="w", padx=8, pady=3)

        self.status = tk.Label(self, text="编 pattern → 排编排 → ▶ 试听整曲，满意后导出 WAV/MIDI",
                               anchor="w")
        self.status.pack(side="left", fill="x", expand=True, padx=8, pady=4)
        self.info_label = tk.Label(self, text="", anchor="e")
        self.info_label.pack(side="right", padx=8, pady=4)
        self._refresh_pattern_box()

    # ---------- 撤销/重做（学 Audacity 无限撤销的简化版） ----------
    def _push_undo(self):
        self._undo_stack.append(copy.deepcopy(self.project))
        del self._undo_stack[:-50]
        self._redo_stack.clear()

    def _restore(self, project):
        self.project = core.validate_project(project)
        self.cur_pattern = min(self.cur_pattern, len(self.project["patterns"]) - 1)
        self.bpm_var.set(self.project["bpm"]); self.scale_var.set(self.project["scale"])
        self.wave_var.set(self.project["waveform"]); self.swing_var.set(self.project["swing"])
        self._refresh_grid(); self._refresh_pattern_box(); self._refresh_roll()
        self._refresh_fx_vars(); self._refresh_tool_vars(); self._apply_theme()

    def undo(self):
        if not self._undo_stack:
            self.status.configure(text="没有可撤销的了"); return
        self._redo_stack.append(copy.deepcopy(self.project))
        self._restore(self._undo_stack.pop())
        self.status.configure(text="已撤销（Ctrl+Y 重做）")

    def redo(self):
        if not self._redo_stack:
            self.status.configure(text="没有可重做的了"); return
        self._undo_stack.append(copy.deepcopy(self.project))
        self._restore(self._redo_stack.pop())
        self.status.configure(text="已重做")

    def _refresh_info(self):
        try:
            self.info_label.configure(
                text=f"{len(self.project['arrangement'])} 小节 · 约 {core.song_seconds(self.project)} 秒 · {self.project['bpm']} BPM")
        except Exception:
            pass

    def _refresh_tool_vars(self):
        if not hasattr(self, "metronome_var"):
            return
        self.metronome_var.set(self.project["metronome"]["enabled"])
        self.countin_var.set(self.project["metronome"]["count_in_bars"])
        self.inst_var.set(self.project["instrument"])
        path = self.project["sample"]["path"]
        self.sample_label.configure(text=f"采样：{os.path.basename(path)}" if path else "采样：无（合成音色）")
        self.lyrics_text.delete("1.0", "end")
        self.lyrics_text.insert("1.0", "\n".join(self.project["lyrics"]).rstrip())
        self._refresh_info()

    # ---------- 创作工具 ----------
    def load_template(self):
        self._push_undo()
        self.project = core.template(self.template_var.get())
        self.cur_pattern = 0; self._restore(self.project)
        self.status.configure(text=f"已载入模板 {core.TEMPLATE_NAMES[self.template_var.get()]}，改旋律/歌词就能成曲")

    def accompaniment(self):
        self._sync_controls(); self._push_undo()
        self.project = core.apply_accompaniment(self.project, self.prog_var.get(), self.style_var.get())
        self._paint(); self._refresh_roll()
        self.status.configure(text=f"伴奏已生成：{core.PROGRESSION_NAMES[self.prog_var.get()]} · {core.ACCOMPANIMENT_NAMES[self.style_var.get()]}（pattern A）")

    def apply_instrument(self):
        self._push_undo()
        self.project = core.apply_instrument(self.project, self.inst_var.get())
        self.wave_var.set(self.project["waveform"]); self._refresh_fx_vars()
        self.status.configure(text=f"音色已换：{core.INSTRUMENTS[self.inst_var.get()]['name']}")

    def choose_sample(self):
        path = filedialog.askopenfilename(filetypes=[("WAV 采样", "*.wav")])
        if not path:
            return
        try:
            self._push_undo()
            self.project = core.set_sample(self.project, path, 60)
        except ValueError as exc:
            self._undo_stack.pop(); messagebox.showerror("采样不可用", str(exc)); return
        self._refresh_tool_vars()
        self.status.configure(text=f"采样音色已启用：{os.path.basename(path)}（原音高 C4，旋律按音高变速播放）")

    def clear_sample(self):
        self._push_undo()
        self.project = core.set_sample(self.project, "")
        self._refresh_tool_vars(); self.status.configure(text="已清除采样，回到合成音色")

    def apply_automation(self):
        self._sync_controls(); self._push_undo()
        self.project = core.apply_automation_preset(self.project, self.auto_var.get())
        self.status.configure(text=f"主音量自动化已应用：{self.auto_var.get()}（试听/导出/分轨都生效）")

    def apply_lyrics(self):
        self._push_undo()
        self.project = core.set_lyrics(self.project, self.lyrics_text.get("1.0", "end").splitlines())
        self._refresh_tool_vars()
        self.status.configure(text=f"歌词轨已应用（{len(self.project['arrangement'])} 小节一行对齐）")

    def export_stems(self):
        self._sync_controls()
        folder = filedialog.askdirectory(title="选分轨导出文件夹")
        if folder:
            result = core.export_stems(self.project, folder, prefix="puppy-song")
            self.status.configure(text=f"分轨已导出 {len(result)} 轨到 {folder}（干声、同长对齐）")

    def export_lrc(self):
        self.apply_lyrics()
        path = filedialog.asksaveasfilename(defaultextension=".lrc", filetypes=[("同步歌词", "*.lrc")])
        if path:
            core.export_lrc(self.project, path)
            self.status.configure(text=f"同步歌词已导出：{path}")

    # ---------- v1.4 卷帘工具 / 效果预设 / 助手 ----------
    def roll_tool(self, kind):
        self._sync_controls(); self._push_undo()
        try:
            if kind == "quantize":
                self.project = core.quantize_pattern(self.project, self.cur_pattern, 2, "melody")
                msg = "旋律已量化到八分音符网格"
            elif kind == "snap":
                self.project = core.snap_to_scale(self.project, self.cur_pattern, "melody")
                msg = "跑调音已吸附到当前音阶"
            elif kind == "copy":
                self.project = core.copy_steps(self.project, self.cur_pattern, "melody", 0, 8, 8)
                msg = "前半小节旋律已复制到后半"
            elif kind in ("accent", "crescendo", "humanize"):
                self.project = core.edit_velocity(self.project, self.cur_pattern, "melody", kind)
                msg = f"力度已编辑：{kind}"
            else:
                semis = 12 if kind == "up12" else -12
                self.project = core.transpose_pattern(self.project, self.cur_pattern, semis, track="melody")
                msg = f"旋律已移调 {semis:+d} 半音"
        except ValueError as exc:
            self._undo_stack.pop(); messagebox.showerror("卷帘工具失败", str(exc)); return
        self._paint(); self._refresh_roll(); self.status.configure(text=msg)

    def apply_fx_preset_gui(self):
        self._push_undo()
        self.project = core.apply_fx_preset(self.project, self.fx_preset_var.get())
        self._refresh_fx_vars()
        name = core.FX_PRESETS[self.fx_preset_var.get()]["name"]
        self.status.configure(text=f"效果预设已应用：{name}（滑杆可再微调，试听/导出/立体声混音都生效）")

    def export_stereo(self):
        self._sync_controls()
        path = filedialog.asksaveasfilename(defaultextension=".wav", filetypes=[("WAV", "*.wav")])
        if path:
            core.export_stereo_mix(self.project, path)
            self.status.configure(text=f"立体声混音已导出：{path}（每轨音量/声像+效果链+限幅）")

    def refresh_theory(self):
        self._sync_controls()
        table = core.tempo_table(self.project["bpm"])
        helper = core.scale_helper(self.project["root"], self.project["scale"])
        lines = [f"BPM {self.project['bpm']}：一拍 {table['quarter']['ms']}ms · "
                 f"附点八分延迟 {table['dotted_eighth']['ms']}ms · 八分 {table['eighth']['ms']}ms · "
                 f"八分三连音 {table['eighth_triplet']['ms']}ms · 十六分 {table['sixteenth']['ms']}ms · "
                 f"一小节 {table['bar_4_4']['ms']}ms · 混响预延迟(1/64) {table['reverb_predelay_64th']['ms']}ms",
                 f"音阶 {helper['root_name']} {helper['scale_name']}：{' '.join(helper['note_names'])}",
                 "各级和弦：" + "；".join(
                     f"{c['roman']} {c['name']}({'/'.join(c['note_names'])})" for c in helper["chords"]),
                 "常用进行见创作工具页（流行/卡农/爵士 ii-V-I 等 9 种），钢琴卷帘可用「吸附音阶」防跑调。"]
        self.theory_text.delete("1.0", "end")
        self.theory_text.insert("1.0", "\n\n".join(lines))
        self.status.configure(text="节拍/音阶助手已按当前 BPM 与音阶刷新")

    def detect_chord_gui(self):
        tokens = [t.strip() for t in self.chord_var.get().replace(" ", ",").split(",") if t.strip()]
        try:
            result = core.detect_chord(tokens)
        except ValueError as exc:
            messagebox.showerror("和弦检测失败", str(exc)); return
        if result["known"]:
            msg = (f"和弦：{result['name']}（{result['quality']}，根音 {result['root_name']}，"
                   f"低音 {result['bass_name']}，{result['inversion_name']}）")
        else:
            msg = f"没认出来（unknown），音级集合：{' '.join(result['pitch_class_names'])}"
        self.theory_text.insert("1.0", msg + "\n\n")
        self.status.configure(text=msg)

    def edit_analyze(self):
        f = filedialog.askopenfilename(filetypes=[("WAV", "*.wav")])
        if not f:
            return
        try:
            r = core.analyze_wav(f)
        except ValueError as exc:
            messagebox.showerror("音频分析失败", str(exc)); return
        b = r["bands"]
        msg = (f"分析 {r['seconds']}秒：主频 {r['dominant_hz']}Hz · 峰值 {r['peak_dbfs']}dBFS · "
               f"RMS {r['rms_dbfs']}dBFS（近似响度，非 LUFS）· 波峰因数 {r['crest_db']}dB · "
               f"频段 低{b['low']:.0%}/中低{b['mid_low']:.0%}/中高{b['mid_high']:.0%}/高{b['high']:.0%} · "
               f"静音占比 {r['silence_ratio']:.1%} · 过零率 {r['zero_crossing_rate']}")
        messagebox.showinfo("音频分析", msg)
        self.status.configure(text=msg)

    def import_midi_gui(self):
        f = filedialog.askopenfilename(filetypes=[("MIDI", "*.mid *.midi")])
        if not f:
            return
        try:
            project, info = core.import_midi_info(f)
        except (ValueError, OSError) as exc:
            messagebox.showerror("导入 MIDI 失败", str(exc)); return
        self._push_undo()
        self.project = project
        self.cur_pattern = 0
        self.bpm_var.set(self.project["bpm"]); self.scale_var.set(self.project["scale"])
        self.wave_var.set(self.project["waveform"]); self.swing_var.set(self.project["swing"])
        self._refresh_grid(); self._refresh_pattern_box(); self._refresh_roll()
        self._refresh_fx_vars(); self._refresh_tool_vars()
        msg = f"已导入 MIDI：BPM {info['bpm']} · {info['bars']} 小节 · {info['notes']} 个音符"
        if info["warnings"]:
            msg += "；注意：" + "；".join(info["warnings"])
        self.status.configure(text=msg)

    # ---------- pattern / 编排 ----------
    def _pat(self):
        return self.project["patterns"][self.cur_pattern]

    def _refresh_pattern_box(self):
        names = [p["name"] for p in self.project["patterns"]]
        self.pattern_box.configure(values=names)
        self.pattern_var.set(names[min(self.cur_pattern, len(names) - 1)])
        self.arr_var.set(core.arrangement_text(self.project))

    def select_pattern(self):
        names = [p["name"] for p in self.project["patterns"]]
        self.cur_pattern = names.index(self.pattern_var.get())
        self._paint(); self._refresh_roll()
        self.status.configure(text=f"正在编辑 pattern {self.pattern_var.get()}")

    def _after_pattern_change(self):
        self._refresh_pattern_box(); self._paint(); self._refresh_roll()

    def add_pattern(self):
        self._push_undo()
        try: self.project = core.add_pattern(self.project)
        except ValueError as exc: self._undo_stack.pop(); messagebox.showerror("新建失败", str(exc)); return
        self.cur_pattern = len(self.project["patterns"]) - 1; self._after_pattern_change()

    def clone_pattern(self):
        self._push_undo()
        try: self.project = core.add_pattern(self.project, clone_from=self.cur_pattern)
        except ValueError as exc: self._undo_stack.pop(); messagebox.showerror("克隆失败", str(exc)); return
        self.cur_pattern = len(self.project["patterns"]) - 1; self._after_pattern_change()

    def delete_pattern(self):
        self._push_undo()
        try: self.project = core.delete_pattern(self.project, self.cur_pattern)
        except ValueError as exc: self._undo_stack.pop(); messagebox.showerror("删除失败", str(exc)); return
        self.cur_pattern = 0; self._after_pattern_change()

    def transpose(self, semis):
        self._push_undo()
        self.project = core.transpose_pattern(self.project, self.cur_pattern, semis)
        self._paint(); self._refresh_roll()

    def apply_arrangement(self):
        self._push_undo()
        try: self.project = core.set_arrangement(self.project, self.arr_var.get())
        except ValueError as exc: self._undo_stack.pop(); messagebox.showerror("编排不对", str(exc)); return
        self._refresh_pattern_box()
        self.status.configure(text=f"编排已应用：{core.arrangement_text(self.project)}"
                                   f"（{len(self.project['arrangement'])} 小节）")

    def structure(self):
        self._sync_controls(); self._push_undo()
        self.project = core.make_song_structure(self.project)
        self.cur_pattern = 0; self._after_pattern_change()
        self.status.configure(text="整曲结构：B前奏 A主歌 C副歌 A主歌 C副歌 D尾奏，共12小节")

    # ---------- 钢琴卷帘 ----------
    ROLL_X, ROLL_Y, ROLL_W, ROLL_H = 56, 8, 50, 26

    def _roll_rows(self):
        return list(reversed(core.scale_notes(self.project["root"], self.project["scale"], 2)))

    def _refresh_roll(self):
        c = self.roll_canvas; c.delete("all")
        t = THEMES[self.theme]; c.configure(bg=t["bg"])
        rows = self._roll_rows(); pat = self._pat()
        for r, note in enumerate(rows):
            y = self.ROLL_Y + r * self.ROLL_H
            c.create_text(self.ROLL_X - 6, y + self.ROLL_H // 2, text=core.note_name(note),
                          anchor="e", fill=t["fg"], font=("", 9))
            for s in range(core.STEPS):
                x = self.ROLL_X + s * self.ROLL_W
                c.create_rectangle(x, y, x + self.ROLL_W - 2, y + self.ROLL_H - 2,
                                   fill=t["bar"] if s % 4 == 0 else t["cell"], outline=t["bar"])
        for s in range(core.STEPS):
            note = pat["melody"][s]
            if note in rows:
                r = rows.index(note); ln = pat["lengths"]["melody"][s]
                x = self.ROLL_X + s * self.ROLL_W; y = self.ROLL_Y + r * self.ROLL_H
                c.create_rectangle(x + 1, y + 2, x + ln * self.ROLL_W - 3, y + self.ROLL_H - 4,
                                   fill=t["on"], outline="")
                c.create_text(x + 10, y + self.ROLL_H // 2, text=str(ln),
                              fill="#ffffff", font=("", 9, "bold"))

    def roll_click(self, event, cycle=False):
        rows = self._roll_rows()
        s = (event.x - self.ROLL_X) // self.ROLL_W
        r = (event.y - self.ROLL_Y) // self.ROLL_H
        if not (0 <= s < core.STEPS and 0 <= r < len(rows)):
            return
        self._push_undo()
        pat = self._pat(); note = rows[r]
        if cycle:
            if pat["melody"][s] is not None:
                nxt = {1: 2, 2: 4}.get(pat["lengths"]["melody"][s], 1)
                self.project = core.set_note(self.project, self.cur_pattern, "melody", s,
                                             pat["melody"][s], length=nxt,
                                             velocity=pat["velocity"]["melody"][s])
        elif pat["melody"][s] == note:
            self.project = core.set_note(self.project, self.cur_pattern, "melody", s, None)
        else:
            self.project = core.set_note(self.project, self.cur_pattern, "melody", s, note)
        self._paint(); self._refresh_roll()

    # ---------- 网格 ----------
    def _melody_rows(self):
        return list(reversed(core.scale_notes(self.project["root"], self.project["scale"], 1)))

    def _refresh_grid(self):
        for w in self.grid_frame.winfo_children():
            w.destroy()
        self.cells = {}
        rows = self._melody_rows()
        tk.Label(self.grid_frame, text="旋律↓ 步→").grid(row=0, column=0, sticky="e")
        for s in range(core.STEPS):
            tk.Label(self.grid_frame, text=str(s + 1), width=3).grid(row=0, column=s + 1)
        for r, note in enumerate(rows):
            tk.Label(self.grid_frame, text=core.note_name(note), width=8, anchor="e").grid(
                row=r + 1, column=0)
            for s in range(core.STEPS):
                b = tk.Button(self.grid_frame, width=3, height=1,
                              command=lambda n=note, st=s: self.toggle_melody(n, st))
                b.grid(row=r + 1, column=s + 1, padx=1, pady=1)
                self.cells[("melody", s, note)] = b
        base = len(rows) + 1
        for i, drum in enumerate(core.DRUMS):
            tk.Label(self.grid_frame, text={"kick": "底鼓", "snare": "军鼓", "hat": "踩镲"}[drum],
                     width=8, anchor="e").grid(row=base + i, column=0)
            for s in range(core.STEPS):
                b = tk.Button(self.grid_frame, width=3, height=1,
                              command=lambda d=drum, st=s: self.toggle_drum(d, st))
                b.grid(row=base + i, column=s + 1, padx=1, pady=1)
                self.cells[("drum", s, drum)] = b
        self._paint()

    def _paint(self):
        t = THEMES[self.theme]
        pat = self._pat()
        for (kind, s, key), b in self.cells.items():
            if kind == "melody":
                on = pat["melody"][s] == key
                b.configure(bg=t["on"] if on else (t["bar"] if s % 4 == 0 else t["cell"]))
            else:
                on = pat["drums"][key][s]
                b.configure(bg=t["drum"] if on else (t["bar"] if s % 4 == 0 else t["cell"]))

    def _apply_theme(self):
        t = THEMES[self.theme]
        self.configure(bg=t["bg"])
        note_texts = {core.note_name(m) for m in range(60, 84)}
        cell_ids = {id(b) for b in getattr(self, "cells", {}).values()}
        def walk(w):
            try:
                if isinstance(w, (tk.Frame, tk.LabelFrame)):
                    w.configure(bg=t["bg"])
                elif isinstance(w, (tk.Label, tk.Checkbutton)):
                    w.configure(bg=t["bg"], fg=t["fg"],
                                activebackground=t["bg"], activeforeground=t["fg"],
                                selectcolor=t["cell"])
                elif isinstance(w, tk.Button) and id(w) not in cell_ids \
                        and w.cget("text") not in note_texts:
                    w.configure(bg=t["cell"], fg=t["fg"], activebackground=t["bar"],
                                activeforeground=t["fg"])
                elif isinstance(w, tk.Text):
                    w.configure(bg=t["cell"], fg=t["fg"], insertbackground=t["fg"])
                elif isinstance(w, tk.Scale):
                    w.configure(bg=t["bg"], fg=t["fg"], troughcolor=t["bar"],
                                activebackground=t["on"], highlightthickness=0)
            except tk.TclError:
                pass
            for child in w.winfo_children():
                walk(child)
        walk(self)
        self._paint(); self._refresh_roll()

    def toggle_theme(self):
        self.theme = "dark" if self.theme == "light" else "light"
        self._apply_theme()

    def _sync_controls(self):
        self.project["bpm"] = int(self.bpm_var.get())
        self.project["scale"] = self.scale_var.get()
        self.project["waveform"] = self.wave_var.get()
        self.project["swing"] = float(self.swing_var.get())
        for key, var in getattr(self, "fx_vars", {}).items():
            section, name = key.split(".")
            self.project[section][name] = float(var.get())
        if hasattr(self, "metronome_var"):
            self.project["metronome"] = {"enabled": bool(self.metronome_var.get()),
                                          "count_in_bars": int(self.countin_var.get()),
                                          "volume": self.project["metronome"]["volume"]}
        self.project = core.validate_project(self.project)
        self._refresh_info()

    def toggle_melody(self, note, step):
        self._push_undo()
        pat = self._pat()
        pat["melody"][step] = None if pat["melody"][step] == note else note
        self.project = core.validate_project(self.project)
        self._paint(); self._refresh_roll()

    def toggle_drum(self, drum, step):
        self._push_undo()
        pat = self._pat()
        pat["drums"][drum][step] = not pat["drums"][drum][step]
        self.project = core.validate_project(self.project)
        self._paint()

    def _fx_get(self, key):
        section, name = key.split(".")
        return self.project[section][name]

    def _refresh_fx_vars(self):
        for key, var in getattr(self, "fx_vars", {}).items():
            var.set(self._fx_get(key))

    # ---------- 动作 ----------
    def load_preset(self):
        self._push_undo()
        self.project = core.preset(self.preset_var.get())
        self.cur_pattern = 0
        self.bpm_var.set(self.project["bpm"]); self.scale_var.set(self.project["scale"])
        self.wave_var.set(self.project["waveform"]); self.swing_var.set(self.project["swing"])
        self._refresh_grid(); self._refresh_pattern_box(); self._refresh_roll(); self._refresh_fx_vars(); self._refresh_tool_vars(); self.status.configure(text=f"已载入预设 {self.preset_var.get()}")

    def random_melody(self):
        self._sync_controls(); self._push_undo()
        self.project = core.random_melody(self.project)
        self._refresh_grid(); self._refresh_roll()
        self.status.configure(text="已生成随机旋律（pattern A，按音阶不跑调）")

    def chords(self):
        self._sync_controls(); self._push_undo()
        self.project = core.apply_accompaniment(self.project, self.prog_var.get(), self.style_var.get())
        self._paint(); self.status.configure(text=f"伴奏已生成：{core.PROGRESSION_NAMES[self.prog_var.get()]} · {core.ACCOMPANIMENT_NAMES[self.style_var.get()]}")

    def clear(self):
        self._push_undo()
        bpm = self.project["bpm"]
        self.project = core.new_project(bpm=bpm, scale=self.scale_var.get())
        self.cur_pattern = 0
        self._refresh_grid(); self._refresh_pattern_box(); self._refresh_roll()
        self.status.configure(text="已清空")

    def piano(self, midi):
        if self.recording.get():
            pat = self._pat(); pat["melody"][self.record_step] = midi
            self.project = core.validate_project(self.project)
            self.status.configure(text=f"已录入 {core.note_name(midi)} 到 pattern "
                                       f"{pat['name']} 第 {self.record_step + 1} 步")
            self.record_step = (self.record_step + 1) % core.STEPS
            self._paint(); self._refresh_roll()
        p = core.new_project(bpm=120, waveform=self.wave_var.get())
        p["arrangement"] = [0]; p["bars"] = 1
        p["patterns"][0]["melody"][0] = midi
        self._play_project(core.validate_project(p))

    def _play_project(self, p):
        path = os.path.join(tempfile.gettempdir(), "puppy-music-preview.wav")
        core.export_wav(p, path)
        try:
            if sys.platform.startswith("win"):
                import winsound
                winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC)
            elif sys.platform == "darwin":
                subprocess.Popen(["afplay", path])
            else:
                for player in ("ffplay", "aplay", "paplay"):
                    try:
                        args = [player, "-nodisp", "-autoexit", path] if player == "ffplay" else [player, path]
                        subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                        break
                    except FileNotFoundError:
                        continue
                else:
                    self.status.configure(text=f"没找到系统播放器，已导出试听文件：{path}")
                    return
            self.status.configure(text="试听中…（系统播放器）")
        except OSError as exc:
            self.status.configure(text=f"试听失败：{exc}；文件在 {path}")

    def play(self):
        self._sync_controls(); self._play_project(self.project)

    def export_wav(self):
        self._sync_controls()
        path = filedialog.asksaveasfilename(defaultextension=".wav", filetypes=[("WAV", "*.wav")])
        if path:
            core.export_wav(self.project, path)
            self.status.configure(text=f"WAV 已导出：{path}（{core.wav_info(path)['seconds']} 秒）")

    def export_mp3(self):
        self._sync_controls()
        path = filedialog.asksaveasfilename(defaultextension=".mp3", filetypes=[("MP3", "*.mp3")])
        if path:
            try:
                core.export_mp3(self.project, path)
            except ValueError as exc:
                messagebox.showerror("MP3 导出失败", str(exc)); return
            self.status.configure(text=f"MP3 已导出：{path}")

    def export_midi(self):
        self._sync_controls()
        path = filedialog.asksaveasfilename(defaultextension=".mid", filetypes=[("MIDI", "*.mid")])
        if path:
            core.export_midi(self.project, path)
            self.status.configure(text=f"MIDI 已导出：{path}")

    def save(self):
        self._sync_controls()
        path = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("工程", "*.json")])
        if path:
            core.save_project(self.project, path)
            self.status.configure(text=f"工程已保存：{path}")

    def open(self):
        path = filedialog.askopenfilename(filetypes=[("工程", "*.json")])
        if not path:
            return
        try:
            self.project = core.load_project(path)
        except Exception as exc:
            messagebox.showerror("打开失败", str(exc)); return
        self.cur_pattern = 0
        self.bpm_var.set(self.project["bpm"]); self.scale_var.set(self.project["scale"])
        self.wave_var.set(self.project["waveform"]); self.swing_var.set(self.project["swing"])
        self._refresh_grid(); self._refresh_pattern_box(); self._refresh_roll(); self._refresh_fx_vars(); self._refresh_tool_vars(); self.status.configure(text=f"已打开工程：{path}")

    # ---------- 音频编辑 ----------
    def _pick_out(self):
        return filedialog.asksaveasfilename(defaultextension=".wav", filetypes=[("WAV", "*.wav")])

    def edit_concat(self):
        files = filedialog.askopenfilenames(filetypes=[("WAV", "*.wav")])
        out = self._pick_out() if files else None
        if files and out:
            core.concat_wav(list(files), out); self.status.configure(text=f"已拼接：{out}")

    def edit_trim(self):
        f = filedialog.askopenfilename(filetypes=[("WAV", "*.wav")])
        out = self._pick_out() if f else None
        if f and out:
            info = core.wav_info(f)
            core.trim_wav(f, out, 0, info["seconds"] / 2)
            self.status.configure(text=f"已裁剪前半：{out}")

    def edit_volume(self):
        f = filedialog.askopenfilename(filetypes=[("WAV", "*.wav")])
        out = self._pick_out() if f else None
        if f and out:
            core.volume_wav(f, out, 1.5); self.status.configure(text=f"音量已调整：{out}")

    def _edit_simple(self, fn, label):
        f = filedialog.askopenfilename(filetypes=[("WAV", "*.wav")])
        out = self._pick_out() if f else None
        if f and out:
            try:
                fn(f, out)
            except ValueError as exc:
                messagebox.showerror(label + "失败", str(exc)); return
            self.status.configure(text=f"{label}完成：{out}")

    def edit_normalize(self):
        self._edit_simple(core.normalize_wav, "标准化")

    def edit_fade(self):
        self._edit_simple(lambda f, o: core.fade_wav(f, o, 0.5, 0.5), "淡入淡出")

    def edit_reverse(self):
        self._edit_simple(core.reverse_wav, "反转")

    def edit_fx(self):
        self._sync_controls()
        fx = self.project["fx"]
        self._edit_simple(lambda f, o: core.effect_wav(
            f, o, fx["reverb"], fx["delay"], fx["eq_low"], fx["eq_mid"], fx["eq_high"],
            self.project["bpm"]), "效果链")

    def edit_mix(self):
        base = filedialog.askopenfilename(title="伴奏 WAV", filetypes=[("WAV", "*.wav")])
        over = filedialog.askopenfilename(title="人声/乐器 WAV", filetypes=[("WAV", "*.wav")]) if base else None
        out = self._pick_out() if over else None
        if base and over and out:
            try:
                core.mix_wav(base, over, out)
            except ValueError as exc:
                messagebox.showerror("混轨失败", str(exc)); return
            self.status.configure(text=f"混轨完成：{out}")

    def edit_record(self):
        out = self._pick_out()
        if out:
            self.status.configure(text="录音中 5 秒…")
            self.update_idletasks()
            try:
                core.record_wav(out, 5)
            except ValueError as exc:
                messagebox.showerror("录音失败", str(exc)); return
            self.status.configure(text=f"录音已保存：{out}（可用混轨叠到伴奏）")

    def edit_mixdown(self):
        files = filedialog.askopenfilenames(title="选多条轨道 WAV", filetypes=[("WAV", "*.wav")])
        out = self._pick_out() if files else None
        if files and out:
            pans = [0.0, -0.5, 0.5, -0.25, 0.25]
            tracks = [{"path": f, "volume": 1.0, "pan": pans[i % len(pans)]}
                      for i, f in enumerate(files)]
            try:
                core.mix_tracks_wav(tracks, out)
            except ValueError as exc:
                messagebox.showerror("多轨混音失败", str(exc)); return
            self.status.configure(text=f"多轨立体声混音完成：{out}（{len(files)} 轨，限幅防削波；精细音量/声像用 CLI mixdown）")

    def edit_waveform(self):
        f = filedialog.askopenfilename(filetypes=[("WAV", "*.wav")])
        if f:
            info = core.wav_info(f)
            peaks = core.waveform_peaks(f, 16)
            loudest = max(max(abs(a), abs(b)) for a, b in peaks)
            self.status.configure(text=f"波形 {info['seconds']}秒 {info['channels']}声道 "
                                       f"峰值{info['peak']}({info['peak_db']}dB) RMS{info['rms']} DC{info['dc_offset']} 峰值包络最大{loudest:.3f}")

    def edit_speed(self):
        f = filedialog.askopenfilename(filetypes=[("WAV", "*.wav")])
        out = self._pick_out() if f else None
        if f and out:
            core.speed_wav(f, out, 1.5); self.status.configure(text=f"已变速×1.5：{out}")


def run_gui():
    App().mainloop()
