# 小狗音乐 puppy-music v1.5.0

干净无广告的做音乐小软件：步进音序器 + 多 pattern 编排 + 自动伴奏 + 音色/采样 + 自动化 + 歌词轨 + 效果预设 + 钢琴卷帘工具 + 多轨立体声混音 + 节拍/音阶助手 + MIDI 导入 + 音频频谱分析 + 和弦检测，导出 WAV / MP3 / MIDI / 分轨 / LRC。
纯 Python 标准库合成音频（wave/struct/math），不用装任何音源。调研与逐家优点见 [RESEARCH.md](RESEARCH.md)。

## 学了同类的什么优点
- FL Studio / LMMS：16 步步进网格、pattern 循环、钢琴卷帘（v1.4 量化/吸附音阶/复制/力度编辑）、Automation Clips 自动化、分轨导出、和弦进行工具、效果预设、Tap Tempo/音阶助手、MIDI 导入与频谱分析（v1.5，学 LMMS）、Chord Detection 和弦检测（v1.5，学 FL 2026，不学云会员）
- Ardour 9 / Audacity / libsonare（GitHub）：频谱分析窗与响度分析思路（v1.5 单文件 FFT 频段/主频/近似响度，明说非 EBU R128 LUFS）
- GarageBand / BandLab：预设/模板一键出 demo、节拍器+倒数、Sampler 采样音色、SongStarter 式一键生成（不学会员套路）
- Cakewalk：Arranger 段落编排、自动化轨、工程/轨道模板
- Audacity：WAV 波形编辑（裁剪微淡化/三曲线淡化/标准化去直流/波形峰值）、效果预设、无限撤销思路（GUI Ctrl+Z/Y）
- Ardour：多轨混音台每轨音量+声像、立体声混音导出、限幅防削波
- Ableton / Zrythm / Ardour（GitHub 开源）：clips 拼歌、琶音、和弦助手、分轨导出

## 功能
- 步进音序器：旋律网格（按音阶行）+ 底鼓/军鼓/踩镲 16 步，BPM、音阶（大调/小调/五声音阶/小调五声/多利亚）、根音、Swing 律动
- 多 pattern 编排：最多 16 个 pattern 新建/克隆/删除/移调，编排文本如 `B B A A C C` 拼整曲；一键整曲结构 前奏→主歌→副歌→主歌→副歌→尾奏（12 小节）
- 钢琴卷帘：两八度音阶网格左键写/删音、右键循环音长 1→2→4 步，音长/力度进 WAV 与 MIDI
- 自动伴奏（v1.3 增强）：9 种和弦进行（流行/悲伤/电子/中国风/卡农/安达卢西亚/爵士 ii-V-I/Lo-fi/摇滚）× 4 种伴奏型（柱式/琶音分解/律动低音/抒情长音），大小三和弦按音阶自动对
- 音色库+采样（v1.3）：8 种音色预设（电钢/钢琴感/八音盒/长笛感/弦乐垫/拨弦/合成主音/合成贝斯感）；选自己的 WAV 作采样音色按音高播放（文件缺失诚实报错）
- 工程模板（v1.3）：流行整曲/电子循环/中国风抒情/摇滚乐队/Lo-fi 放松/爵士咖啡馆，一键整套起点
- 自动化包络（v1.3）：主音量+旋律/低音/和弦/鼓各一条小节增益包络，预设淡入/淡出/起伏/副歌抬升
- 节拍器+倒数（v1.3）：全曲节拍器、开头 0-4 小节倒数、首拍重音，可单独导出节拍器 WAV
- 歌词轨（v1.3）：一小节一行，导出同步歌词 .lrc，MIDI 带歌词事件
- 合成器：正弦/方波/三角/锯齿 + ADSR；双振荡器失谐 + 次低音 + 低通滤波；鼓声纯合成
- 混音效果：三段 EQ→反馈延迟（附点八分跟 BPM）→Schroeder 混响→软限幅；四轨音量+声像（v1.4）
- 效果预设（v1.4）：干声清爽/温暖大厅/明亮流行/舞台回声/Lo-fi磁带/低音增强/空灵通透/亲密小房间，一键整套可微调
- 钢琴卷帘工具（v1.4）：量化、吸附音阶、复制前半到后半、力度重拍/渐强/人性化、单轨移调
- 多轨混音（v1.4）：多条 WAV 按音量/声像/偏移混成立体声；工程导出立体声混音
- 节拍/音阶助手（v1.4）：BPM 时值表（附点/三连音/预延迟）、音阶音与各级和弦提示
- MIDI 导入（v1.5）：type0/1、PPQ、tempo 定 BPM、running status、歌词 meta；量化 16 步/小节（每小节一 pattern，上限 16 小节截断明说）、通道10 鼓映射底鼓/军鼓/踩镲、自家多通道按轨/其余按音高分轨（<55 低音）；输出已存在不静默覆盖（--force 才覆盖）
- 音频分析（v1.5）：中段 Hann 窗 FFT 频段能量（低/中低/中高/高占比）、主频、峰值/RMS dBFS、近似响度（RMS 近似，非 EBU R128 LUFS）、波峰因数、静音占比、过零率
- 和弦检测（v1.5）：音高集合识别大/小/减/增/属七/大七/小七/挂留/六/九等+根音+转位，认不出返回 unknown+音级集合
- 导出 WAV（效果链、标准化、防削波）、MP3（借系统 ffmpeg/lame，没有时明确报错）、MIDI（按编排多轨、含音长/力度/swing/歌词）、**分轨 WAV（v1.3，干声同长对齐，可选带效果）**、LRC
- 工程保存/打开 JSON（旧版工程自动兼容）
- 音频编辑：WAV 拼接/裁剪（微淡化防咔哒）/音量/变速/标准化（目标峰值+去直流）/淡入淡出三曲线/反转/加效果链或预设/混轨叠加/多轨混音/波形峰值信息
- 录音：借 ffmpeg 录麦克风到 WAV，无麦克风/无 ffmpeg 时明确报错，可改用系统录音机+混轨
- 界面深/浅切换、撤销/重做（Ctrl+Z/Y）、Ctrl+S 保存，试听用系统播放器

## 用法
```bash
python puppy_music.py            # 打开界面（创作工具页：模板/伴奏/音色/采样/节拍器/自动化/歌词）
python puppy_music.py templates  # 列出模板/和弦进行/伴奏型/音色
python puppy_music.py demo --template pop_song --mp3 --lrc --stems stems --out mysong
python puppy_music.py demo --preset chinese --out mysong   # 示例曲 wav+mid+json
python puppy_music.py generate --template lofi_chill --out song.json
python puppy_music.py generate --preset pop --progression canon --style arp --instrument music_box --count-in 1 --automation fade-out --lyrics "第一句|第二句" --out song.json
python puppy_music.py generate --preset electronic --sample my.wav --sample-root 60 --out song.json
python puppy_music.py export song.json --wav song.wav --mp3 song.mp3 --midi song.mid --stems stems --lrc song.lrc
python puppy_music.py metronome -o click.wav --bpm 120 --bars 8
python puppy_music.py templates  # 含效果预设列表
python puppy_music.py demo --template pop_song --fx-preset warm_hall --out mysong
python puppy_music.py export song.json --stereo mix.wav --fx-preset bright_pop
python puppy_music.py fx song.wav -o fx.wav --preset echo_stage --reverb 0.2  # 预设+微调
python puppy_music.py mixdown beat.wav voice.wav pad.wav -o mix.wav --volumes 1,0.9,0.6 --pans 0,-0.3,0.4 --offsets 0,0.5,0
python puppy_music.py roll song.json -o song2.json --snap-scale --quantize 2 --copy 0:8:8 --velocity accent --transpose 0
python puppy_music.py theory --bpm 120 --root 60 --scale major
python puppy_music.py waveform song.wav --buckets 32
python puppy_music.py import-midi in.mid -o song.json   # 输出已存在不覆盖，加 --force 才覆盖
python puppy_music.py analyze song.wav                 # 频段/主频/峰值RMS/近似响度/静音占比
python puppy_music.py chord --notes 60,64,67           # 也支持 C,E,G；转位写 E4,G4,C5
python puppy_music.py trim a.wav -o t.wav --start 1 --end 3 --fade-ms 10
python puppy_music.py fade a.wav -o f.wav --in 0.5 --out-sec 0.5 --curve equal_power
python puppy_music.py normalize a.wav -o n.wav --target 0.89 --remove-dc
python puppy_music.py fx song.wav -o fx.wav --reverb 0.4 --delay 0.2 --eq-low 3
python puppy_music.py normalize song.wav -o n.wav
python puppy_music.py mix beat.wav voice.wav -o mix.wav --offset 2 --gain 0.8
python puppy_music.py record -o voice.wav --seconds 10   # 需 ffmpeg+麦克风
python puppy_music.py info song.wav
python puppy_music.py concat a.wav b.wav -o c.wav
python puppy_music.py trim a.wav -o t.wav --start 1 --end 3
python puppy_music.py volume a.wav -o v.wav --gain 1.5
python puppy_music.py speed a.wav -o s.wav --factor 1.5
```

## 已知短板（诚实说明）
- 不是完整 DAW：无 VST/插件宿主、无云端采样音源库、无 AI 分离/修音/母带；录音依赖系统 ffmpeg+麦克风，MP3 依赖系统 ffmpeg/lame
- 音色是基础波形合成+ADSR 预设，不如采样音源真实；用户采样是变速变调播放（音高越高越短），工程只记采样文件路径，换电脑要重新选
- 每个 pattern 仍是 16 步一小节（靠多 pattern 编排成整曲，量化/复制也在 16 步内）；自动化是小节级增益包络（不是任意参数/断点拖拽）；效果是简化 DSP，立体声混音两声道共用同一效果参数（无独立左右混响）
- 波形编辑是整文件处理（无波形拖拽选区/非破坏性剪辑）；多轨混音各轨采样率须一致；音阶助手只给三和弦与走向提示，不自动改旋律
- 分轨默认干声（无效果链），与整曲混音听感不同，这是专业分轨惯例；加 --stems-wet 可带效果
- MIDI 导入是量化导入：16 步/小节、音长取 1/2/4 步、上限 16 小节，同一步多音只留力度最大者（pad 和弦音除外）；pitch bend/弯音、非 4/4 拍号不还原（会警告）；外部多通道非自家布局时按音高分轨，和弦轨可能留空
- 音频分析是单文件中段窗口 FFT（非多信号叠加频谱窗）；近似响度是 RMS 近似，不是 EBU R128 认证 LUFS；无 BPM/key 自动检测
- 和弦检测是音级集合模板匹配（不看时序/声部进行），对称和弦（减七/增三）根音按低音优先，可能与乐理标注不同
- 变速会变调；试听依赖系统播放器；GUI 未真机桌面验证（离屏验证），未真实听音（波形数据校验）
