# 同类软件调研（2026-12-22，v1.4 加强依据）

原则：只学功能与工作流优点，不学广告/会员/付费墙；纯 Python 标准库能真落地的才落地，
落不了的诚实写进 README 短板。不抄任何开源代码，只学优点自写。

## v1.4 逐家优点 → 落地

### LMMS（开源，GitHub LMMS/lmms）
- 优点：Piano Roll 量化按钮与网格吸附、底部力度/声像编辑、音阶/和弦标记高亮、
  FX Mixer 效果链与预设、Tap Tempo 敲击测速、混音台电平/削波指示。
- 落地：卷帘量化 1/2/4/8 步、吸附音阶、复制段、力度编辑（重拍/渐强/渐弱/人性化）、
  8 个效果预设、敲击测速函数+节拍时值表。
- 没做：VST/LADSPA 插件宿主、SoundFont、任意分辨率（1/192）量化、逐音声像。
- 来源：https://github.com/LMMS/lmms/releases/tag/v1.2.0-rc2
  https://github.com/LMMS/lmms/releases/tag/v1.3.0-alpha.2
  https://www.linuxlinks.com/LMMS/

### Audacity（开源）
- 优点：波形选区裁剪（Trim）、Fade In/Out 与 Adjustable Fade 曲线、Normalize 目标峰值
  （默认 -1dB 留余量）+去直流偏移、效果菜单分组与用户预设、Reverb/Delay/EQ、限幅器。
- 落地：裁剪微淡化防咔哒、三曲线淡化、标准化目标峰值+去直流、波形峰值包络/峰值dB/RMS/DC、
  效果预设可微调、软限幅软拐点。
- 没做：波形拖拽选区/非破坏性剪辑、实时效果、降噪/修音、插件宿主。
- 来源：https://manual.audacityteam.org/man/effect_menu_built_in.html
  https://www.lucidsamples.com/blog/your-essential-guide-to-mastering-the-audacity-editor

### Ardour（开源 DAW）
- 优点：多轨混音台每轨推子+声像+静音/独奏、自动化、stem 导出、峰值表与响度助手、
  区域裁剪/淡化/量化/移调编辑。
- 落地：多条 WAV 按每轨音量/等功率声像/偏移混成立体声、工程四轨声像+立体声混音导出、
  限幅防削波。
- 没做：总线/发送/插件链、VCA、响度标准化（LUFS）、无限轨道专业混音台。
- 来源：https://ardour.org/features.html
  https://en.wikipedia.org/wiki/Ardour_(audio_processor)

### FL Studio
- 优点：Piano Roll 量化（Alt+Q）、Scale Highlighting 音阶高亮、Chord Stamp/和弦进行工具、
  力度轨、移调/复制选区、Mixer 分轨与效果预设。
- 落地：量化/吸附音阶/复制/力度/单轨移调、音阶助手（音阶音+各级三和弦+走向）、效果预设。
- 没做：和弦印章拖拽、Ghost Notes、滑音/琶音器工具、AI 分离。
- 来源：https://nameonthebeat.com/en-us/blogs/alles-over-beats/fl-studio-piano-roll
  https://violetrecording.com/how-to-use-the-piano-roll-in-fl-studio/

### GitHub 开源 DAW 生态（LMMS/Audacity/Ardour/Zrythm 等）
- 优点：开源免费、钢琴卷帘+混音台+效果链的完整工作流、许可证清晰（多为 GPL 系）。
- 落地：只学工作流与功能形态，全部自写纯标准库 DSP/编辑逻辑，不复制代码。
- 没做：插件格式（VST3/CLAP/LV2）宿主。
- 来源：https://github.com/naranyala/awesome-foss-audio-software
  https://buildforpeople.dev/articles/best-open-source-audio-editors

### 节拍换算参考
- 优点：四分音符=60000/BPM ms，附点×1.5、三连音×2/3，附点八分延迟与 1/64 混响预延迟常用。
- 落地：tempo_table 全时值表（ms/秒/Hz）+ GUI 助手页 + CLI theory。
- 来源：https://guides.aden.space/bpm-to-ms-delay-times/zh
  https://midiroll.windseed.app/zh/guides/bpm-key-camelot-chord-guide

## v1.4 落地清单
效果预设 8 个（可微调）、波形编辑增强（微淡化/三曲线/去直流/峰值包络）、钢琴卷帘
量化/吸附/复制/力度/移调、多轨声像混音立体声导出、节拍/音阶助手、参数校验与限幅、
分轨前缀防路径穿越、GUI 入口与深浅主题一致。全部免费、无广告、无会员。

---


原则：只学功能与工作流优点，不学广告/会员/付费墙；能用纯 Python 标准库落地的才落地，
落不了的诚实写进 README 短板。以下为本轮网络+GitHub 搜索来源与逐家优点。

## 逐家优点 → 小狗音乐落地情况

### FL Studio（Image-Line）
- 优点：Playlist 编排、Piano Roll、Chord Progression Tool 建议和弦进行与低音线、
  Automation Clips 自动化任意参数（滤波扫频/淡出）、Mixer 分轨导出（Split mixer tracks）、
  Loop Starter 按曲风给起点。
- 已落地：多 pattern 编排（v1.1）、钢琴卷帘（v1.1）、**自动化包络+预设（v1.3）**、
  **导出分轨（v1.3）**、**和弦进行扩到 9 种+4 种伴奏型（v1.3）**、工程模板（v1.3）。
- 未落地：Stem Separation（AI 分离已有歌曲）、500 轨混音台、插件生态——非完整 DAW。
- 来源：https://www.image-line.com/fl-studio/editions/producer-edition
  https://www.image-line.com/fl-studio/editions/all-plugins-edition
  https://choppstudios.com/guides/how-to-export-stems-for-mixing/

### BandLab
- 优点：免费多轨工作室、Sampler（录自定义声音/采样库）、Drum Machine、Looper 循环包、
  SongStarter 一键生成歌曲想法、自动化轨（音量/声像/FX 断点包络）、
  Project → Download → Tracks 导出分轨、Splitter 分离人声/鼓/贝斯。
- 已落地：一键预设/整曲（v1.0-1.1）、**用户 WAV 采样音色（v1.3，Sampler 简化版）**、
  **自动化包络（v1.3）**、**导出分轨（v1.3）**。不学其会员分层。
- 未落地：云端采样库、AI 分离、AutoPitch 修音、母带预设。
- 来源：https://play.google.com/store/apps/details?id=com.bandlab.bandlab&hl=en_GB
  https://help.bandlab.com/hc/en-us/articles/360021039314-Using-Automation
  https://www.soundverse.ai/blog/article/best-app-to-make-music

### GarageBand（Apple）
- 优点：Touch/Smart Instruments 新手友好、Drummer 虚拟鼓手、Apple Loops、
  节拍器+Count-in 倒数（1-2 小节）、音量自动化、工程模板、多轨录音。
- 已落地：预设一键出 demo、**节拍器+倒数小节（v1.3，首拍重音，可导出节拍器轨）**、
  **工程模板 6 个（v1.3）**、自动化（v1.3）。
- 未落地：真实采样乐器库、Drummer 智能鼓手、Live Loops 现场触发。
- 来源：https://support.apple.com/en-sg/guide/garageband-iphone/chsb34b9757/ios
  https://countin.band/blog/click-track-garageband/
  https://zoundroom.com/en/blog/best-multitrack-recording-apps-for-phone

### LMMS（开源，GitHub）
- 优点：Beat+Bassline Editor、Piano Roll、Song Editor、FX Mixer 多通道、
  内置合成器/采样器/SoundFont、Automation 支持、MIDI/FL 工程导入，免费开源。
- 已落地：步进网格/pattern/钢琴卷帘/效果链（v1.0-1.2）、**音色库 8 种预设（v1.3）**、
  **自动化（v1.3）**。
- 未落地：SoundFont/VST 宿主、64 通道 FX Mixer。
- 来源：https://www.opensourcefeed.org/software/alternative-to/fl-studio/
  https://hiphopmakers.com/free-music-production-software/comment-page-2
  https://enlisted.directory/alternatives/reason

### Audacity（开源）
- 优点：多轨录音编辑、Envelope Tool 包络淡入淡出、无限撤销/重做、效果菜单、
  外部编码器导出 MP3、崩溃恢复。
- 已落地：WAV 编辑/混轨/效果链/MP3 借编码器（v1.2）、**GUI 撤销/重做 Ctrl+Z/Y（v1.3）**、
  自动化包络（v1.3）。
- 未落地：波形级精细编辑、插件宿主、崩溃恢复。
- 来源：https://hiphopmakers.com/free-music-production-software/comment-page-2
  https://statpit.com/best/digital-audio-software/

### Ableton Live
- 优点：Session View 实时触发 clips、Arrangement View 时间线、Capture MIDI、
  Simpler 采样器、Arpeggiator/Scale 等 MIDI 效果、深度自动化、音频 Warping。
- 已落地：pattern 编排≈clips 拼歌（v1.1）、**琶音伴奏型（v1.3，Arpeggiator 思路）**、
  采样音色（v1.3）、自动化（v1.3）。
- 未落地：实时触发演奏、Warping 变速不变调、Capture MIDI。
- 来源：https://www.ableton.com/en/live/what-is-live
  https://gitnux.org/best/digital-audio-software/

### Cakewalk by BandLab / Cakewalk Sonar
- 优点：Arranger Track 段落化编排（前奏/主歌/副歌整块移动、保存多套编排、模板）、
  Automation Lanes 自动化轨、Track Templates 轨道模板、Take Lanes 多次录音拼贴。
- 已落地：整曲结构段落（v1.1）、**工程模板（v1.3）**、**自动化包络（v1.3）**。
- 未落地：多套编排并存、Take Lanes、VST3 宿主。
- 来源：https://help.cakewalk.com/hc/en-us/articles/60842012007833-Using-the-Arranger-Track-in-Cakewalk-Sonar
  http://taylor.cakewalk.com/Documentation?product=Cakewalk&language=4&help=Automation.08.html
  https://musictech.com/tutorials/cakewalk/easy-song-structure-experiments-with-cakewalks-arranger/

### GitHub 开源 DAW：Zrythm / Ardour
- Zrythm 优点：和弦助手（Chord pad/建议）、钢琴卷帘+力度编辑、无限自动化、音频增益/淡化编辑。
- Ardour 优点：专业多轨录音/混音、自动化、导出分轨、插件支持。
- 已落地：和弦进行/伴奏（v1.3 增强）、力度/音长（v1.1）、自动化+分轨（v1.3）。
- 未落地：插件格式支持（VST3/CLAP/LV2）、专业混音台总线。
- 来源：http://github.com:443/zrythm/zrythm
  https://omnifeed.com/apps/open-source-daws/
  https://www.tecmint.com/free-music-creation-or-audio-editing-softwares-for-linux/

### 歌词轨方向（LoFile Studio 等）
- 优点：歌词轨固定可见、按行拆到小节、同步歌词导出 .lrc/.srt、分轨导出、
  首拍重音节拍器+预备拍、段落标记。
- 已落地：**歌词轨（一小节一行）+ 导出 LRC + MIDI 歌词事件（v1.3）**、节拍器倒数（v1.3）。
- 未落地：歌词视频、AI 演唱、字幕 SRT。
- 来源：https://lofile-studio.lowify.space/zh.html

## 本轮结论（v1.3 落地清单）
自动化包络、节拍器/倒数、导出分轨、歌词轨+LRC、和弦进行扩充+伴奏型（大小三和弦修正）、
音色库 8 种、用户 WAV 采样音色、工程模板 6 个、GUI 撤销/重做、MIDI 导出修复
（跟编排/音长/力度/swing/歌词/倒数）。全部免费、无广告、无会员。

## v1.5 轮（2026-12-22 晚上轮：MIDI 导入 / 音频分析 / 和弦检测）

### LMMS（开源）
- 优点：MIDI 导入导出齐全（钢琴卷帘可打开外部 .mid 继续编）、频谱分析仪看频率分布、
  钢琴卷帘 pitch bend 弯音编辑。
- 落地：**MIDI 导入**（SMF type0/1、PPQ、tempo、running status、velocity0 关音，
  量化 16 步/小节、鼓通道映射、歌词 meta 一并导入）；**音频分析**（中段 Hann 窗 FFT
  频段能量+主频）。pitch bend 未落地（16 步网格无弯音轨，诚实留短板）。
- 来源：https://openmacapps.com/apps/lmms/

### FL Studio 2026（Image-Line）
- 优点：Chord Detection 和弦检测（弹一组音自动报和弦名）、Chord Stamp 和弦印章、
  MIDI 预览、Audio Logger 崩溃恢复录音想法。
- 落地：**和弦检测**（大/小/减/增/属七/大七/小七/挂留/六/九等 + 根音 + 转位，
  认不出返回 unknown+音级集合；CLI chord + GUI 助手页）。不学云会员/AI 云功能；
  Audio Logger 式自动恢复未落地。
- 来源：https://www.image-line.com/fl-studio-learning/fl-studio-online-manual/html/basics_new.htm

### Ardour 9.0（开源 DAW）
- 优点：感知频谱分析窗（多信号叠加对比）、pianoroll 窗独立编辑。
- 落地：单文件频谱分析（频段占比/主频/峰值 RMS/波峰因数/静音/过零率，CLI analyze
  + GUI 音频编辑页）。多信号叠加对比未落地（先单文件真分析）。
- 来源：https://9to5linux.com/ardour-9-0-open-source-daw-brings-pianoroll-windows-cue-recording-and-more

### Audacity（开源）
- 优点：频谱分析（Plot Spectrum）、响度标准化（LUFS 目标）。
- 落地：频段能量与近似响度（RMS 近似并明说非 EBU R128 认证 LUFS，不冒充）；
  已有标准化（目标峰值+去直流，v1.4）与之配合。真 LUFS（K 加权+门限）未落地。
- 来源：https://manual.audacityteam.org/man/effect_menu_built_in.html

### GitHub libraz/libsonare
- 优点：BPM/key/chords/loudness（EBU R128）一站式音频分析思路，Apache-2.0。
- 落地：只学「分析报告一次给全」的思路，全部自写纯标准库（迭代 FFT、频段能量、
  和弦模板匹配），不抄代码；BPM/key 自动检测与真 EBU R128 未落地（诚实说明）。
- 来源：https://github.com/libraz/libsonare

### v1.5 落地清单
MIDI 导入（量化/鼓映射/截断与警告明说/输出不静默覆盖）、音频分析（FFT 频段/主频/
峰值 RMS dBFS/近似响度/波峰因数/静音占比/过零率）、和弦检测（常见和弦+转位+
unknown 诚实返回）；CLI import-midi/analyze/chord + GUI 入口。无广告无会员。
