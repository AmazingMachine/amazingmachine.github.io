# WBoard Wallpaper Server Assets & Generation Guide

本目录是 `wallboard` 模块的静态资源仓库（会直接同步至 GitHub Pages：`https://amazingmachine.github.io/wboard/`）。
客户端通过 [WallboardConfig.java](../wallboard/src/main/java/com/wallboard/WallboardConfig.java) 请求：

```text
https://amazingmachine.github.io/wboard/walls.json
```

`walls.json` 中的所有图片与缩略图均使用相对路径，客户端会自动基于 `walls.json` 所在 URL 拼接为完整的 HTTPS 地址。

---

## 一、目录结构规范

请严格按以下目录结构放置生成的壁纸资源与缩略图：

```text
wboard/
├── README.md                 # 本说明文档
├── generate_walls_json.py    # 扫描目录并自动生成 walls.json 的脚本
├── walls.json                # 客户端读取的清单文件（由脚本或 AI 根据目录内容生成）
├── singles/                  # 【单张静态壁纸】jpg / jpeg / png / webp
│   ├── 001_minimal_dune.jpg
│   └── ...
├── collections/              # 【图片合集】每个子文件夹对应 1 个合集（至少 2 张，建议 3~8 张）
│   ├── 01_cyber_night/
│   │   ├── 01.jpg
│   │   ├── 02.jpg
│   │   └── 03.gif            # 合集内也可以混入 .gif（客户端会在合集页自动显示 GIF 角标）
│   └── ...
├── gifs/                     # 【GIF 动态壁纸】仅放独立单张 .gif（列表静止展示首帧，预览页播放）
│   ├── 001_neon_rain.gif
│   └── ...
└── thumbs/                   # 【缩略图目录】与上面三个目录一一镜像，供瀑布流列表快速加载
    ├── singles/
    │   └── 001_minimal_dune.jpg
    ├── collections/
    │   └── 01_cyber_night/
    │       ├── 01.jpg
    │       ├── 02.jpg
    │       └── 03.jpg        # GIF 的缩略图必须是静态图（取首帧导出为 .jpg/.webp）
    └── gifs/
        └── 001_neon_rain.jpg # 必须为每个 GIF 生成静态缩略图，避免列表下载整张 GIF
```

---

## 二、给 AI 的生成要求（图片 / 合集 / GIF）

如果由 AI 根据本 README 批量生成或筛选壁纸，请遵守以下规格：

### 1. 通用视觉与构图要求
- **方向**：竖屏手机壁纸为主，高宽比（`height / width`）建议在 **1.5 ~ 2.25** 之间（客户端瀑布流会自动钳制在 `1.0 ~ 2.3`）。
  - 常用竖屏尺寸：`1080x1920`（9:16）、`1080x2160`（18:9）、`1080x2340`（19.5:9）、`1080x2400`（20:9）。
  - 为了让首页瀑布流具有高低错落感，建议混用不同竖屏比例（例如 `1080x1620`、`1080x1920`、`1080x2160`、`1080x2400`）。
- **画面干净**：**不要**在图片内添加文字、Logo、水印、边框或 UI 按钮（客户端没有壁纸名称字段，卡片本身已有编号和斜切角设计）。
- **无名称/分类**：客户端按目录和文件自动识别「单张 / 合集 / GIF」三种类型，**不要**给壁纸起显示标题，也不要写 `name` / `category` 字段（保持图录风格）。

### 2. 三种内容类型规格

| 类型 | 目录 | 格式要求 | 建议尺寸与大小 | 数量建议 |
| :--- | :--- | :--- | :--- | :--- |
| **单张壁纸** | `singles/` | `.jpg`（推荐）/ `.webp` / `.png` | 宽 `1080px` 左右，单张建议 `< 1.5 MB` | 建议先准备 6~12 张不同风格 |
| **图片合集** | `collections/<合集子目录>/` | 子目录内放 2~8 张同主题图片（可含 `.gif`） | 宽 `1080px` 左右；子目录名用英文小写+数字+下划线，如 `01_aurora_sky` | 建议 2~4 组不同主题合集 |
| **GIF 动图** | `gifs/` | `.gif`（循环动画，首尾尽量平滑衔接） | **宽度 ≤ 720px**（如 `540x960` 或 `720x1280`），**单个 ≤ 5 MB**（推荐 `1~3.5 MB`，保证低端机流畅解码） | 建议 2~4 个高质量竖屏动图 |

> 注意：`wallboard` 列表会自动出现「全部 / 单张 / 合集 / GIF」筛选标签（当至少存在 2 种类型时），且总条目数 **≥ 6** 时首页顶部会启用每日轮换的「今日精选」全宽大卡片。因此推荐总条目数不少于 6 项，并同时包含 `singles`、`collections`、`gifs`。

### 3. 缩略图规范（非常重要）
- **每一张**原图（包括 `singles/`、`collections/<dir>/` 内的每一张，以及 `gifs/` 内的每一个 GIF）都应在 `thumbs/` 对应路径下放置一张**静态缩略图**：
  - 宽度约 **400px**，等比例缩放高度，格式优先 `.jpg`（质量 80~85 左右，单张约 `20~60 KB`）。
  - 文件主名需与原图一致（GIF 的缩略图将扩展名改为 `.jpg` / `.webp` / `.png`，推荐 `.jpg`）。
  - 原因：GitHub Pages 带宽有限，列表页直接加载 `thumbnail`；若 GIF 没有静态缩略图，列表页会直接下载整个 GIF 文件。

### 4. 建议生成主题方向（供 AI 创作参考）
- **单张壁纸 (`singles/`)**：
  - 极简几何光影（柔和渐变、磨砂玻璃、建筑线条）
  - 自然风光微距（晨雾山脊、静谧海面、沙丘纹理、极光夜空）
  - 暗色 OLED 友好壁纸（深黑底配克制的朱砂橙/琥珀/青蓝光效）
- **图片合集 (`collections/`)**（每组 3~5 张，同主题不同视角/时段/配色）：
  - `01_desert_dusk/`：沙漠暮色系列（日落、蓝调时刻、星空沙丘）
  - `02_brutalist_light/`：极简建筑光影系列（混凝土折线、天井光束、楼梯几何）
  - `03_deep_ocean/`：深海微光系列（水波折射、深海生物荧光、海面暗流）
- **GIF 动态壁纸 (`gifs/`)**（建议循环微动效，避免画面剧烈闪烁）：
  - `001_neon_rain.gif`：赛博雨夜窗前微光与雨滴下落循环
  - `002_star_trails.gif`：静谧雪山夜空星轨或极光缓慢流动
  - `003_lava_gradient.gif`：流体金属 / 霓虹液态渐变缓慢涌动

---

## 三、生成服务端数据 `walls.json`

当图片、合集、GIF 和缩略图放入 `wboard/` 后，执行以下命令自动扫描并生成（或更新）`walls.json`：

```bash
python generate_walls_json.py
```

- 当本地安装了 Pillow 时，脚本会自动为缺失或过期的资源生成宽度 `400px` 的静态 `.webp` 缩略图到 `thumbs/` 对应路径（传入 `--no-thumbs` 可跳过生成）。
- 支持静态与动态 `.webp`；动态 `.webp` 会在 JSON 中自动标记 `"animated": true`。

### `walls.json` 数据格式说明（客户端兼容规范）

`WallpaperRepository.java` 支持以下 JSON 数组结构，**新壁纸请追加在数组末尾或保留已有 `"no"` 编号**，确保图录编号（`001`, `002`, `003-1`）稳定不变：

```json
[
  {
    "no": 1,
    "url": "singles/001_minimal_dune.jpg",
    "thumbnail": "thumbs/singles/001_minimal_dune.jpg",
    "width": 1080,
    "height": 2400
  },
  {
    "no": 2,
    "thumbnail": "thumbs/collections/01_desert_dusk/01.jpg",
    "width": 1080,
    "height": 2160,
    "images": [
      {
        "url": "collections/01_desert_dusk/01.jpg",
        "thumbnail": "thumbs/collections/01_desert_dusk/01.jpg"
      },
      {
        "url": "collections/01_desert_dusk/02.jpg",
        "thumbnail": "thumbs/collections/01_desert_dusk/02.jpg"
      }
    ]
  },
  {
    "no": 3,
    "url": "gifs/001_neon_rain.gif",
    "thumbnail": "thumbs/gifs/001_neon_rain.jpg",
    "width": 720,
    "height": 1280
  }
]
```

字段说明：
- `no`：整数编号（`1, 2, 3...`），客户端会格式化为 `001` 或合集子页 `002-1`。
- `url`：单张图片或 GIF 的相对路径（以 `.gif` 结尾会被自动识别为 GIF）。
- `images`：合集条目数组，每项包含 `url` 与 `thumbnail`。
- `thumbnail`：列表封面缩略图相对路径。
- `width` / `height`：原图宽高（像素），客户端据此计算瀑布流真实比例。

---

## 四、同步到 GitHub Pages

1. 将本 `wboard/` 目录内容提交/同步到 `amazingmachine.github.io` 仓库的 `/wboard/` 路径下（保证 `walls.json` 与 `singles/`、`collections/`、`gifs/`、`thumbs/` 处于同一相对层级）。
2. 推送后可在浏览器验证 `https://amazingmachine.github.io/wboard/walls.json` 是否正常返回 UTF-8 JSON（GitHub Pages 更新通常有数分钟缓存延迟）。
