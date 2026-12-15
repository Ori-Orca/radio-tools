# radio-tools · 射电连续谱图像源检测

从一张射电 FITS 图像出发，用 **SEP、Aegean、PyBDSF** 找源、画圈、输出星表，再与参考星表做位置匹配。可将高角分辨率图像平滑为低分辨率样本，用于超分辨率实验的数据准备和结果评估。项目不含重建模型或训练权重。

**第一次使用**建议依次完成环境安装、离线自检、P17 实验。已有图像想直接调参，可跳到[参数实验](#参数实验)。

## 1. 安装环境

推荐 Ubuntu 22.04、CPython 3.10 和 Bash。CPU 即可。完整 P17 实验建议预留 8 GB 内存和 6 GB 磁盘空间，实际用量取决于并行度和实验次数。Windows 可用 Ubuntu 22.04 的 WSL2，或用 VS Code Remote SSH 连接 Linux。

私有仓库需要先接受协作邀请并完成 GitHub 登录。下载 ZIP 的用户解压后进入含 `setup.sh` 的目录，跳过克隆步骤。

```bash
sudo apt-get update
sudo apt-get install -y git curl ca-certificates python3.10 python3.10-venv
git clone https://github.com/Ori-Orca/radio-tools.git
cd radio-tools
uname -m
```

**仅当架构是 aarch64 时**，在 Ubuntu 22.04 上额外安装编译工具和 Boost 1.74。无 sudo 权限时请让管理员预装系统包。x86_64 使用 PyBDSF 的 Linux wheel，无需这一步。

```bash
sudo apt-get install -y build-essential gfortran-11 gfortran python3.10-dev \
  libboost-python-dev libboost-numpy-dev
```

在干净的仓库目录中安装，不要复制他人的虚拟环境。安装脚本不使用 sudo，若检测到同名的外部环境会停止，以免覆盖已有依赖。

```bash
bash setup.sh
.venv/bin/python reproduce.py smoke
```

自检使用固定随机种子生成一张 400 × 300 的测试图和一条参考记录，检查三种程序能否定位、匹配和出图。无需下载巡天数据，结束后自动清理临时图。看到 `PASS sep`、`PASS aegean`、`PASS pybdsf` 且各自定位误差小于 1 像素即可继续。

| 环境 | 主要版本 | 安装清单 |
| --- | --- | --- |
| `.venv` | SEP 1.4.1、AegeanTools 2.3.5、NumPy 2.2.6 | [主环境锁定文件](requirements-main.lock) |
| `.bdsf` | PyBDSF 1.14.1、NumPy 1.26.4 | [分组源检测环境](requirements-bdsf.lock) |

已在 Ubuntu 22.04.5 ARM64 上使用离线缓存包与独立编译依赖测试。x86_64 已验证依赖包可下载，未实机跑完整实验。没有网络的机器需要提前准备安装包和输入文件。

两套环境均使用 Astropy 6.1.7、SciPy 1.15.3 和 Pillow 12.3.0。ARM64 由 [build_arm.sh](build_arm.sh) 校验并编译固定版本源码。复现实验请用 `setup.sh`，旧的 `requirements.txt` 仅用于查阅单环境兼容范围。VS Code 中可选 `.venv/bin/python` 作主解释器，PyBDSF 使用下方明确给出的路径。

## 2. 复现 P17 实验

```bash
# 只下载、校验输入并生成参考表。想直接跑完整实验也可以跳过这行
.venv/bin/python reproduce.py prepare

# 自动准备数据、生成模拟图、运行六组检测并统计匹配
.venv/bin/python reproduce.py p17 --cores 6 --out results/p17
cat results/p17/summary.csv
```

输入来自 [LOFAR LoTSS DR2 官方发布页](https://www.lofar-surveys.org/dr2_release.html)。首次运行通过 HTTPS 下载约 1.03 GB。仓库不附带巡天数据，使用数据发表成果时请按官方说明引用。

| 文件 | 内容 |
| --- | --- |
| `data/LoTSS-DR2-P17.fits` | [6″ 原图](https://www.lofar-surveys.org/public/DR2/mosaics/P17/mosaic-blanked.fits)，9794 × 9794，约 767 MB |
| `data/P17-official-20as.fits` | [官方 20″ 图](https://www.lofar-surveys.org/public/DR2/mosaics/P17/low-mosaic-blanked.fits)，3264 × 3264，约 85 MB |
| `data/P17-reference.csv` | 从 [v1.2 增值星表](https://www.lofar-surveys.org/public/DR2/catalogues/combined-release-v1.2-LM_opt_mass.fits) 截取覆盖该天区的赤经区段，按 6″ 图的 WCS 和有限像素筛选，得到 10,456 个唯一源，只保留名称和坐标 |
| `results/p17/preparation/simulated-20as.fits` | 由 6″ 图平滑、按步长 3 采样生成，像素尺度为 4.5″。准备阶段的 SEP 附带输出不计入六组统计 |

两张图和星表区段均校验 SHA-256。星表只下载文件头与约 173 MB 的数据段，服务器或代理需支持 HTTP Range。程序会缓存输入，重新运行时复用。每次完整实验请换新的 `--out`，如 `results/p17-run2`。运行进度和拟合警告见输出目录下的 `official.log` 和 `simulated.log`。

### 参考结果

下表为 Ubuntu 22.04.5、ARM64、Python 3.10.12 下的基线。括号内为 15″ 内有参考源的检测记录数。不同体系结构、浮点舍入或拟合收敛情况可能改变临界检测数。

| 输入 | SEP 检测区域 | Aegean 高斯分量 | PyBDSF 分组源 |
| --- | ---: | ---: | ---: |
| 官方 20″ | 4,948（4,594） | 6,543（5,929） | 5,989（5,326） |
| 6″ 平滑至 20″ | 3,010（2,747） | 3,768（3,390） | 3,574（3,090） |

**复跑记录**：上表使用本仓库的 `reproduce.py p17`，在独立环境中用已缓存并校验的输入跑完六组检测，画圈数与星表行数一致。初次实验直接向 PyBDSF 传入原有文件，官方图得到 5,974（5,318），模拟图得到 3,570（3,087）。本次分别多 15 和 4 个源。脚本统一将图像转换为 float32，并在当前环境重新生成模拟图。两次都有部分拟合达到迭代上限的警告，尚未定位数量差异的确切原因。请保存自己的日志和汇总表。

Aegean 计数包含带标志位的分量。最近邻允许多条记录指向同一参考源，以上数字不能直接解释为准确率、召回率或算法排名。

## 参数实验

先完成 `prepare`，再改变一个变量。下例只改检测阈值，其他设置保持一致。脚本会保存每档命令、运行日志、画圈图、星表和总表，不改源代码。

```bash
bash sweep.sh
cat results/sweep/summary.csv

# 同一张图，固定 5σ，比较 Aegean 两种岛阈值
METHOD=aegean SIGMAS="5" ISLAND=3 OUT=results/aeg-isl3 bash sweep.sh
METHOD=aegean SIGMAS="5" ISLAND=4 OUT=results/aeg-isl4 bash sweep.sh

# 换自己的图，没有对应星表时明确禁用匹配
IMAGE=data/my.fits CATALOG="" METHOD=pybdsf SIGMAS="5 6" OUT=results/my bash sweep.sh
```

在 P17 官方 20″ 图上的 SEP 参考结果如下。阈值升高后检测数量下降，不能把多检出的区域直接当作真实天体。

| 阈值 | 检测区域 | 15″ 内有邻源 |
| --- | ---: | ---: |
| 4σ | 6,742 | 5,982 |
| 5σ | 4,948 | 4,594 |
| 6σ | 3,931 | 3,697 |

默认 `METHOD=sep`，`SIGMAS="4 5 6"`。在 VS Code 中并排查看 `results/sweep/sigma-4/circles.png` 与 `sigma-6/circles.png`，检查新增的圈是否集中在亮源旁瓣或噪声较大的边缘。对应的 `.command` 文件记录实际运行的命令。

| Python 参数 | sweep.sh 环境变量 | 默认设置与调整建议 |
| --- | --- | --- |
| `--sigma` | `SIGMAS` | 单次默认 5。降低阈值会纳入更弱的候选，也可能增加噪声检测 |
| `--minarea` | `MINAREA` | SEP 默认 5 个相邻像素。增大后可能漏掉小源 |
| `--island` | `ISLAND` | Aegean、PyBDSF 默认 3σ，不得高于主阈值。调低后相邻亮峰更可能连成同一片区域 |
| `--target` | `TARGET` | 单位角秒。0 保留原图。参数扫描默认 0。直接运行 Python 若省略此项，6″ 圆波束且 1.5″/像素的图自动降至 20″，其他图保持原样 |
| `--stride` | 直接用 Python | 平滑后的像素采样步长。默认自动估计，每个目标波束至少保留两个像素 |
| `--catalog` | `CATALOG` | CSV 或 FITS，列名 `source_name,ra,dec`，赤经赤纬用度。换天区必须换表或禁用 |
| `--radius` | `RADIUS` | 默认 15″。只改变匹配判定，不改变检测结果 |
| `--cores` | `CORES` | Aegean、PyBDSF 默认 4 核，完整 P17 实验默认 6 核 |
| `--freq-hz` | 直接用 Python | 手动指定 PyBDSF 观测频率。若 RESTFRQ 是谱线静止频率，请另行指定实际观测频率 |

## 自己的图像和批处理

输入应为二维连续谱 FITS，有赤经、赤纬顺序的天球 WCS、`BMAJ`、`BMIN` 和亮度单位 `Jy/beam`、`mJy/beam` 或 `uJy/beam`。允许额外单元素轴。多通道或多偏振数据需要先提取平面。

```bash
.venv/bin/python radio_sep.py data/my.fits --out results/sep --target 0 --sigma 5 --minarea 5
.venv/bin/python radio_aegean.py data/my.fits --out results/aeg --target 0 --island 3
.bdsf/bin/python radio_pybdsf.py data/my.fits --out results/bdsf --target 0 --cores 4

# 对同一张图运行三个检测器
bash run_all.sh data/my.fits results/all --target 0

# 批量读取输入文件夹顶层的 .fits、.fit 和 .fits.gz
bash run_all.sh data/images results/batch --target 0
```

输入目录只放天空图像。权重、掩膜、星表和结果另放。单独调用检测脚本会覆盖同名输出，建议不同实验分目录。各 Python 入口均支持 `--help`。

## 如何读结果

以 `results/p17/official/sep/` 为例，`plain.png` 是底图，`circles.png` 标记检测中心。圆圈半径是波束长轴的 1.5 倍，仅用于定位。打开对应低分辨率 FITS 后可在 DS9 加载 `sep.reg`。

- `sep.csv` 与 `sep.fits` 记录同一批检测。`ra_deg,dec_deg` 用度，`x_fits,y_fits` 从 1 开始。峰值和噪声用 mJy/beam。其他检测器文件以对应方法命名。
- `nearest.csv` 仅在传入参考表时生成。`distance_arcsec` 是最近邻角距离，`matched` 表示是否在指定半径内。
- 模拟图使用圆高斯卷积，核半高全宽为 `sqrt(目标波束² − 原波束²)`，按波束面积比校正亮度并更新 WCS。目标角秒数必须大于输入圆波束。与官方图比较时要考虑噪声和弥散结构的差异。
- 评估超分辨率时，对真实 6″ 图和重建图都显式指定 **`--target 0`**，避免再次平滑。固定检测器和阈值，在相同天空区域做一对一配对，再比较定位误差、双源恢复和伪源。当前代码只提供最近邻初筛。

## 常见问题

| 现象 | 检查方法 |
| --- | --- |
| 找不到 bdsf | 用 `.bdsf/bin/python -c "import bdsf; print(bdsf.__version__)"`，确认选对解释器 |
| ARM 编译报缺少头文件或链接库 | 核对 Ubuntu 22.04、系统 Python 3.10、Boost 1.74、gfortran-11 和上面的开发包。其他系统的库名可能不同 |
| 提示 Matplotlib 不可用 | PyBDSF 内置绘图关闭，项目使用 Pillow 生成画圈图。以自检结果为准 |
| 校验失败或 Range 请求失败 | 检查代理是否支持分段读取、上游是否换版。将报错的缓存文件移出 data 后重试，不要跳过校验 |
| 原始 6″ 图变成了 20″ | 添加 `--target 0` 并选择新的输出目录 |

上游项目：[SEP](https://github.com/sep-developers/sep) · [Aegean](https://github.com/PaulHancock/Aegean) · [PyBDSF](https://github.com/lofar-astron/PyBDSF)
