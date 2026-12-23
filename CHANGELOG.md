# 更新日志

## v1.5.0（2026-12-22）
- MIDI 导入（学 LMMS MIDI 导入导出）：SMF type0/1、PPQ division、tempo meta 定 BPM（无则 120）、note on/off（velocity 0 视为 off）、running status、SysEx/meta 跳过、歌词 meta 导入歌词轨；量化 16 步/小节、每小节一个 pattern（上限 16，超出截断并警告）、音长取 1/2/4 步、通道10 鼓映射（35/36 底鼓、38/40 等军鼓、42/44/46 等踩镲，未知鼓忽略并计数警告）；自家导出式多通道（0旋律/1低音/2和弦）按通道分轨保往返，其余按音高分轨（<55 低音、>=55 旋律）；非法/截断/SMPTE/空文件抛人话 ValueError；CLI import-midi（输出已存在不静默覆盖，--force 才覆盖）+ GUI 音频编辑页导入入口
- 音频分析（学 LMMS/Ardour 9 频谱分析仪、Audacity 频谱/响度、libsonare 分析思路只学不抄）：自写迭代 FFT，中段 Hann 窗，频段能量占比（低<250/中低250-2k/中高2k-6k/高>6k）、主频（抛物线插值）、峰值/RMS dBFS、近似响度（明说 RMS 近似、非 EBU R128 认证 LUFS）、波峰因数、静音占比、过零率；空/不存在 WAV 校验报错；CLI analyze + GUI 音频编辑页
- 和弦检测（学 FL Studio 2026 Chord Detection）：大/小/减/增/挂二/挂四/五和弦/大七/属七/小七/小大七/半减七/减七/六/小六/add9/九等模板识别+根音+转位（低音非根音标 /低音名），认不出诚实返回 unknown+音级集合；CLI chord --notes 60,64,67 或 C,E,G（转位 E4,G4,C5）+ GUI 助手页
- 调研见 RESEARCH.md v1.5 轮节（LMMS/FL Studio 2026/Ardour 9.0/Audacity/libsonare 逐家优点与来源）

## v1.4.0（2026-12-22）
- 效果预设（学 LMMS FX Mixer/Audacity 效果预设）：8 个命名预设 干声清爽/温暖大厅/明亮流行/舞台回声/Lo-fi磁带/低音增强/空灵通透/亲密小房间，整套 EQ+混响+延迟一键应用且可再微调；CLI fx --preset、demo/generate/export --fx-preset，GUI 混音页预设行
- 波形编辑增强（学 Audacity）：裁剪两端微淡化防咔哒、淡入淡出三曲线（线性/等功率/指数）、标准化目标峰值+去直流偏移、波形峰值包络与峰值dB/RMS/DC 信息（CLI waveform，GUI 音频编辑页）
- 钢琴卷帘工具（学 LMMS/FL）：量化到 1/2/4/8 步网格（碰撞保力度大者）、吸附音阶防跑调、复制一段到别处可移调、力度编辑（重拍/渐强/渐弱/人性化/统一）、单轨移调；GUI 卷帘工具栏 + CLI roll
- 多轨混音导出（学 Ardour/FL 混音台）：任意多条 WAV 按每轨音量/声像（等功率律）/偏移混成立体声 WAV，软限幅防削波（CLI mixdown）；工程四轨声像滑杆+立体声混音导出（export --stereo，GUI 混音页）
- 节拍/音阶助手（学 LMMS Tap Tempo、FL 音阶高亮/和弦提示）：BPM 时值表（一拍/附点八分/三连音/十六分/小节/混响预延迟 ms·Hz）、敲击测速、音阶音与各级三和弦名称/走向提示（CLI theory，GUI 助手页）
- 安全与防爆音：效果/混音/裁剪/淡化/标准化参数严格校验（越界/NaN 报错）、软限幅改软拐点（正常电平不压扁、峰值不超上限）、分轨文件名前缀防路径穿越、混轨负偏移等旧隐患修复
- UI：卷帘工具栏分组、混音页预设行+声像滑杆、助手页、音频编辑多轨混音/波形信息入口；深/浅主题递归覆盖框架/标签/按钮/文本/滑杆保持一致
- 调研见 RESEARCH.md v1.4 节（LMMS/Audacity/Ardour/FL Studio + GitHub 开源 DAW 逐家优点与来源）

## v1.3.0（2026-12-22）
- 自动化包络（学 FL Automation Clips/Cakewalk·BandLab 自动化轨）：主音量+四轨各一条 [[小节,增益]] 线性包络，预设 淡入/淡出/起伏/副歌抬升/清除，渲染/分轨都生效
- 节拍器+倒数（学 GarageBand）：全曲节拍器、开头 0-4 小节倒数、首拍重音；可单独导出节拍器 WAV，分轨含节拍器轨，LRC/MIDI 时间自动含倒数偏移
- 导出分轨（学 FL Split mixer tracks/BandLab Download Tracks）：旋律/低音/和弦/鼓(+节拍器) 各一 WAV，同长同起点对齐，默认干声、可选带效果链
- 歌词轨（学歌词轨软件）：一小节一行存工程，导出同步歌词 .lrc，MIDI 带歌词 meta 事件
- 自动伴奏增强（学 FL 和弦进行工具/GarageBand Smart Instruments）：和弦进行扩到 9 种（+卡农/安达卢西亚/爵士 ii-V-I/Lo-fi/摇滚），伴奏型 柱式/琶音/律动低音/抒情长音；修正和弦大小三（旧版一律大三，vi 级应为小三）
- 音色库+采样（学 GarageBand/BandLab 虚拟乐器与 Sampler）：8 种音色预设（电钢/钢琴感/八音盒/长笛感/弦乐垫/拨弦/合成主音/合成贝斯感，波形+ADSR 整套）；用户 WAV 作采样音色按音高变速播放，文件缺失/静音诚实报错
- 工程模板 6 个（学 GarageBand/Cakewalk 模板）：流行整曲/电子循环/中国风抒情/摇滚乐队/Lo-fi 放松/爵士咖啡馆，含伴奏/音色/结构/自动化/歌词占位
- GUI：新增「创作工具」页（模板/伴奏/音色/采样/节拍器/自动化/歌词/分轨/LRC）、撤销/重做（学 Audacity，Ctrl+Z/Y，Ctrl+S 保存）、底部小节/时长/BPM 显示
- 修复 MIDI 导出：旧版只重复 pattern A，现按编排逐小节导出，含音长/力度/swing/和弦音程/歌词/倒数偏移
- CLI：templates 列表、metronome 命令，demo/generate 加 --template/--progression/--style/--instrument/--sample/--count-in/--metronome/--automation/--lyrics，export/demo 加 --stems/--lrc
- 调研见 RESEARCH.md（FL/BandLab/GarageBand/LMMS/Audacity/Ableton/Cakewalk/Zrythm/Ardour 逐家优点与来源）

## v1.2.0（2026-12-22）
- 效果链（纯标准库 DSP）：三段 EQ（biquad 低架/峰值/高架）→反馈延迟（附点八分跟 BPM）→Schroeder 混响（梳状+全通）→软限幅，渲染带 1.2 秒尾巴，标准化可选
- 混音台：旋律/低音/和弦/鼓四轨音量滑杆；合成器升级双振荡器失谐+次低音+低通，预设各带效果/音色参数
- 导出 MP3：借系统 ffmpeg(libmp3lame)/lame，无编码器时诚实报错提示先导 WAV；CLI demo/export 加 --mp3
- 录音：借 ffmpeg 录麦克风（dshow/avfoundation/pulse·alsa），失败明确报错；混轨叠加把人声 WAV 叠到伴奏
- 音频编辑补：标准化、淡入淡出、反转、给 WAV 加效果链（CLI fx/normalize/fade/reverse/mix/record）
- 学 LMMS FX Mixer/TripleOscillator、Audacity 效果菜单与外部编码器导出、GarageBand/BandLab 的 MP3 导出

## v1.1.0（2026-12-22）
- 多 pattern 编排：最多 16 个 pattern（新建/克隆/删除/移调），编排文本拼整曲，旧工程自动兼容
- 一键整曲结构：前奏→主歌→副歌→主歌→副歌→尾奏 12 小节（前奏去鼓、副歌升八度加密、尾奏只留 pad/bass）
- 钢琴卷帘页：两八度网格写音、音长 1/2/4 步、力度，WAV/MIDI 同步生效
- Swing 律动滑杆（奇数步延迟，WAV/MIDI 同步）；CLI demo/generate 加 --structure/--arrangement/--swing
- 学 FL Studio Playlist / LMMS Song Editor / Ableton Clips 的 pattern 拼歌与 GarageBand 段落结构

## v1.0.0（2026-12-22）
- 首版：16 步步进音序器（旋律+鼓点）、四种波形合成器+ADSR、合成鼓声
- 一键和弦进行、随机旋律（按音阶）、预设 流行/电子/中国风五声/摇滚
- 钢琴键盘点奏+录入音序器，工程 JSON 保存/打开
- 导出 WAV（防削波淡入淡出）与多轨 MIDI
- WAV 拼接/裁剪/音量/变速编辑，深/浅界面
- 无广告无捆绑无会员
