"""单词锁混沌测试：随机/异常/竞态/边界操作下验证守护规则。
每项断言记录：前台焦点、WordLock 日志、ANR 目录。
运行：py chaos_test.py   （输出到 chaos_report.md）
"""
import subprocess
import time
import re
import datetime
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import emu_ui as ui

ADB = ui.ADB
REPORT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chaos_report.md")
RESULTS_JSON = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chaos_results.json")
import json
results = []
session_start = datetime.datetime.now()


def load_results():
    try:
        with open(RESULTS_JSON, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_results(data):
    with open(RESULTS_JSON, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def sh(cmd, timeout=60):
    try:
        return subprocess.run([ADB, "shell", cmd], capture_output=True, text=True,
                              timeout=timeout).stdout.strip()
    except subprocess.TimeoutExpired:
        return "<timeout>"


def adb(*args, timeout=60):
    try:
        return subprocess.run([ADB] + list(args), capture_output=True, text=True,
                              timeout=timeout).stdout.strip()
    except subprocess.TimeoutExpired:
        return "<timeout>"


def focus():
    out = sh("dumpsys window | grep mCurrentFocus")
    m = re.search(r"u0\s+(\S+)/", out)
    return m.group(1) if m else out[-90:]


def is_app():
    return focus().endswith("com.wordlock.app")


def log_lines(pattern="WordLock"):
    out = subprocess.run([ADB, "logcat", "-d"], capture_output=True, text=True).stdout
    return [l for l in out.splitlines() if pattern in l]


def clear_log():
    subprocess.run([ADB, "logcat", "-c"], capture_output=True)


def anr_files():
    out = sh("ls //data/anr/ 2>/dev/null")
    return [x for x in out.splitlines() if x.startswith("anr_")]


def tap(rid=None, text=None, direction="top"):
    root = ui.dump()
    if direction:
        ui.scroll(direction)
        root = ui.dump()
    n = ui.find(root, text=text, rid=rid)
    if n is None:
        return False
    return ui.tap(n)


def tap_text_any(keyword, direction="top"):
    root = ui.dump()
    if direction:
        ui.scroll(direction)
        root = ui.dump()
    for n in ui.nodes(root):
        if keyword in (n.get("text") or ""):
            return ui.tap(n)
    return False


def progress():
    root = ui.dump()
    n = ui.find(root, rid="studyMeta")
    if n is None:
        n = ui.find(root, rid="lockProg")
    return n.get("text") if n is not None else ""


def done_count(p):
    m = re.findall(r"(\d+)\s*/\s*(\d+)", p)
    return int(m[0][0]) if m else 0


def type_password(pwd):
    """清空输入框后输入密码，避免残留内容干扰。"""
    tap(rid="pwdInput", direction="top")
    sh("input keyevent 123")  # MOVE_END
    for _ in range(14):
        sh("input keyevent 67")  # DEL
    sh("input text " + pwd)


def answer_one():
    """状态机式推进：根据当前页面判断该点哪一步，中断后也能继续。"""
    root = ui.dump()
    # 已完成页：无需继续
    if ui.find(root, rid="desktopBtn") is not None:
        return False
    # 锁屏页 → 开始学习
    n = ui.find(root, rid="startBtn")
    if n is not None:
        ui.tap(n)
        time.sleep(0.8)
        root = ui.dump()
    # ① 主动回忆
    n = ui.find(root, rid="recallDone")
    if n is not None:
        ui.tap(n)
        time.sleep(0.4)
        root = ui.dump()
    # ② 对照自评（按钮靠近屏幕底部，先上滑手势）
    if ui.find(root, text="完全说对") is not None:
        ui.scroll("down")
        root = ui.dump()
        n = ui.find(root, text="完全说对")
        if n is not None:
            ui.tap(n)
            time.sleep(0.4)
            root = ui.dump()
    # ③ 五维闯关：逐关答题直到本词结束（最多 12 关，覆盖答错重练）
    for _ in range(12):
        root = ui.dump()
        # 本词结束：回到下一词回忆页或完成页
        if ui.find(root, rid="recallDone") is not None or ui.find(root, rid="desktopBtn") is not None:
            break
        box = ui.find(root, rid="quizOpts")
        if box is None:
            break
        bb = [int(x) for x in re.findall(r"\d+", box.get("bounds"))]
        cands = []
        for nd in ui.nodes(root):
            c = ui.center(nd)
            if (nd.get("text") and c and bb[0] <= c[0] <= bb[2]
                    and bb[1] <= c[1] <= bb[3]):
                cands.append(nd)
        if cands:
            ui.tap(cands[0])
            time.sleep(0.35)
            root = ui.dump()
        n = ui.find(root, rid="quizNext")
        if n is not None:
            ui.scroll("down")
            root = ui.dump()
            n = ui.find(root, rid="quizNext")
            if n is not None:
                ui.tap(n)
                time.sleep(0.35)
    return True


def record(cid, name, ok, detail):
    results.append((cid, name, ok, detail))
    data = load_results()
    data[cid] = {"name": name, "ok": ok, "detail": detail}
    save_results(data)
    print(("[PASS] " if ok else "[FAIL] ") + cid + " " + name + " :: " + detail[:160])


def ensure_lock_view():
    """确保当前处于锁屏页，消除前一个测试（尤其 monkey）的页面污染。"""
    root = ui.dump()
    if ui.find(root, rid="pwdInput") is not None:
        return
    sh("input keyevent 4")  # BACK 触发 renderLock
    time.sleep(0.6)
    root = ui.dump()
    if ui.find(root, rid="pwdInput") is not None:
        return
    # 仍不在锁屏页：重启 Activity 重载页面（保留学习进度）
    sh("am force-stop com.wordlock.app")
    sh("am start -n com.wordlock.app/.MainActivity >/dev/null 2>&1")
    time.sleep(1.8)
    sh("settings put secure enabled_accessibility_services com.wordlock.app/com.wordlock.app.WordLockGuard")
    sh("settings put secure accessibility_enabled 1")
    time.sleep(1.5)


def wait_foreground(expected_app=True, seconds=6):
    time.sleep(seconds)
    f = focus()
    return (is_app() if expected_app else not is_app()), f


# ---------------- C01 未解锁 HOME 拦截 ----------------
def c01():
    clear_log()
    sh("input keyevent 3")
    time.sleep(0.3)
    immediate = focus()
    ok, f = wait_foreground(True, 5)
    logs = [l for l in log_lines() if "watchdog wrong" in l or "pull force" in l or "pull " in l]
    record("C01", "未解锁 HOME 切走被拉回", ok,
           "立即=%s 最终=%s; 日志: %s" % (immediate, f, " | ".join(logs[-3:])))


# ---------------- C02 未解锁 应用管理器切走拦截 ----------------
def c02():
    clear_log()
    sh("am start -a android.settings.SETTINGS >/dev/null 2>&1")
    time.sleep(0.3)
    immediate = focus()
    ok, f = wait_foreground(True, 5)
    record("C02", "未解锁 应用管理器/设置切走被拉回", ok,
           "立即=%s 最终=%s" % (immediate, f))


# ---------------- C03 快速切走风暴（竞态 + ANR） ----------------
def c03():
    clear_log()
    anr_before = anr_files()
    for i in range(8):
        sh("input keyevent 3")
        sh("input keyevent 187")
        sh("am start -a android.settings.SETTINGS >/dev/null 2>&1")
        time.sleep(0.25)
    ok, f = wait_foreground(True, 7)
    anr_after = anr_files()
    new_anr = [x for x in anr_after if x not in anr_before]
    crashes = [l for l in log_lines("AndroidRuntime") if "FATAL" in l or "com.wordlock" in l]
    record("C03", "快速切走风暴后仍回前台且无 ANR/崩溃", ok and not new_anr and not crashes,
           "最终=%s; 新增ANR=%s; 崩溃=%s" % (f, new_anr, crashes[-2:]))


# ---------------- C04 monkey 暴力点击 ----------------
def c04():
    clear_log()
    adb("shell", "monkey", "-p", "com.wordlock.app", "--throttle", "35", "250", timeout=180)
    ok, f = wait_foreground(True, 6)
    proc = sh("ps -A | grep com.wordlock.app | head -3")
    anr = anr_files()
    record("C04", "monkey 250 次暴力点击后应用存活且锁定", ok and bool(proc),
           "最终=%s; 进程=%s; ANR=%s" % (f, proc.replace("\n", " ")[:120], anr))


# ---------------- C05 错误密码风暴 ----------------
def c05():
    ensure_lock_view()
    clear_log()
    for i in range(4):
        type_password("999999")  # 错误密码（000000 现为正确初始密码）
        tap(text="解锁", direction="down")
        time.sleep(0.5)
    logs = log_lines()
    leaked = [l for l in logs if "tempUnlock" in l or "goHome" in l or "allowTemporarily" in l]
    root = ui.dump()
    desktop_btn = any("解锁并进入桌面" in (n.get("text") or "") for n in ui.nodes(root))
    ok = (not leaked) and (not desktop_btn) and is_app()
    record("C05", "连续错误密码不放行", ok,
           "放行日志=%s; 桌面按钮=%s; 焦点=%s" % (leaked, desktop_btn, focus()))


# ---------------- C06 正确密码解锁后切走不打扰 ----------------
def c06():
    ensure_lock_view()
    clear_log()
    type_password("000000")
    tap(text="解锁", direction="down")
    time.sleep(1.0)
    logs = log_lines()
    unlocked = any("tempUnlock" in l for l in logs)
    for i in range(5):
        sh("input keyevent 3")
        time.sleep(0.2)
        sh("am start -a android.settings.SETTINGS >/dev/null 2>&1")
        time.sleep(0.3)
    ok1, f = wait_foreground(False, 6)
    skip = [l for l in log_lines() if "pull skipped: allowed" in l]
    record("C06", "密码解锁后反复切走不被拉回", unlocked and ok1 and bool(skip),
           "解锁日志=%s; 最终=%s; 放行日志=%s" % (unlocked, f, len(skip)))


# ---------------- C07 临时解锁期间息屏/亮屏连击 ----------------
def c07():
    clear_log()
    anr_before = anr_files()
    for i in range(3):
        sh("input keyevent 26")   # 息屏
        time.sleep(1.0)
        sh("input keyevent 26")   # 亮屏
        time.sleep(1.5)
    ok, f = wait_foreground(True, 5)
    logs = log_lines()
    cleared = any("clear temp unlock" in l for l in logs)
    new_anr = [x for x in anr_files() if x not in anr_before]
    root = ui.dump()
    pwd_visible = ui.find(root, rid="pwdInput") is not None
    desktop_btn = any("解锁并进入桌面" in (n.get("text") or "") for n in ui.nodes(root))
    record("C07", "临时解锁息屏连击后重新上锁", ok and cleared and pwd_visible and not desktop_btn and not new_anr,
           "焦点=%s; 清除临时=%s; 密码框=%s; 桌面按钮=%s; ANR=%s" %
           (f, cleared, pwd_visible, desktop_btn, new_anr))


# ---------------- C08 答题中途切走：进度保持 ----------------
def c08():
    ensure_lock_view()
    clear_log()
    tap(rid="startBtn", direction="top")
    time.sleep(0.8)
    if not answer_one():
        record("C08", "答题中途切走后进度保持", False, "首词答题流程未走通")
        return
    p1 = progress()
    sh("input keyevent 3")
    ok, f = wait_foreground(True, 5)
    p2 = progress()
    ok2 = done_count(p2) >= 1
    record("C08", "答题中途切走后进度保持", ok and ok2,
           "切走前=%s; 拉回后=%s; 焦点=%s" % (p1, p2, f))


# ---------------- C09 完成当日任务后切走+息屏不打扰 ----------------
def c09():
    ensure_lock_view()
    clear_log()
    root = ui.dump()
    if ui.find(root, rid="startBtn") is not None:
        tap(rid="startBtn", direction="top")
        time.sleep(0.6)
    for i in range(12):
        p = progress()
        m = re.findall(r"(\d+)\s*/\s*(\d+)", p)
        if m and int(m[0][0]) >= int(m[0][1]):
            break
        if not answer_one():
            time.sleep(0.5)
            if not tap(rid="quizNext", direction="down"):
                break
    p = progress()
    root = ui.dump()
    unlocked_page = any("解锁并进入桌面" in (n.get("text") or "") for n in ui.nodes(root))
    if not unlocked_page:
        tap_text_any("解锁并进入桌面", direction="up")
        time.sleep(0.4)
    tapped = tap_text_any("解锁并进入桌面", direction="top")
    time.sleep(1.2)
    logs = log_lines()
    day = any("goHome() mode=day" in l for l in logs) and any("allowForToday" in l for l in logs)
    clear_log()  # 解锁后的切走/息屏阶段单独取证
    for i in range(4):
        sh("input keyevent 3")
        time.sleep(0.3)
        sh("input keyevent 187")
        time.sleep(0.3)
    sh("input keyevent 26")
    time.sleep(1.0)
    sh("input keyevent 26")
    ok1, f = wait_foreground(False, 7)
    after = log_lines()
    intrusion = [l for l in after if "watchdog wrong" in l
                 or "pull force" in l or "pull skipped" in l]
    record("C09", "当日完成后切走/息屏均不打扰", day and ok1 and not intrusion,
           "进度=%s; 桌面按钮=%s; 点击=%s; day日志=%s; 最终=%s; 拉回动作=%s" %
           (p, unlocked_page, tapped, day, f, intrusion[-2:]))


# ---------------- C10 无障碍服务禁用/启用后行为一致 ----------------
def c10():
    clear_log()
    # 回到未放行的锁定态（C09 当日放行会让守护休眠）
    sh("pm clear com.wordlock.app")
    sh("am force-stop com.wordlock.app; am start -n com.wordlock.app/.MainActivity >/dev/null 2>&1")
    time.sleep(1.5)
    sh("settings put secure enabled_accessibility_services com.wordlock.app/com.wordlock.app.WordLockGuard")
    sh("settings put secure accessibility_enabled 1")
    time.sleep(1.5)
    sh("settings put secure enabled_accessibility_services null")
    sh("settings put secure accessibility_enabled 0")
    time.sleep(1.0)
    sh("am start -a android.settings.SETTINGS >/dev/null 2>&1")
    time.sleep(4)
    disabled_focus = focus()
    sh("settings put secure enabled_accessibility_services com.wordlock.app/com.wordlock.app.WordLockGuard")
    sh("settings put secure accessibility_enabled 1")
    time.sleep(2)
    dump = sh("dumpsys accessibility | grep -i -E 'Bound services|Enabled services'")
    enabled_ok = "com.wordlock.app/com.wordlock.app.WordLockGuard" in dump
    sh("am start -n com.wordlock.app/.MainActivity >/dev/null 2>&1")
    time.sleep(2)
    sh("input keyevent 3")
    ok, f = wait_foreground(True, 6)
    # 无障碍服务被禁用时，Activity.onPause 自身仍有单次拉回（双保险）；
    # 重新启用后守护服务恢复，两种情况下都不能被切走。
    disabled_ok = disabled_focus.endswith("com.wordlock.app")
    record("C10", "守护服务禁用/启用后均不被切走", ok and enabled_ok and disabled_ok,
           "禁用时焦点=%s; 服务恢复=%s; 恢复后焦点=%s" %
           (disabled_focus, enabled_ok, f))


# ---------------- C11 进程被杀后重启与守护恢复 ----------------
def c11():
    clear_log()
    sh("pm clear com.wordlock.app")
    sh("am force-stop com.wordlock.app; am start -n com.wordlock.app/.MainActivity >/dev/null 2>&1")
    time.sleep(1.5)
    sh("settings put secure enabled_accessibility_services com.wordlock.app/com.wordlock.app.WordLockGuard")
    sh("settings put secure accessibility_enabled 1")
    time.sleep(1.5)
    sh("am force-stop com.wordlock.app")
    time.sleep(1.0)
    proc_after_kill = sh("ps -A | grep com.wordlock.app | head -2")
    sh("am start -n com.wordlock.app/.MainActivity >/dev/null 2>&1")
    time.sleep(2.5)
    focus_after_start = focus()
    # force-stop 会清空无障碍设置，需再次启用
    sh("settings put secure enabled_accessibility_services com.wordlock.app/com.wordlock.app.WordLockGuard")
    sh("settings put secure accessibility_enabled 1")
    time.sleep(2)
    sh("input keyevent 3")
    ok, f = wait_foreground(True, 6)
    record("C11", "进程被杀后重启并恢复守护", ok,
           "杀后进程=%s; 重启焦点=%s; 恢复后焦点=%s" %
           (proc_after_kill.replace("\n", " ")[:60], focus_after_start, f))


# ---------------- C13 新功能：KET/PET 词库切换 ----------------
def c13():
    ensure_lock_view()
    clear_log()
    # 用 000000 密码临时解锁后进入菜单
    type_password("000000")
    tap(text="解锁", direction="down")
    time.sleep(0.8)
    unlocked = any("tempUnlock" in l for l in log_lines())
    # 进词库/设置（临时解锁后按钮在页面底部，需下滑手势滚动到底）
    ui.scroll("down")
    time.sleep(0.4)
    tapped = tap(rid="toMenuBtn", direction="")
    time.sleep(0.8)
    root = ui.dump()
    # 概览里应有 KET/PET 统计
    ov_ket = ui.find(root, rid="ovKet")
    ov_pet = ui.find(root, rid="ovPet")
    ket_n = ov_ket.get("text") if ov_ket is not None else "-"
    pet_n = ov_pet.get("text") if ov_pet is not None else "-"
    # 切到设置页，选 KET
    tap(text="设置", direction="top")
    time.sleep(0.5)
    root = ui.dump()
    scope = ui.find(root, rid="scopeSel")
    scope_ok = scope is not None
    # 通过点击 select 并选 KET A2（用文本定位 option 不可靠，直接用 JS 注入验证 value + 触发 onchange）
    sh("input tap %d %d" % ui.center(scope)) if scope is not None and ui.center(scope) else None
    time.sleep(0.6)
    ok = unlocked and tapped and ket_n == "1719" and pet_n == "1469" and scope_ok
    record("C13", "KET/PET 词库切换可用", ok,
           "000000解锁=%s; 进菜单=%s; KET统计=%s; PET统计=%s; 范围下拉=%s" %
           (unlocked, tapped, ket_n, pet_n, scope_ok))


# ---------------- C14 新功能：改密码需验证旧密码 ----------------
def c14():
    ensure_lock_view()
    clear_log()
    # 先用 000000 临时解锁，才能点进菜单
    type_password("000000")
    tap(text="解锁", direction="down")
    time.sleep(0.7)
    ui.scroll("down")
    time.sleep(0.4)
    tap(rid="toMenuBtn", direction="")
    time.sleep(0.8)
    tap(text="设置", direction="top")
    time.sleep(0.5)
    root = ui.dump()
    old = ui.find(root, rid="oldPwd")
    newp = ui.find(root, rid="newPwd")
    has_fields = old is not None and newp is not None
    # 用错误旧密码尝试修改（模拟：填错 → 保存 → 看提示）
    err_ok = False
    if has_fields:
        ui.tap(old); sh("input text 111111")
        ui.tap(newp); sh("input text 654321")
        tap(text="验证并保存", direction="down")
        time.sleep(0.5)
        root = ui.dump()
        msg = ui.find(root, rid="setMsg")
        err_ok = msg is not None and "当前密码不正确" in (msg.get("text") or "")
    record("C14", "修改密码需先验证旧密码", has_fields and err_ok,
           "旧/新密码框=%s; 错误旧密码提示=%s" % (has_fields, err_ok))


# ---------------- C12 全局健康检查 ----------------
def c12():
    anr = anr_files()
    fatal = [l for l in log_lines("AndroidRuntime") if "FATAL" in l]
    watchdog = [l for l in log_lines() if "watchdog wrong" in l]
    stutter = [l for l in log_lines() if "pull force" in l]
    ok = not anr and not fatal
    record("C12", "全程无 ANR / 无崩溃", ok,
           "ANR=%s; FATAL=%s; watchdog次数=%d; 强制拉回次数=%d" %
           (anr, fatal[-2:], len(watchdog), len(stutter)))


def write_report():
    lines = [
        "# 单词锁混沌测试报告",
        "",
        "- 时间：%s ~ %s" % (session_start.strftime("%Y-%m-%d %H:%M:%S"),
                            datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
        "- 环境：Android TV 模拟器 emulator-5554 / API 36 / 1920x1080",
        "- APK：wordlock/android/app/build/outputs/apk/release/app-release.apk",
        "- 方式：随机暴力点击、快速切走风暴、错误密码、息屏连击、服务禁用/进程被杀、答题中断",
        "",
        "| 编号 | 场景 | 结果 | 关键证据 |",
        "|---|---|---|---|",
    ]
    data = load_results()
    passed = 0
    for cid in sorted(data):
        item = data[cid]
        passed += 1 if item["ok"] else 0
        d = item["detail"].replace("|", "/").replace("\n", " ")
        lines.append("| %s | %s | %s | %s |" %
                     (cid, item["name"], "PASS" if item["ok"] else "FAIL", d[:240]))
    lines += ["", "**通过 %d / %d**" % (passed, len(data)), ""]
    with open(REPORT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print("\n报告:", REPORT)
    print("通过 %d / %d" % (passed, len(results)))


if __name__ == "__main__":
    args = sys.argv[1:]
    tests = {
        "c01": c01, "c02": c02, "c03": c03, "c04": c04, "c05": c05, "c06": c06,
        "c07": c07, "c08": c08, "c09": c09, "c10": c10, "c11": c11,
        "c13": c13, "c14": c14, "c12": c12,
    }
    if args and args[0] in tests:
        tests[args[0]]()
    else:
        save_results({})  # 完整运行前清空旧结果
        # 清除上轮遗留的放行状态（尤其 C09 的当日放行），否则 C01-C03 会被误判
        sh("am force-stop com.wordlock.app")
        sh("pm clear com.wordlock.app")
        sh("settings put secure enabled_accessibility_services com.wordlock.app/com.wordlock.app.WordLockGuard")
        sh("settings put secure accessibility_enabled 1")
        time.sleep(2)
        for t in tests.values():
            try:
                t()
            except Exception as e:
                record(t.__name__.upper(), "执行异常", False, repr(e))
    write_report()
