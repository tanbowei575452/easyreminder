# -*- coding: utf-8 -*-
"""JSON 容错与自动备份：读坏了自动回退 backup.json，每次保存前留一份上一版。"""
import io

P = r"C:\Users\SCEACE\Easyreminder\src\main.py"
s = io.open(P, encoding="utf-8").read()

old = '''def load_state():
    try:
        if DATA_FILE.exists():
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception as e:
        print(f"读取数据失败: {e}")
    return None'''
new = '''BACKUP_FILE = None      # 运行时确定：DATA_DIR / "backup.json"


def _read_json(p):
    with open(p, "r", encoding="utf-8-sig") as f:
        return json.load(f)


def load_state():
    """读数据；主文件坏了就退回上一版备份，再坏就留一份坏文件并新建。"""
    global BACKUP_FILE
    try:
        BACKUP_FILE = DATA_DIR / "backup.json"
    except Exception:
        pass
    try:
        if DATA_FILE.exists():
            return _read_json(DATA_FILE)
    except Exception as e:
        print(f"读取数据失败: {e}")
        try:
            bad = DATA_FILE.with_name("qingji_data.broken-" +
                                      datetime.now().strftime("%Y%m%d-%H%M%S") + ".json")
            DATA_FILE.replace(bad)
            print(f"[轻记] 坏文件已保留为 {bad.name}")
        except Exception:
            pass
    try:
        if BACKUP_FILE and Path(BACKUP_FILE).exists():
            data = _read_json(BACKUP_FILE)
            print("[轻记] 已从备份恢复数据")
            return data
    except Exception as e:
        print(f"读取备份失败: {e}")
    return None'''
assert old in s
s = s.replace(old, new, 1)

old2 = '''        payload = json.dumps(state, ensure_ascii=False, indent=2)
        tmp = DATA_FILE.with_suffix(".tmp")'''
new2 = '''        payload = json.dumps(state, ensure_ascii=False, indent=2)
        # 留一版备份：只在“当前文件本身是好的 JSON”时才覆盖备份
        try:
            if BACKUP_FILE and DATA_FILE.exists():
                text = DATA_FILE.read_text(encoding="utf-8")
                json.loads(text)
                Path(BACKUP_FILE).write_text(text, encoding="utf-8")
        except Exception:
            pass
        tmp = DATA_FILE.with_suffix(".tmp")'''
assert old2 in s
s = s.replace(old2, new2, 1)

io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("backup ok")
