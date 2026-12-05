# HarmonyOS 适配验证报告

- 日期：2026-12-05
- 分支：`harmonyos`
- 目标版本：HarmonyOS 4.3.0.260（4.x 分支）
- APK：`android/app/build/outputs/apk/release/app-release.apk`（versionName `1.1-harmonyos`）

## 适配范围

HarmonyOS 4.x 内置 Android 兼容层，可安装运行本项目的 APK；HarmonyOS NEXT（5.x）已移除 AOSP，不支持 APK，需另做原生 HAP 版本，本分支不覆盖。

华为启动管理框架对无障碍服务、自启动、后台弹出界面三项能力单独治理，无法由应用自行授予，因此首次启动需引导用户手动开启。官方 DevEco Studio 模拟器只支持 HAP、明确不支持 APK，无法用于本 APK 的混沌测试；本次用 Android TV 模拟器（API 36，1920×1080）配合 `debug.wordlock.force_harmony=1` 系统属性模拟鸿蒙环境验证适配逻辑。

## 实现改动

- 新增 `HarmonyOSHelper.java`：识别华为/荣耀设备与 HarmonyOS 版本，首次启动弹出权限引导（无障碍、应用启动管理、电池优化、任务加锁、纯净模式），设置页可重新打开。
- `Kiosk` 新增 `guide` 放行模式：跳转系统设置前放行守护 3 分钟，返回应用或离开设置页立即收回，避免设置页被守护拉回导致用户无法操作。
- HarmonyOS 下看门狗间隔由 2.5 秒缩短到 1.5 秒。
- 清单增加 `MY_PACKAGE_REPLACED` 广播与 `REQUEST_IGNORE_BATTERY_OPTIMIZATIONS` 权限。
- 网页设置页新增「HarmonyOS 权限引导」入口，JS Bridge 增加 `harmonyGuidance()`。
- 测试开关：`debug.wordlock.force_harmony=1` 可在 Android 模拟器模拟鸿蒙；`debug.wordlock.harmony_version` 可自定义版本串。

## 适配逻辑验证（模拟 HarmonyOS 4.3.0.260）

| 编号 | 场景 | 结果 |
|---|---|---|
| T01 | 首次启动弹出鸿蒙权限引导 | PASS |
| T02 | 引导包含无障碍/自启动/纯净模式步骤 | PASS |
| T03 | 点击「去开启无障碍」跳转系统设置 | PASS |
| T03b | 离开设置页后守护恢复，回到单词锁 | PASS |
| T04 | 引导只显示一次 | PASS |

截图：`docs/screenshots/07-harmony-guidance.png`

## 回归混沌测试（正常 Android 模式）

在干净状态下对适配版 APK 完整运行 `tools/chaos_test.py`，**14/14 全部通过**，无 ANR、无崩溃：HOME/应用管理器切走拉回、快速切走风暴、monkey 暴力点击、错误密码、临时解锁后不打扰、息屏重锁、答题中断、当日完成放行、服务禁用/恢复、进程被杀重启、KET/PET 切换、旧密码校验均正常。详见 `tools/chaos_report.md`。

测试脚本已加固：完整运行前执行 `pm clear` 并重新开启无障碍服务，避免上轮 C09 的当日放行污染 C01-C03。

## 真机待验证项

HarmonyOS 4.3.0.260 真机仍需人工确认：

1. 无障碍服务开启后是否稳定，锁屏/重启后是否需重新开启。
2. 应用启动管理中关闭自动管理并开启三项权限后，开机自启与亮屏拉回是否生效。
3. 「后台弹出界面」权限在 4.3.0.260 上的实际表现。
4. 纯净模式关闭后 APK 安装的稳定性。
5. HarmonyOS 对后台启动 Activity 的限制是否导致看门狗拉回失败（必要时改用前台服务或系统级 kiosk API）。
