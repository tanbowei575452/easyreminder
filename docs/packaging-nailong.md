# 奶龙桌宠 · 打包发行指南

## 快速打包

```powershell
# 进入项目目录
cd C:\Users\SCEACE\Easyreminder

# 安装打包工具
.venv\Scripts\pip.exe install pyinstaller==6.22.3

# 打包成单个 exe
.venv\Scripts\pyinstaller.exe --noconfirm --onefile --windowed --name "奶龙桌宠" src\nailong_pet.py
```

产物在 `dist/奶龙桌宠.exe`，双击即可运行。

---

## 打包选项说明

| 参数 | 说明 |
|------|------|
| `--onefile` | 打包成单个 exe（方便分发） |
| `--windowed` | 无控制台窗口（桌面应用） |
| `--name` | 输出文件名 |

---

## 包含依赖

打包会自动包含：
- Python 运行时
- tkinter（Python 自带）
- Pillow（图像渲染）

---

## 分发

将 `dist/奶龙桌宠.exe` 复制到任意位置即可运行。

首次运行会在 `%LOCALAPPDATA%\奶龙桌宠.json` 创建配置档案。

---

## 自定义素材

如需使用真实图片素材：

1. 准备透明背景 PNG（推荐尺寸 264×304，2倍超采样）
2. 放入 `assets/mascot/` 目录
3. 文件名对应表情 key：
   - `heart.png` - 捧爱心（招牌）
   - `happy.png` - 大笑
   - `sleep.png` - 睡觉
   - `normal.png` - 平常
   - `pat.png` - 被摸头
   - `love.png` - 害羞
   - `surprise.png` - 惊喜
   - `yawn.png` - 打哈欠
   - `spin.png` - 转圈
   - `jump.png` - 蹦跳

---

Enjoy! 🐉💛
