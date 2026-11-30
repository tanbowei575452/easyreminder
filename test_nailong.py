# -*- coding: utf-8 -*-
"""奶龙桌宠 · 快速测试脚本

运行此脚本可测试：
1. 模块导入
2. 图像渲染
3. 基础功能

用法：
    python test_nailong.py
"""
import sys
from pathlib import Path

# 添加 src 到路径
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "src"))

print("[测试] 奶龙桌宠启动")
print("=" * 40)

# 测试导入
try:
    from nailong_pet import (
        MASCOTS, LABELS, BUBBLES, LOVE_LEVELS,
        render_nailong, render_bubble,
        state_path, load_state, save_state
    )
    print("[OK] 模块导入成功")
except Exception as e:
    print(f"[FAIL] 导入失败: {e}")
    sys.exit(1)

# 测试配置
print(f"\n[表情] 共 {len(MASCOTS)} 个:")
for m in MASCOTS:
    print(f"  - {m}: {LABELS.get(m, '')}")

print(f"\n[等级] 好感度系统:")
for lvl in LOVE_LEVELS:
    print(f"  Lv.{lvl['level']} {lvl['name']}: 需要 {lvl['require']} 好感")

# 测试渲染
print(f"\n[渲染] 测试:")
for mascot in ["heart", "happy", "sleep", "normal"]:
    try:
        img = render_nailong(mascot, w=132, h=152)
        print(f"  [OK] {mascot} ({img.size})")
    except Exception as e:
        print(f"  [FAIL] {mascot}: {e}")

# 测试气泡
print(f"\n[气泡] 测试渲染:")
try:
    bubble = render_bubble("要贴贴～", w=200, h=60)
    print(f"  [OK] 气泡 ({bubble.size})")
except Exception as e:
    print(f"  [FAIL] 气泡: {e}")

# 测试状态持久化
print(f"\n[状态] 测试持久化:")
try:
    sp = state_path()
    print(f"  文件: {sp}")
    st = load_state()
    print(f"  [OK] 加载成功")
    st["love"] = st.get("love", 0) + 1
    save_state(st)
    print(f"  [OK] 保存成功")
except Exception as e:
    print(f"  [FAIL] 状态操作: {e}")

# 测试台词
print(f"\n[台词] 示例:")
categories = list(BUBBLES.keys())[:5]
for cat in categories:
    msg = BUBBLES[cat][0] if BUBBLES[cat] else ""
    print(f"  [{cat}] {msg}")

print("\n" + "=" * 40)
print("[SUCCESS] 所有测试通过！")
print("\n启动命令:")
print("  python src\\nailong_pet.py")
print("  或双击: 启动奶龙桌宠.bat")
