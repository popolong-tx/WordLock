package com.wordlock.app;

import android.app.Activity;
import android.app.ActivityManager;
import android.app.admin.DevicePolicyManager;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.os.Bundle;
import android.view.KeyEvent;
import android.view.View;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.util.Log;

public class MainActivity extends Activity {
    /** 供守护服务判断本 Activity 是否处于前台（无 UsageStats 权限时的降级方案） */
    public static volatile boolean resumed = false;

    private WebView web;
    private DevicePolicyManager dpm;
    private boolean screenReceiverRegistered = false;
    private boolean screenOff = false;
    private boolean screenWasOff = false;
    private boolean allowLeave = false;   // 只有网页调用 goHome() 才允许真正离开
    private boolean kioskActive = false;

    private final BroadcastReceiver screenReceiver = new BroadcastReceiver() {
        @Override
        public void onReceive(Context context, Intent intent) {
            String action = intent.getAction();
            if (web == null || action == null) return;
            if (Intent.ACTION_SCREEN_OFF.equals(action)) {
                screenOff = true;
                screenWasOff = true;
                // 密码临时解锁息屏即失效；当日任务完成的放行继续保留
                Kiosk.clearTempOnScreenOff(MainActivity.this);
                Log.d("WordLock", "SCREEN_OFF -> relock");
                web.post(new Runnable() {
                    @Override public void run() {
                        web.evaluateJavascript("if(typeof onScreenOff==='function'){onScreenOff();}", null);
                    }
                });
            } else if (Intent.ACTION_SCREEN_ON.equals(action)) {
                screenOff = false;
                screenWasOff = false;
                Log.d("WordLock", "SCREEN_ON -> relock + foreground");
                if (!allowLeave) {
                    // 直接重载页面，确保回到锁屏页并清掉临时解锁（不依赖 JS 回调时机）
                    web.reload();
                }
                Kiosk.pull(MainActivity.this, true);
            }
        }
    };

    /** 网页调用：完成目标或临时解锁后退出到桌面（唯一合法离开通道） */
    public class JsBridge {
        @JavascriptInterface
        public void goHome(String mode) {
            runOnUiThread(new Runnable() {
                @Override public void run() {
                    allowLeave = true;
                    Log.d("WordLock", "goHome() mode=" + mode);
                    if ("day".equals(mode)) Kiosk.allowForToday(MainActivity.this);
                    else Kiosk.allowTemporarily(MainActivity.this);
                    exitKiosk();
                    Intent home = new Intent(Intent.ACTION_MAIN);
                    home.addCategory(Intent.CATEGORY_HOME);
                    home.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    startActivity(home);
                    finish();
                }
            });
        }

        /** 密码输入正确即通知守护放行，避免解锁后仍反复拉起应用、打断当前使用 */
        @JavascriptInterface
        public void tempUnlock() {
            runOnUiThread(new Runnable() {
                @Override public void run() {
                    Log.d("WordLock", "tempUnlock() from password");
                    Kiosk.allowTemporarily(MainActivity.this);
                }
            });
        }

        /** 网页设置页调用：重新打开 HarmonyOS 权限引导 */
        @JavascriptInterface
        public void harmonyGuidance() {
            HarmonyOSHelper.showGuidanceFromWeb(MainActivity.this);
        }
    }

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        dpm = (DevicePolicyManager) getSystemService(Context.DEVICE_POLICY_SERVICE);

        web = new WebView(this);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        s.setAllowFileAccess(true);
        s.setAllowContentAccess(true);
        s.setLoadWithOverviewMode(true);
        s.setUseWideViewPort(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setCacheMode(WebSettings.LOAD_NO_CACHE);

        web.setWebViewClient(new WebViewClient());
        web.addJavascriptInterface(new JsBridge(), "WordLockBridge");
        web.setFocusable(true);
        web.setFocusableInTouchMode(true);
        web.loadUrl("file:///android_asset/index.html");
        setContentView(web);
        web.requestFocus();

        IntentFilter filter = new IntentFilter();
        filter.addAction(Intent.ACTION_SCREEN_OFF);
        filter.addAction(Intent.ACTION_SCREEN_ON);
        registerReceiver(screenReceiver, filter);
        screenReceiverRegistered = true;

        applyFullscreen();
        web.postDelayed(new Runnable() {
            @Override public void run() { enterKiosk(); }
        }, 600);
        // HarmonyOS 4.x 需手动开启无障碍、自启动、后台活动，首次启动引导一次
        web.postDelayed(new Runnable() {
            @Override public void run() { HarmonyOSHelper.showGuidanceIfNeeded(MainActivity.this); }
        }, 1500);
    }

    private boolean isOwner() {
        return dpm != null && dpm.isDeviceOwnerApp(getPackageName());
    }

    /** 设备所有者身份下启动 Lock Task：系统级禁用 HOME/最近任务/程序管理器 */
    private void enterKiosk() {
        if (allowLeave || kioskActive || !isOwner()) return;
        try {
            startLockTask();
            kioskActive = true;
        } catch (Exception ignored) {}
    }

    private void exitKiosk() {
        if (!kioskActive) return;
        try { stopLockTask(); } catch (Exception ignored) {}
        kioskActive = false;
    }

    private void applyFullscreen() {
        web.setSystemUiVisibility(View.SYSTEM_UI_FLAG_FULLSCREEN
                | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY);
    }

    @Override
    protected void onResume() {
        super.onResume();
        resumed = true;
        // 从系统设置页返回后，清除"设置引导"临时放行，恢复守护；合法解锁不受影响
        Kiosk.clearGuideOnResume(this);
        // 注意：这里不能重置合法解锁状态。已解锁进入桌面后，Activity 再次
        // resume 不应让守护服务误判为"未解锁"而重新拉起应用。
        // 息屏期间若 Activity 被销毁或暂停，回到前台时也要重新加载锁屏页
        if (screenWasOff && !allowLeave && web != null) {
            screenWasOff = false;
            web.reload();
        }
        if (web != null) {
            web.postDelayed(new Runnable() {
                @Override public void run() {
                    web.evaluateJavascript("if(typeof onScreenOn==='function'){onScreenOn();}", null);
                    enterKiosk();
                }
            }, 400);
        }
    }

    @Override
    protected void onPause() {
        super.onPause();
        resumed = false;
        if (allowLeave || isFinishing() || screenOff || kioskActive) return;
        // 只提交一次带冷却的请求；真正的持续守护交给无障碍服务，避免高频拉回导致 ANR
        web.postDelayed(new Runnable() {
            @Override public void run() { Kiosk.pull(MainActivity.this, false); }
        }, 700);
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus && web != null) {
            applyFullscreen();
            web.requestFocus();
        }
    }

    @Override
    public boolean dispatchKeyEvent(KeyEvent event) {
        int kc = event.getKeyCode();
        if (event.getAction() == KeyEvent.ACTION_DOWN &&
                (kc == KeyEvent.KEYCODE_APP_SWITCH || kc == KeyEvent.KEYCODE_HOME)) {
            return true;
        }
        return super.dispatchKeyEvent(event);
    }

    @Override
    public void onBackPressed() {
        web.evaluateJavascript("if(typeof renderLock==='function'){renderLock();}", null);
    }

    @Override
    protected void onDestroy() {
        resumed = false;
        if (screenReceiverRegistered) {
            try { unregisterReceiver(screenReceiver); } catch (Exception ignored) {}
            screenReceiverRegistered = false;
        }
        if (web != null) web.destroy();
        super.onDestroy();
    }
}
