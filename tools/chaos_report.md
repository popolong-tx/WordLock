# 单词锁混沌测试报告

- 时间：2026-12-05 22:05:19 ~ 2026-12-05 22:13:18
- 环境：Android TV 模拟器 emulator-5554 / API 36 / 1920x1080
- APK：wordlock/android/app/build/outputs/apk/release/app-release.apk
- 方式：随机暴力点击、快速切走风暴、错误密码、息屏连击、服务禁用/进程被杀、答题中断

| 编号 | 场景 | 结果 | 关键证据 |
|---|---|---|---|
| C01 | 未解锁 HOME 切走被拉回 | PASS | 立即=com.google.android.tvlauncher 最终=com.wordlock.app; 日志: 12-05 22:05:22.686 22386 22386 D WordLock: pull force=false / 12-05 22:05:22.879 22386 22386 D WordLock: pull force=false / 12-05 22:05:22.879 22386 22386 D WordLock: pull skipped: c |
| C02 | 未解锁 应用管理器/设置切走被拉回 | PASS | 立即=com.android.tv.settings 最终=com.wordlock.app |
| C03 | 快速切走风暴后仍回前台且无 ANR/崩溃 | PASS | 最终=com.wordlock.app; 新增ANR=[]; 崩溃=[] |
| C04 | monkey 250 次暴力点击后应用存活且锁定 | PASS | 最终=com.wordlock.app; 进程=u0_a95       22386   464   33688324 220000 0                   0 S com.wordlock.app; ANR=[] |
| C05 | 连续错误密码不放行 | PASS | 放行日志=[]; 桌面按钮=False; 焦点=com.wordlock.app |
| C06 | 密码解锁后反复切走不被拉回 | PASS | 解锁日志=True; 最终=com.android.tv.settings; 放行日志=1 |
| C07 | 临时解锁息屏连击后重新上锁 | PASS | 焦点=com.wordlock.app; 清除临时=True; 密码框=True; 桌面按钮=False; ANR=[] |
| C08 | 答题中途切走后进度保持 | PASS | 切走前=今日已完成 1 / 10 词 · 队列剩余 19 词; 拉回后=1 / 10 词; 焦点=com.wordlock.app |
| C09 | 当日完成后切走/息屏均不打扰 | PASS | 进度=今日已完成 10 / 10 词 · 队列剩余 11 词; 桌面按钮=True; 点击=True; day日志=True; 最终=com.google.android.tvlauncher; 拉回动作=[] |
| C10 | 守护服务禁用/启用后均不被切走 | PASS | 禁用时焦点=com.wordlock.app; 服务恢复=True; 恢复后焦点=com.wordlock.app |
| C11 | 进程被杀后重启并恢复守护 | PASS | 杀后进程=; 重启焦点=com.wordlock.app; 恢复后焦点=com.wordlock.app |
| C12 | 全程无 ANR / 无崩溃 | PASS | ANR=[]; FATAL=[]; watchdog次数=0; 强制拉回次数=0 |
| C13 | KET/PET 词库切换可用 | PASS | 000000解锁=True; 进菜单=True; KET统计=1719; PET统计=1469; 范围下拉=True |
| C14 | 修改密码需先验证旧密码 | PASS | 旧/新密码框=True; 错误旧密码提示=True |

**通过 14 / 14**
