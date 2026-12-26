package com.wordlock.app;

import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.util.Log;

import java.util.Calendar;

/**
 * 统一的"拉回前台"入口。
 * 所有组件（Activity、无障碍服务、亮屏广播）都走这里，
 * 通过冷却时间合并高频请求，避免反复 startActivity 造成系统 ANR。
 *
 * 合法解锁状态用"到期时间"保存，而不是布尔值：
 * - 当日任务完成 → 放行到下一个早上 06:00（午夜 00:00 不立即重新激活）
 * - 密码临时解锁 → 放行到下次息屏为止（12 小时兜底上限，且不晚于下一个 06:00），期间守护完全不干预
 * 到期/息屏后自动恢复守护，且任何 onResume 都不会把解锁状态误清掉。
 */
public final class Kiosk {
    public static final String PREFS = "wordlock_guard";
    private static final String ALLOW_UNTIL = "allow_until";
    private static final String ALLOW_MODE = "allow_mode";
    private static final String MODE_TEMP = "temp";
    private static final long TEMP_MS = 12L * 60L * 60L * 1000L;
    private static final long COOLDOWN_MS = 2500L;

    private static long lastPull = 0L;

    private Kiosk() {}

    private static SharedPreferences prefs(Context c) {
        return c.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    /** 当前是否处于合法解锁、守护应放行 */
    public static boolean isAllowed(Context c) {
        try {
            long until = prefs(c).getLong(ALLOW_UNTIL, 0L);
            return until > System.currentTimeMillis();
        } catch (Exception e) {
            return false;
        }
    }

    /** 下一个早上 06:00:00.000（每日重新激活的时刻） */
    private static long next6Am() {
        Calendar cal = Calendar.getInstance();
        cal.set(Calendar.HOUR_OF_DAY, 6);
        cal.set(Calendar.MINUTE, 0);
        cal.set(Calendar.SECOND, 0);
        cal.set(Calendar.MILLISECOND, 0);
        long t = cal.getTimeInMillis();
        if (t <= System.currentTimeMillis()) cal.add(Calendar.DAY_OF_YEAR, 1);
        return cal.getTimeInMillis();
    }

    /** 当日任务完成：放行到下一个早上 06:00，午夜 00:00 不重新激活 */
    public static void allowForToday(Context c) {
        long until = next6Am();
        prefs(c).edit()
                .putLong(ALLOW_UNTIL, until)
                .putString(ALLOW_MODE, "day")
                .apply();
        Log.d("WordLock", "allowForToday until=" + until);
    }

    /** 密码临时解锁：短时间放行，息屏即失效；兜底不晚于下一个 06:00 */
    public static void allowTemporarily(Context c) {
        long until = System.currentTimeMillis() + TEMP_MS;
        long cap = next6Am();
        if (until > cap) until = cap;
        prefs(c).edit()
                .putLong(ALLOW_UNTIL, until)
                .putString(ALLOW_MODE, MODE_TEMP)
                .apply();
        Log.d("WordLock", "allowTemporarily until=" + until);
    }

    /** 息屏时只清除临时解锁；当日任务完成的放行保持 */
    public static void clearTempOnScreenOff(Context c) {
        String mode = prefs(c).getString(ALLOW_MODE, "");
        if (MODE_TEMP.equals(mode)) {
            prefs(c).edit().putLong(ALLOW_UNTIL, 0L).remove(ALLOW_MODE).apply();
            Log.d("WordLock", "clear temp unlock on screen off");
        }
    }

    /** 把单词锁拉回前台；force=true 时忽略冷却（亮屏、开机等场景） */
    public static void pull(Context c, boolean force) {
        if (isAllowed(c)) { Log.d("WordLock", "pull skipped: allowed"); return; }
        Log.d("WordLock", "pull force=" + force);
        long now = System.currentTimeMillis();
        if (!force && now - lastPull < COOLDOWN_MS) { Log.d("WordLock", "pull skipped: cooldown"); return; }
        lastPull = now;
        try {
            Intent i = new Intent(c, MainActivity.class);
            i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK
                    | Intent.FLAG_ACTIVITY_SINGLE_TOP
                    | Intent.FLAG_ACTIVITY_REORDER_TO_FRONT
                    | Intent.FLAG_ACTIVITY_NO_ANIMATION);
            c.startActivity(i);
        } catch (Exception ignored) {}
    }
}
