# FrameMint · 商品短片工作室

用一至四张商品图生成一条无水印 MP4。浏览器只连接本机 Python 服务。使用 U²-NetP 做前景分割，用程序编排镜头、中文标题、调色及合成配乐。支持 CPU，无需云端密钥。

![FrameMint 示例界面](preview.png)

## Windows 快速启动

1. 安装 64 位 Python 3.11 或 3.12。解压整个项目，双击 `Start.cmd`。
2. 首次安装依赖和抠图模型需要联网。看到本地网址后，保留启动窗口，在自动打开的浏览器中点击「试用示例图」或上传照片。
3. 默认生成 15 秒竖屏短片。浏览器预览默认静音，可打开音量。点击「下载视频」，或到 `outputs` 查看自动保存的文件。关闭启动窗口即可停止服务。

## 拍什么、怎么选

- 单图会在全景、局部特写、角度变化、结尾展示四个镜头中复用。多图按上传顺序循环。推荐四张依次选主图、细节、另一角度和品牌图。
- 支持 JPG、PNG、WebP。最多 4 张，单张不超过 12 MiB，合计不超过 40 MiB，每张至多 3200 万像素。建议使用完整、主体居中、背景简洁的商品图。
- 竖屏 720×1280、方形 960×960、横屏 1280×720。时长可选 10、15 或 20 秒。H.264，24 fps，配乐可关闭。
- 可先选配色、画幅、时长和文案再上传，或在成片后调整并重新生成。文案留空时使用通用短句。工具不推断品牌、功效、价格或规格。
- 透明 PNG 会保留透明边缘。玻璃、反光和复杂背景可能导致抠图缺失，关闭「AI 抠图」即可保留原图。运动来自二维合成，无法生成商品未拍摄的背面。
- 生成过程中一次只能处理一条视频。原图只在内存里处理，视频会一直保存在本地，请按需清理。请勿将服务暴露在公网。

## 从源码运行

在解压目录创建并激活 Python 虚拟环境，然后运行

```sh
python -m pip install -r requirements.txt
python vision.py
python app.py
```

第二条命令从 [rembg 的模型镜像](https://github.com/danielgatis/rembg/releases/tag/v0.0.0) 下载 U²-NetP 并校验 SHA-256。下载失败仍可运行，使用原图或自带透明背景的 PNG。恢复联网后重新运行第二条命令并重启工具。Linux 可安装 Noto Sans CJK。也可将环境变量 `FRAMEMINT_FONT` 指向中文字体文件。

运行 `python -m unittest discover -s tests -v` 验证请求限制、透明图和四张图的真实编码顺序。测试无需网络或模型。提交问题时请附系统版本、图片尺寸、画幅和重现步骤，不要附带敏感素材。

## English

FrameMint turns 1–4 still product images into a 10, 15 or 20 second H.264 ad with four shots, optional Chinese captions and a synthesized soundtrack. The Chinese interface runs on localhost. Install Python 3.11 or 3.12 and a Chinese font, then use the three commands above or double-click Start.cmd on Windows. Click the example link to try the included soda can. Uploads trigger rendering automatically. Completed videos remain in outputs. No API key is required.

AI is used for foreground segmentation only. Crops, animation, captions and music are procedural. Disable cutout for difficult backgrounds. This project does not synthesize unseen views or verify product claims.

## 组件及来源

- [U²-Net](https://github.com/xuebinqin/U-2-Net) by Qin et al. · foreground segmentation, small U²-NetP model downloaded separately.
- [OpenCV](https://github.com/opencv/opencv), [NumPy](https://numpy.org/), [Pillow](https://python-pillow.org/) · image processing.
- [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg) and [FFmpeg](https://ffmpeg.org/) · MP4 encoding.
- MIT covers the original project code. External packages, model weights, fonts and user media have their own terms. The source archive excludes third-party binaries and model weights.
