# 奶龙桌宠项目

## 快速开始

双击 `启动奶龙桌宠.bat` 即可运行。

或者：
```powershell
python src\nailong_pet.py
```

## 功能特性

### 基础状态（待机循环）
- 轻轻起伏呼吸
- 偶尔眨眼、歪头
- 随机掏出小爱心（招牌动作）
- 冒泡泡文字："要贴贴～"
- 久等犯困：耷拉眼皮、蜷成一团睡觉、飘 Zzz
- 鼠标一动立刻惊醒，猛地弹起来

### 鼠标直接交互
- **单击戳它**：抖身子、歪头，随机表演（蹦跳/转圈/比爱心）
- **连续快速戳**：会"闹脾气"，鼓腮扭头不理你
- **拖拽拎起**：按住拖到任意位置，松手"啪"落地回弹
- **右键菜单**：调节大小/透明度/静音、换表情、投喂、隐藏

### 陪伴 & 实用轻提醒
- **学习模式**：长时间不动鼠标，安静陪着；定时提醒休息
- **时间小提示**：到饭点、深夜温柔提醒
- **好感度系统**：多戳多陪涨好感，升级解锁新表情

### 轻养成玩法
- **好感度等级**：初见 → 朋友 → 知己 → 挚友 → 守护
- **小投喂**：菜单里点投喂，开心打滚
- **特殊彩蛋**：深夜长按触发星光许愿动画

## 文件结构

```
Easyreminder/
├── src/
│   ├── nailong_pet.py      # 主程序
│   ├── nailong_pet_main.py  # 独立入口
│   └── pet_app.py           # 原轻记桌宠（保留）
├── assets/
│   └── mascot/              # 素材目录（可选）
├── docs/
│   └── nailong-pet-guide.md # 使用指南
└── 启动奶龙桌宠.bat          # 快捷启动
```

## 打包发行

```powershell
pip install pyinstaller==6.22.3
pyinstaller --noconfirm --onefile --windowed --name "奶龙桌宠" src\nailong_pet.py
```

产物在 `dist/奶龙桌宠.exe`

## 依赖

- Python 3.10+
- tkinter（Python 自带）
- Pillow（PIL）

安装依赖：
```powershell
pip install Pillow
```

## 配置持久化

所有设置保存在 `%LOCALAPPDATA%\奶龙桌宠.json`

```json
{
  "mascot": "heart",
  "love": 0,
  "level": 1,
  "x": 1788,
  "y": 980,
  "alpha": 100,
  "scale": 100,
  ...
}
```

## 快捷键

| 快捷键 | 功能 |
|--------|------|
| Ctrl+Alt+P | 切换鼠标穿透 |
| Ctrl+Alt+H | 显示/隐藏桌宠 |
| Ctrl+Alt+R | 重置位置 |

## 一句话总结

这只奶龙不闹腾，安安静静蹲在桌面，会跟你比爱心、陪你刷题，累的时候逗它玩一下，主打一个治愈解压 ♡
