# radio-tools

用 **SEP、Aegean 和 PyBDSF** 在射电连续谱 FITS 图像上找源、画圈、导出星表，并与参考星表做位置匹配。可把高角分辨率图平滑到指定波束，为超分辨率实验生成对照样本。项目不包含模型训练或重建代码。

## 用一张图试跑

在项目根目录执行以下命令。示例使用 [LoTSS DR2](https://www.lofar-surveys.org/dr2_release.html) 的 P17 天区官方 20″ 图，约 85 MB。只跑 SEP 时无需安装另两种检测器。

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install numpy scipy astropy Pillow sep==1.4.1
mkdir -p data
curl -fL --retry 3 -o data/P17-20.fits \
  https://www.lofar-surveys.org/public/DR2/mosaics/P17/low-mosaic-blanked.fits
python radio_sep.py data/P17-20.fits --target 0 --out results/quick
```

打开 `results/quick/circles.png` 查看检测中心。用 DS9 打开同一张 FITS 并加载 `sep.reg`，可以叠加查看坐标。圆圈半径是波束长轴的 1.5 倍，仅用于定位。

## 三种检测器

建议用 Linux、Python 3.10 和 Bash。完整安装后可以一次运行，也可以单独运行。

```bash
python -m pip install -r requirements.txt
bash run_all.sh data/P17-20.fits results/all --target 0 --cores 6

python radio_aegean.py data/P17-20.fits --out results/aeg
python radio_pybdsf.py data/P17-20.fits --out results/bdsf
```

在 Linux ARM64 上，PyBDSF 可能需要按[上游编译说明](https://github.com/lofar-astron/PyBDSF)安装。若使用独立环境，把它放在项目的 `.bdsf/` 下。`run_all.sh` 优先使用 `.venv/bin/python`，仅在存在 `.bdsf/bin/python` 时用它跑 PyBDSF。公共处理逻辑在 `radio_common.py`。

| 入口 | 每行代表什么 | 默认检测条件 |
| --- | --- | --- |
| [radio_sep.py](radio_sep.py) | SEP 去混叠后的检测区域 | 背景以上 5σ，至少 5 个相连像素 |
| [radio_aegean.py](radio_aegean.py) | Aegean 拟合的正向高斯分量 | 峰值 5σ，岛阈值 3σ |
| [radio_pybdsf.py](radio_pybdsf.py) | PyBDSF 把高斯分量分组后的源 | 峰值 5σ，岛阈值 3σ |

## 换天区和批处理

输入为二维连续谱图，要求赤经在第一轴、赤纬在第二轴，有有效的天球 WCS、`BMAJ`、`BMIN` 和亮度单位 `Jy/beam`、`mJy/beam` 或 `uJy/beam`。允许额外的单元素轴。多通道或多偏振立方体请先选择单个平面。

```bash
# 仅读取指定目录顶层的 .fits、.fit 和 .fits.gz 文件
bash run_all.sh data/images results/batch --target 0

# 可选参考表，CSV 或 FITS，列名为 source_name、ra、dec，坐标用度
python radio_sep.py data/P17-20.fits --out results/match \
  --catalog data/P17-sources.csv --radius 15
```

输入目录只放待检测图像，权重图、掩膜和 FITS 星表另放。批处理时每个文件名对应一个子目录。重跑会覆盖同名输出，请给不同实验指定不同的 `--out`。

## 生成低分辨率对照图

```bash
curl -fL --retry 3 -o data/P17-6.fits \
  https://www.lofar-surveys.org/public/DR2/mosaics/P17/mosaic-blanked.fits
python radio_sep.py data/P17-6.fits --target 20 --stride 3 --out results/low
bash run_all.sh results/low/simulated-20as.fits results/sim --target 0
```

脚本按圆高斯波束计算卷积核半高全宽 `sqrt(目标波束² − 原波束²)`，按波束面积比校正亮度并更新 WCS。平滑要求圆波束和更大的目标角秒数。模拟图与官方低分图的噪声和弥散结构可能不同。

| 参数 | 用途 |
| --- | --- |
| `--target 0` | 保留原图分辨率。省略时，6″ 圆波束且像素尺度为 1.5″ 的图自动降至 20″，其他图保留原分辨率 |
| `--stride` | 平滑后采样步长，默认根据波束与像素尺度估计 |
| `--sigma` | 主检测阈值，默认 5 |
| `--minarea` | SEP 最少连通像素数，默认 5 |
| `--island` | Aegean 和 PyBDSF 的岛阈值，默认 3 |
| `--freq-hz` | 为 PyBDSF 指定实际观测频率，单位 Hz |
| `--cores` | Aegean 和 PyBDSF 的并行核数，默认 4 |

## 输出与结果解读

- `plain.png` 和 `circles.png` 为展示图。定量分析使用 FITS 与星表。
- 同名 CSV、FITS 表及 DS9 区域文件按检测器命名。`x_fits`、`y_fits` 从 1 开始。`ra_deg`、`dec_deg` 单位为度。峰值和局部噪声用 mJy/beam。
- 指定参考表后生成 `nearest.csv`。其中 `distance_arcsec` 为最近邻角距离，`matched` 标记是否在阈值内，默认 15″。多个检测可指向同一参考源。

以下为 P17 实测示例，括号内是 15″ 内有参考源的记录数。参考表取自有效图像范围内的 10,456 个 LoTSS DR2 增值源，未随代码分发。

| 输入 | SEP 区域 | Aegean 分量 | PyBDSF 分组源 |
| --- | ---: | ---: | ---: |
| 官方 20″ | 4,948（4,594） | 6,543（5,929） | 5,974（5,318） |
| 6″ 平滑至 20″ | 3,010（2,747） | 3,768（3,390） | 3,570（3,087） |

该次 PyBDSF 运行出现拟合达到迭代上限的警告，Aegean 保留了带标志位的分量。三种算法的计数单位不同，不能按总数排名。评估超分辨率时，建议固定检测器和阈值，在相同天空范围做一对一匹配，分别检查位置误差、双源恢复和伪源。

