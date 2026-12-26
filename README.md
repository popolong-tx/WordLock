# 单词锁 · WordLock

面向 Android TV / 闺蜜机的「先背单词，再解锁使用」应用。基于费曼学习法与艾宾浩斯记忆曲线，未完成当天目标时拦截 HOME、应用管理器等切走操作；家长可用密码临时解锁，完成当天任务则可放行到次日早上 06:00。

程序主体是单文件 HTML（`index.html`），原生层是最小 Android WebView 壳，负责开机自启、亮屏恢复与 kiosk 守护。题库模式参考 [StudyOnTV](https://github.com/chadyi/StudyOnTV)。

## 界面与使用流程

### 1. 开机锁定页

启动后默认停留在锁定页，显示今日目标进度；可点「开始今日学习」，家长也可输入密码临时解锁。密码输入框以 `*` 掩码显示，初始密码 `000000`。

![锁定页：今日需完成 10 词，家长临时解锁入口](docs/screenshots/01-lock.png)

### 2. 费曼三步学习

每个词依次经过三步，卡片上同时展示美/英音标、词库标签和例句。

**① 主动回忆**：只看单词和音标，自己先说出中文意思，再点「我记起来了，看答案」。

![主动回忆：balance 单词卡与音标](docs/screenshots/02-recall.png)

**② 对照自评**：揭示中文释义与例句，自行判断记得对不对。

![对照自评：显示 balance 释义与例句](docs/screenshots/03-reveal.png)

**③ 选择题巩固**：四选一，答错会高亮正确答案并加入重练，进度不跳过。

![选择题巩固：balance 四选一](docs/screenshots/04-quiz.png)

### 3. 五维多轮闯关

自评之后进入闯关页，顶部五个标签依次点亮：含义 → 拼写 → 发音 → 词组 → 例句。

- **含义**：给出英文选中文，干扰项取释义相近的词。
- **拼写**：给出中文和音标选正确拼写，干扰项是编辑距离 1–2 的形近词。
- **发音**：给出单词选音标，可点 🔊 朗读（设备支持 TTS 时），干扰项取音素重合度高的词。
- **词组**：例句挖空补全，干扰项取形近/近义词的对应形式。
- **例句**：给出英文例句选中文翻译，干扰项取近义词的例句。

答错会立刻显示正确答案，并**自动换一组干扰项重练一次**；两次都没过则记入本次重练队列，在完成页点「重练未掌握词」再巩固。只有五维全部通过，这个词才算真正掌握并进入正常间隔重复；否则间隔归零、优先重练。无音标或无例句的词自动降级为可用维度。

### 4. 达标解锁

完成当天 10 词后显示达成页，点「解锁并进入桌面」即可合法离开，放行至次日早上 06:00；也可以重练未掌握词或继续加练。

![今日目标达成：10/10 词，解锁并进入桌面](docs/screenshots/05-done.png)

家长临时解锁时，密码以圆点掩码显示；这种解锁只到下次息屏，再亮屏需要重新输入。

![家长临时解锁：密码掩码与解锁按钮](docs/screenshots/06-password.png)

## 功能

| 功能 | 说明 |
|---|---|
| 每日目标 | 默认 10 词；达标后可点「解锁并进入桌面」，放行至次日早上 06:00，息屏重开不再要求重做 |
| 费曼三步 | 主动回忆 → 对照自评 → 五维闯关；卡片、选项与答后反馈都带音标和例句 |
| 五维闯关 | 每个词依次检验含义、拼写、发音、词组、例句；干扰项按英文形近（编辑距离）、音近（音素重合）生成，排除中文近义词同屏，靠英语词形与发音辨析而非中文翻译猜测。答错展示正确答案并自动换一组干扰项重练一次，仍未过关则加入本次重练队列，五维全过才延长复习间隔 |
| 记忆曲线 | 完全对 1→2→4→7→15→30 天；基本对短间隔；答错归零重练；到期词优先 |
| 词库 | 10137 词：手写笔记 143 + KET A2 1719 + PET B1 1467 + FCE B2 2398（剑桥 EVP 标准词库）+ 初中 217 + 高中 689 + TOEFL 3504（独立分类）；音标覆盖 8646 词，例句覆盖 9991 词 |
| 词库升级 | 内置词库带版本号，更新后自动替换本地词库并按词形迁移学习进度，密码/设置/日志/自导入词均保留 |
| 词库筛选 | 设置页可切换「全部 / 我的笔记 / 初中 / 高中 / FCE B2 / TOEFL / KET A2 / PET B1」 |
| 词库导入 | 支持本程序 JSON 与 StudyOnTV 题库 JSON，自动去重，保留 `phonetic`、`examples` 字段 |
| 学习统计 | 总词数 / 笔记 / KET / PET / 初中 / 高中 / FCE / TOEFL / 今日待复习；进度保存在 localStorage，跨重启不丢 |
| 密码锁 | 初始密码 `000000`，以 `*` 掩码输入；设置页须先验证旧密码才能修改，新密码为空、两次不一致或与旧密码相同均拒绝 |
| 临时解锁 | 密码正确后通知原生守护放行，期间不拉起应用、不打断其他程序；息屏立即失效 |
| 防切走 | 拦截 HOME、最近任务、应用管理器切走与直接启动其他应用；亮屏、开机自动回到前台并重新上锁 |
| 解锁后不打扰 | 当日完成放行到次日早上 06:00（00:00–05:59 归属前一天）；密码解锁放行到下次息屏（12 小时兜底，且不晚于下一个 06:00），两种放行期间守护都不干扰当前应用 |

> 注意：本程序不设常亮，屏幕按系统超时熄灭。合法放行期间不会强制拉回，其他时间切走会被拉回锁定页。

## 目录结构

```
wordlock/
├── index.html                 主程序（10137 词已内嵌，单文件可运行）
├── docs/screenshots/          使用截图
├── data/
│   ├── mywords.json           手写笔记词条
│   ├── fce.json               Oxford 3000 B2 / FCE 词库
│   ├── raw/                   上游词表原始数据（KET/PET/初中/高中）
│   ├── full-bank.json         合并去重后的统一词库（含音标例句）
│   └── studyontv-bank.json    StudyOnTV 兼容题库
├── tools/
│   ├── download_banks.py      下载开源词库
│   ├── download_ketpet.py     下载 KET/PET 词表
│   ├── download_toefl.py      下载 TOEFL 词表（独立 TOEFL 分类）
│   ├── check_banks.py         核查词库去重与释义覆盖
│   ├── make_full_bank.py      合并六类词库并补音标例句
│   ├── test_migration.js      词库版本迁移测试
│   ├── parse_words.py         从手写笔记转写稿解析词条
│   ├── make_fce.py            生成 FCE 词库
│   ├── build.py               内嵌词库 + 生成 StudyOnTV 题库
│   ├── simulate.js            逻辑模拟测试
│   ├── browser_test.js        浏览器交互测试
│   ├── chaos_test.py          模拟器混沌测试
│   └── chaos_report.md        混沌测试报告
└── android/                   Android WebView 工程（Java + assets）
```

`index.html` 与 `android/app/src/main/assets/index.html` 内容保持一致。浏览器本地打开 `file://` 页面可能空白，建议用本地 HTTP 服务：`python -m http.server 8899`。

## 构建与安装

需要 Android SDK（compileSdk 37）与 JDK 11+：

```bash
cd android
./gradlew assembleRelease
```

正式签名材料 `.signing/` 未随仓库发布。若本地放置 `.signing/standalone.p12` 与 `.signing/signing.properties`，构建脚本使用正式签名；否则 release 回退到 Android debug 签名。已签名成品见 [v1.0.0 Release](https://github.com/popolong-tx/WordLock/releases/tag/v1.0.0)。

原生层需要无障碍服务与使用情况访问权限来实现防切走与状态恢复，所有学习数据只存在设备本地。

## HarmonyOS 适配（harmonyos 分支）

支持 HarmonyOS 4.x（含 4.3.0.260）通过系统自带的 Android 兼容层运行本 APK。首次启动会弹出权限引导，需手动完成以下设置，否则守护无法阻止切走：

1. 设置 → 辅助功能 → 无障碍 → 已安装服务 → 单词锁 → 开启服务。
2. 手机管家 → 应用启动管理 → 单词锁 → 关闭「自动管理」，打开「允许自启动 / 关联启动 / 后台活动」。
3. 设置 → 应用 → 应用管理 → 单词锁 → 电池 → 关闭电池优化。
4. 最近任务中把单词锁卡片加锁，防止清后台时被杀掉。
5. 若安装被拦截，关闭「纯净模式」并允许安装未知来源应用。

适配实现包括：系统识别与首次引导；跳转系统设置前临时放行守护 3 分钟、返回应用或离开设置页立即恢复，避免设置页被拉回导致用户无法操作；HarmonyOS 下看门狗间隔由 2.5 秒缩短到 1.5 秒；增加 `MY_PACKAGE_REPLACED` 广播以覆盖应用更新后的自启。

> HarmonyOS NEXT（5.x）已移除 AOSP，不支持 APK，需另做原生 HAP 版本。本分支不对 NEXT 生效。

![HarmonyOS 权限引导](docs/screenshots/07-harmony-guidance.png)

调试时可在 Android 模拟器上执行 `adb shell setprop debug.wordlock.force_harmony 1` 模拟鸿蒙环境，验证引导流程；设置 `debug.wordlock.harmony_version` 可自定义显示的版本串。适配验证结果见 `tools/harmony_adaptation_report.md`。

## 测试

- 逻辑模拟 51 项、浏览器交互 48 项，全部通过（含五维出题、干扰项迷惑性与答错重练）。
- 2026-12-02 在 Android TV 模拟器（API 36，1920×1080）完成 14 项混沌测试：HOME / 应用管理器切走、monkey 暴力点击、错误与正确密码、息屏连击、答题中断、当日完成不打扰、服务与进程恢复、KET/PET 切换、旧密码校验，全部通过，无 ANR 与崩溃。详见 `tools/chaos_report.md`。

## 词库来源

- 手写笔记：用户提供的 13 张照片转写。
- FCE B2：[剑桥 English Vocabulary Profile (EVP) B2 级](https://www.englishprofile.org/wordlists) 标准词表，经 [shelfom/cambridge-fce-flashcards](https://github.com/shelfom/cambridge-fce-flashcards) 整理为 2432 个 FCE 专属词（剔除 KET/PET 已覆盖词），全部带中文释义、英文释义、例句、主题分类，含 789 个短语动词/习语/固定搭配。合并去重后 2398 词。剑桥官方不发布 FCE 词表，EVP B2 是目前最权威的 FCE 词汇分级依据。
- TOEFL：[wutao667/english-vocab-lists](https://github.com/wutao667/english-vocab-lists) 的 TOEFL B2-C1 词表（5072 词，含音标与例句），作为**独立词库分类**，合并去重后 3504 词。
- KET/PET：[wutao667/english-vocab-lists](https://github.com/wutao667/english-vocab-lists) 的剑桥 A2 Key / B1 Preliminary 2025 版词表。
- 初中/高中：[KyleBing/english-vocabulary](https://github.com/KyleBing/english-vocabulary) 的带例句词表。
- StudyOnTV：仅参考「先学再解锁」模式与题库格式，未复制其源码。

KET/PET/FCE 与初高中词库来自第三方词表，**仅限个人家庭学习使用，勿商用**。其中 TOEFL 词表原始出处与授权状况不明（见来源仓库 README），如需商用请替换该部分数据。

## 后续加词流程

1. 将新单词照片转写为词条。
2. 追加到 `data/mywords.json`。
3. 依次运行 `python tools/make_full_bank.py`、`python tools/build.py` 重新合并并内嵌词库。
4. 也可在应用「词库/设置 → 导入新词」粘贴 JSON 即时生效。

## 许可

本项目代码采用 [MIT License](LICENSE)，可自由使用、修改与分发。

词库数据为例外：`data/` 下的 KET/PET 与初高中词条来自第三方开源词表，其使用须遵守各自来源的条款（见上文「词库来源」），仅限个人家庭学习使用，勿商用。截图与文档同样按 MIT 许可提供。
