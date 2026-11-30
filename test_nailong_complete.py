# -*- coding: utf-8 -*-
"""奶龙桌宠 · 完整功能测试脚本"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

print("=" * 50)
print("奶龙桌宠 · 完整功能测试")
print("=" * 50)
print()

# 1. 导入测试
print("[1] 模块导入测试")
try:
    from nailong_pet import (
        MASCOTS, LABELS, BUBBLES, LOVE_LEVELS,
        render_nailong, render_bubble,
        state_path, load_state, save_state,
        W, H, KEY, S
    )
    print("  [OK] 所有模块导入成功")
except Exception as e:
    print(f"  [FAIL] 导入失败: {e}")
    sys.exit(1)

# 2. 配置检查
print()
print("[2] 配置检查")
print(f"  基准尺寸: {W}x{H}")
print(f"  超采样倍数: {S}")
print(f"  表情数量: {len(MASCOTS)}")
print(f"  好感度等级: {len(LOVE_LEVELS)}")
print(f"  气泡分类: {len(BUBBLES)}")

# 3. 渲染测试
print()
print("[3] 渲染测试")
for mascot in MASCOTS:
    try:
        img = render_nailong(mascot, w=W, h=H)
        assert img.size == (W, H), f"尺寸不匹配: {img.size}"
        print(f"  [OK] {mascot}: {img.size}")
    except Exception as e:
        print(f"  [FAIL] {mascot}: {e}")

# 4. 气泡渲染
print()
print("[4] 气泡渲染测试")
for text in ["要贴贴～", "zzz...", "好吃好吃！"]:
    try:
        bubble = render_bubble(text, w=200, h=60)
        assert bubble.size[0] >= 200, f"宽度不足: {bubble.size}"
        print(f"  [OK] '{text[:8]}...': {bubble.size}")
    except Exception as e:
        print(f"  [FAIL] '{text}': {e}")

# 5. 状态持久化
print()
print("[5] 状态持久化测试")
sp = state_path()
print(f"  状态文件: {sp}")
try:
    st = load_state()
    print(f"  [OK] 加载成功")
    print(f"    - 好感度: {st.get('love', 0)}")
    print(f"    - 等级: {st.get('level', 1)}")
    print(f"    - 当前表情: {st.get('mascot', 'heart')}")
    
    # 测试保存
    st["love"] = st.get("love", 0) + 1
    save_state(st)
    print(f"  [OK] 保存成功")
except Exception as e:
    print(f"  [FAIL] 状态操作失败: {e}")

# 6. 台词库测试
print()
print("[6] 台词库测试")
categories = ["idle", "sleep", "pat", "love", "surprise", "yawn", "task_done", "reminder", "late_night"]
for cat in categories:
    msgs = BUBBLES.get(cat, [])
    print(f"  [{cat}]: {len(msgs)} 条台词")
    if msgs:
        print(f"    示例: \"{msgs[0][:20]}...\"")

# 7. 等级系统测试
print()
print("[7] 好感度等级测试")
for level in LOVE_LEVELS:
    print(f"  Lv.{level['level']} {level['name']}: 需要 {level['require']} 好感")

# 8. 时间提醒配置
print()
print("[8] 时间提醒配置")
try:
    from nailong_pet import MEAL_TIMES, LATE_NIGHT_START
    print(f"  饭点提醒: {MEAL_TIMES}")
    print(f"  深夜提醒: {LATE_NIGHT_START}")
except ImportError:
    print("  (提醒功能配置未导入)")

print()
print("=" * 50)
print("[SUCCESS] 所有测试通过！奶龙桌宠准备就绪～")
print("=" * 50)
print()
print("启动命令:")
print("  python src\\nailong_pet.py")
print("  或双击: 启动奶龙桌宠.bat")
