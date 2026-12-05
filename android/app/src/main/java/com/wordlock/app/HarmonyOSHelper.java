package com.wordlock.app;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.DialogInterface;
import android.content.Intent;
import android.content.SharedPreferences;
import android.net.Uri;
import android.os.Build;
import android.os.PowerManager;
import android.provider.Settings;
import android.text.TextUtils;
import android.util.Log;

import java.io.BufferedReader;
import java.io.InputStreamReader;

/**
 * HarmonyOS 4.x 兼容适配。
 *
 * HarmonyOS 4.x（含 4.3.0.260）仍可安装并运行 Android APK，但华为启动管理框架
 * 会额外治理三项能力：无障碍服务、自启动/关联启动/后台活动、后台弹出界面。
 * 这些无法由应用自行授予，必须在首次启动时引导用户手动开启，否则守护拉回会失效。
 *
 * HarmonyOS NEXT（5.x）不再兼容 APK，需另做 HAP 原生版本，本类只识别并提示。
 */
public final class HarmonyOSHelper {
    private static final String TAG = "WordLock";
    private static final String PREFS = "wordlock_harmony";
    private static final String KEY_GUIDED = "guided_v1";

    private static Boolean cachedHarmony = null;
    private static String cachedVersion = null;

    private HarmonyOSHelper() {}

    /** 是否为华为/荣耀的 HarmonyOS 或 EMUI 系统 */
    public static boolean isHarmonyOS() {
        if (cachedHarmony != null) return cachedHarmony;
        // 测试开关：在 Android 模拟器上设置 debug.wordlock.force_harmony=1 可模拟鸿蒙环境
        try {
            if ("1".equals(sysProp("debug.wordlock.force_harmony", ""))) {
                cachedHarmony = true;
                return true;
            }
        } catch (Exception ignored) {}
        try {
            boolean vendor = false;
            String manufacturer = Build.MANUFACTURER == null ? "" : Build.MANUFACTURER.toLowerCase();
            String brand = Build.BRAND == null ? "" : Build.BRAND.toLowerCase();
            if (manufacturer.contains("huawei") || manufacturer.contains("honor")
                    || brand.contains("huawei") || brand.contains("honor")) {
                vendor = true;
            }
            String emui = sysProp("ro.build.version.emui", "");
            String harmony = sysProp("hw_sc.build.platform.version", "");
            String apiVersion = sysProp("hw_sc.build.os.apiversion", "");
            cachedHarmony = vendor || !TextUtils.isEmpty(emui)
                    || !TextUtils.isEmpty(harmony) || !TextUtils.isEmpty(apiVersion);
        } catch (Exception e) {
            cachedHarmony = false;
        }
        return cachedHarmony;
    }

    /** 读取系统属性，HarmonyOS 4.x 上可拿到 4.3.0.260 这类版本串 */
    public static String version() {
        if (cachedVersion != null) return cachedVersion;
        String v = sysProp("hw_sc.build.platform.version", "");
        if (TextUtils.isEmpty(v)) v = sysProp("ro.build.version.emui", "");
        if (TextUtils.isEmpty(v)) v = sysProp("hw_sc.build.os.apiversion", "");
        if (TextUtils.isEmpty(v) && "1".equals(sysProp("debug.wordlock.force_harmony", ""))) {
            v = sysProp("debug.wordlock.harmony_version", "HarmonyOS 4.3.0.260 (模拟)");
        }
        cachedVersion = v;
        return v;
    }

    private static String sysProp(String key, String def) {
        try {
            Process p = Runtime.getRuntime().exec(new String[]{"getprop", key});
            BufferedReader reader = new BufferedReader(new InputStreamReader(p.getInputStream()));
            String line = reader.readLine();
            reader.close();
            p.destroy();
            return TextUtils.isEmpty(line) ? def : line.trim();
        } catch (Exception e) {
            return def;
        }
    }

    public static boolean isGuided(Context c) {
        try {
            return c.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getBoolean(KEY_GUIDED, false);
        } catch (Exception e) {
            return false;
        }
    }

    public static void markGuided(Context c) {
        try {
            c.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit()
                    .putBoolean(KEY_GUIDED, true).apply();
        } catch (Exception ignored) {}
    }

    private static boolean isAccessibilityOn(Context c) {
        try {
            int enabled = Settings.Secure.getInt(c.getContentResolver(),
                    Settings.Secure.ACCESSIBILITY_ENABLED, 0);
            if (enabled == 0) return false;
            String services = Settings.Secure.getString(c.getContentResolver(),
                    Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES);
            if (TextUtils.isEmpty(services)) return false;
            String own = c.getPackageName() + "/" + WordLockGuard.class.getName();
            String shortOwn = c.getPackageName() + "/" + WordLockGuard.class.getSimpleName();
            return services.contains(own) || services.contains(shortOwn);
        } catch (Exception e) {
            return false;
        }
    }

    /**
     * 首次启动时弹出 HarmonyOS 设置引导。只有在系统确认为华为/荣耀且尚未引导过时显示。
     * 引导一次后不再打扰；用户可在应用内「HarmonyOS 设置引导」入口重新打开。
     */
    public static void showGuidanceIfNeeded(final Activity a) {
        if (!isHarmonyOS()) return;
        if (isGuided(a)) {
            if (!isAccessibilityOn(a)) Log.w(TAG, "HarmonyOS accessibility service is off");
            return;
        }
        showGuidance(a);
    }

    public static void showGuidance(final Activity a) {
        if (!isHarmonyOS()) return;
        String v = version();
        String title = TextUtils.isEmpty(v) ? "HarmonyOS 设置引导"
                : (v.toLowerCase().startsWith("harmony")
                    ? v + " 设置引导" : "HarmonyOS " + v + " 设置引导");
        String message = "本机为 HarmonyOS，单词锁可正常运行，但需手动开启以下设置，否则无法防止切走：\n\n"
                + "1. 设置 → 辅助功能 → 无障碍 → 已安装服务 → 单词锁 → 开启服务\n"
                + "2. 手机管家 → 应用启动管理 → 单词锁 → 关闭「自动管理」，打开「允许自启动 / 关联启动 / 后台活动」\n"
                + "3. 设置 → 应用 → 应用管理 → 单词锁 → 电池 → 关闭电池优化（或不优化）\n"
                + "4. 最近任务中把单词锁卡片加锁，防止清后台时被杀掉\n"
                + "5. 若安装时被拦截，请关闭「纯净模式」并允许安装未知来源应用\n\n"
                + "说明：HarmonyOS 4.x 兼容安卓 APK；HarmonyOS NEXT（5.x）不支持 APK，需使用原生 HAP 版本。";

        AlertDialog.Builder b = new AlertDialog.Builder(a);
        b.setTitle(title)
                .setMessage(message)
                .setPositiveButton("去开启无障碍", new DialogInterface.OnClickListener() {
                    @Override public void onClick(DialogInterface d, int which) {
                        markGuided(a);
                        Kiosk.allowForGuide(a);
                        try {
                            Intent i = new Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS);
                            a.startActivity(i);
                        } catch (Exception e) {
                            Log.w(TAG, "cannot open accessibility settings", e);
                        }
                    }
                })
                .setNeutralButton("打开应用详情", new DialogInterface.OnClickListener() {
                    @Override public void onClick(DialogInterface d, int which) {
                        markGuided(a);
                        Kiosk.allowForGuide(a);
                        try {
                            Intent i = new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS);
                            i.setData(Uri.parse("package:" + a.getPackageName()));
                            a.startActivity(i);
                        } catch (Exception e) {
                            Log.w(TAG, "cannot open app details", e);
                        }
                    }
                })
                .setNegativeButton("稍后", new DialogInterface.OnClickListener() {
                    @Override public void onClick(DialogInterface d, int which) { markGuided(a); }
                });
        try { b.show(); } catch (Exception e) { Log.w(TAG, "cannot show guidance", e); }
    }

    /** 供网页调用：重新打开 HarmonyOS 设置引导 */
    public static void showGuidanceFromWeb(final Activity a) {
        a.runOnUiThread(new Runnable() {
            @Override public void run() { showGuidance(a); }
        });
    }

    /** 电池优化白名单跳转（部分 HarmonyOS 4.x 机型有效） */
    public static void requestIgnoreBatteryOptimization(Activity a) {
        try {
            PowerManager pm = (PowerManager) a.getSystemService(Context.POWER_SERVICE);
            if (pm != null && Build.VERSION.SDK_INT >= Build.VERSION_CODES.M
                    && !pm.isIgnoringBatteryOptimizations(a.getPackageName())) {
                Intent i = new Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS);
                i.setData(Uri.parse("package:" + a.getPackageName()));
                a.startActivity(i);
            }
        } catch (Exception e) {
            Log.w(TAG, "cannot request battery optimization", e);
        }
    }
}
