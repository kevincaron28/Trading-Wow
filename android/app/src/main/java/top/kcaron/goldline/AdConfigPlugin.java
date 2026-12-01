package top.kcaron.goldline;

import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;

/**
 * Which AdMob banner unit this build may request (app/build.gradle). It is decided by the native build, not by the web
 * bundle, so a debug app can never request real ads, whatever code it runs.
 */
@CapacitorPlugin(name = "AdConfig")
public class AdConfigPlugin extends Plugin {
    @PluginMethod
    public void get(PluginCall call) {
        JSObject ret = new JSObject();
        ret.put("bannerUnit", getContext().getString(R.string.admob_banner_unit));
        call.resolve(ret);
    }
}
