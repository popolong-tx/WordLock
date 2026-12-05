"""Android TV 模拟器 UI 自动化辅助：按文本/resource-id 精确点击 WebView 元素。"""
import subprocess
import sys
import xml.etree.ElementTree as ET

ADB = r"D:/workbuddy_space/TOOL/.workbuddy/tmp/buildenv/sdk/platform-tools/adb.exe"
LOCAL = r"D:/workbuddy_space/TOOL/wordlock/tools/_ui_dump.xml"


def adb(*args):
    return subprocess.run([ADB] + list(args), capture_output=True, text=True).stdout


def dump():
    adb("shell", "uiautomator", "dump", "//sdcard/_ui_dump.xml")
    adb("pull", "//sdcard/_ui_dump.xml", LOCAL)
    return ET.parse(LOCAL).getroot()


def nodes(root):
    return list(root.iter("node"))


def find(root, text=None, rid=None):
    for n in nodes(root):
        if text is not None and n.get("text") == text:
            return n
        if rid is not None and n.get("resource-id") == rid:
            return n
    return None


def center(node):
    b = node.get("bounds")
    if not b:
        return None
    import re
    nums = [int(x) for x in re.findall(r"\d+", b)]
    if len(nums) != 4 or nums[2] <= nums[0]:
        return None
    return ((nums[0] + nums[2]) // 2, (nums[1] + nums[3]) // 2)


def tap(node):
    c = center(node)
    if not c:
        return False
    adb("shell", "input", "tap", str(c[0]), str(c[1]))
    return True


def scroll(direction):
    if direction == "down":      # 页面向下滚动（手势上滑）
        adb("shell", "input", "swipe", "960", "900", "960", "400", "300")
    else:                         # 页面回到顶部（手势下滑）
        adb("shell", "input", "swipe", "960", "300", "960", "900", "300")


def progress(root):
    n = find(root, rid="studyMeta")
    return n.get("text") if n is not None else ""


if __name__ == "__main__":
    root = dump()
    if len(sys.argv) >= 3 and sys.argv[1] == "tap":
        kind, val = sys.argv[2], sys.argv[3]
        direction = sys.argv[4] if len(sys.argv) > 4 else "top"
        scroll(direction)
        root = dump()
        n = find(root, text=val) if kind == "text" else find(root, rid=val)
        print("progress:", progress(root))
        print("found:", n.get("text") if n is not None else None,
              "bounds:", n.get("bounds") if n is not None else None)
        print("tapped:", tap(n) if n is not None else False)
    elif len(sys.argv) >= 2 and sys.argv[1] == "quizopt":
        root = dump()
        box = find(root, rid="quizOpts")
        bb = [int(x) for x in __import__("re").findall(r"\d+", box.get("bounds"))]
        cands = [n for n in nodes(root)
                 if n.get("clickable") == "true"
                 and n is not box
                 and (lambda c: c and bb[0] <= c[0] <= bb[2] and bb[1] <= c[1] <= bb[3])(center(n))]
        print("progress:", progress(root), "candidates:", len(cands))
        for n in cands[:4]:
            print("  ", repr(n.get("text")), n.get("bounds"))
        if cands:
            print("tapped:", tap(cands[0]))
    else:
        for n in nodes(root):
            t = n.get("text") or n.get("resource-id")
            if t and ("说对" in t or "基本对" in t or "下一题" in t or "quiz" in t.lower()):
                print(repr(t), n.get("bounds"))
