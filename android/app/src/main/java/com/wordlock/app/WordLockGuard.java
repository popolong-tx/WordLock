package com.wordlock.app;

import android.accessibilityservice.AccessibilityService;
import android.app.usage.UsageStats;
import android.app.usage.UsageStatsManager;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.os.Handler;
import android.os.Looper;
import android.view.accessibility.AccessibilityEvent;
import android.util.Log;

import java.util.List;

/**
 * 常驻守护服务：
 * 1) 监听窗口切换，发现切到别的 App 就拉回（唯一出口是网页 goHome() 合法解锁）；
 * 2) 动态监听亮屏/解锁广播，息屏再亮屏自动回前台并重新上锁；
 * 3) 低频看门狗（2.5 秒）用 UsageStats 复核前台应用，防止漏掉切换事件。
 * 所有拉回都经过 Kiosk 的冷却合并，避免高频 startActivity 造成 ANR。
 */
public class WordLockGuard extends AccessibilityService {
    private static final long WATCH_MS = 2500L;
    // HarmonyOS 4.x 的后台启动限制更严，看门狗间隔缩短以提高拉回成功率
    private static final long WATCH_MS_HARMONY = 1500L;

    private long watchInterval() {
        return HarmonyOSHelper.isHarmonyOS() ? WATCH_MS_HARMONY : WATCH_MS;
    }

    private final Handler handler = new Handler(Looper.getMainLooper());
    private boolean screenOff = false;
    private boolean receiverRegistered = false;

    private final BroadcastReceiver screenReceiver = new BroadcastReceiver() {
        @Override
        public void onReceive(Context c, Intent intent) {
            String a = intent == null ? null : intent.getAction();
            if (Intent.ACTION_SCREEN_OFF.equals(a)) {
                screenOff = true;
                // 守护服务收到息屏也要清掉密码临时解锁，确保亮屏后重新上锁
                Kiosk.clearTempOnScreenOff(c);
                Log.d("WordLock", "guard SCREEN_OFF");
            } else if (Intent.ACTION_SCREEN_ON.equals(a)
                    || Intent.ACTION_USER_PRESENT.equals(a)) {
                screenOff = false;
                Log.d("WordLock", "guard SCREEN_ON");
                if (!Kiosk.isAllowed(c)) {
                    // 亮屏时系统可能停在上次的最近任务面板，先回桌面再拉回本应用
                    try { performGlobalAction(AccessibilityService.GLOBAL_ACTION_HOME); }
                    catch (Exception ignored) {}
                    handler.postDelayed(new Runnable() {
                        @Override public void run() { Kiosk.pull(c, true); }
                    }, 450);
                }
            }
        }
    };

    private final Runnable watchdog = new Runnable() {
        @Override
        public void run() {
            try {
                boolean allowed = Kiosk.isAllowed(WordLockGuard.this);
                String top = topPackage();
                // 设置引导放行期间，用户若已离开设置页/本应用（例如回到桌面），
                // 立即收回放行并拉回，避免 kiosk 长时间失效
                if (allowed && Kiosk.isGuideMode(WordLockGuard.this)
                        && top != null && !isSettings(top)
                        && !isAuxiliary(top) && !top.equals(getPackageName())) {
                    Kiosk.clearGuideAllowance(WordLockGuard.this);
                    allowed = false;
                    Log.d("WordLock", "guide left settings, restore guard top=" + top);
                }
                if (!screenOff && !allowed) {
                    boolean wrong;
                    if (top == null) {
                        // 没有 UsageStats 权限时，退化为 Activity 前台标志
                        wrong = !MainActivity.resumed;
                    } else {
                        wrong = !top.equals(getPackageName()) && !isAuxiliary(top);
                    }
                    if (wrong) {
                        Log.d("WordLock", "watchdog wrong top=" + top);
                        Kiosk.pull(WordLockGuard.this, false);
                    }
                }
            } catch (Exception ignored) {}
            handler.postDelayed(this, watchInterval());
        }
    };

    /** 系统设置页（引导期间允许停留） */
    private static boolean isSettings(String pkg) {
        if (pkg == null) return false;
        String p = pkg.toLowerCase();
        return p.contains("settings") || p.contains("com.android.settings");
    }

    /** 输入法 / 系统 UI 等辅助窗口不算"切走"；桌面(launcher)必须算切走 */
    private static boolean isAuxiliary(String pkg) {
        if (pkg == null || pkg.isEmpty()) return true;
        String p = pkg.toLowerCase();
        return p.contains("inputmethod") || p.contains("ime")
                || p.contains("keyboard") || p.contains("sogou")
                || p.contains("systemui") || p.contains("wallpaper");
    }

    private String topPackage() {
        try {
            UsageStatsManager usm =
                    (UsageStatsManager) getSystemService(Context.USAGE_STATS_SERVICE);
            if (usm == null) return null;
            long now = System.currentTimeMillis();
            List<UsageStats> list = usm.queryUsageStats(
                    UsageStatsManager.INTERVAL_BEST, now - 15000L, now);
            if (list == null || list.isEmpty()) return null;
            UsageStats best = null;
            for (UsageStats u : list) {
                if (best == null || u.getLastTimeUsed() > best.getLastTimeUsed()) best = u;
            }
            return best == null ? null : best.getPackageName();
        } catch (Exception e) {
            return null;
        }
    }

    @Override
    public void onAccessibilityEvent(AccessibilityEvent event) {
        if (event == null || event.getEventType() != AccessibilityEvent.TYPE_WINDOW_STATE_CHANGED) return;
        String pkg = event.getPackageName() == null ? "" : event.getPackageName().toString();
        if (pkg.equals(getPackageName()) || isAuxiliary(pkg)) return;
        if (screenOff || Kiosk.isAllowed(this)) return;
        Kiosk.pull(this, false);
    }

    @Override
    public void onServiceConnected() {
        super.onServiceConnected();
        if (!receiverRegistered) {
            IntentFilter f = new IntentFilter();
            f.addAction(Intent.ACTION_SCREEN_OFF);
            f.addAction(Intent.ACTION_SCREEN_ON);
            f.addAction(Intent.ACTION_USER_PRESENT);
            try {
                registerReceiver(screenReceiver, f);
                receiverRegistered = true;
            } catch (Exception ignored) {}
        }
        handler.removeCallbacks(watchdog);
        handler.post(watchdog);
    }

    @Override
    public void onDestroy() {
        handler.removeCallbacks(watchdog);
        if (receiverRegistered) {
            try { unregisterReceiver(screenReceiver); } catch (Exception ignored) {}
            receiverRegistered = false;
        }
        super.onDestroy();
    }

    @Override public void onInterrupt() {}
}
