package com.example.mobile

import android.app.Activity
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.provider.Settings
import android.telephony.SmsManager
import android.telephony.TelephonyManager
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel
import java.util.UUID

class MainActivity : FlutterActivity() {
    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "edgeguard/telephony").setMethodCallHandler { call, result ->
            when (call.method) {
                "hasCellularService" -> result.success(hasCellularService())
                "sendSms" -> sendSms(call.argument<String>("to")!!, call.argument<String>("body")!!) { ok -> result.success(ok) }
                else -> result.notImplemented()
            }
        }
    }

    private fun hasCellularService(): Boolean {
        val airplane = Settings.Global.getInt(contentResolver, Settings.Global.AIRPLANE_MODE_ON, 0) != 0
        if (airplane) return false
        val tm = getSystemService(Context.TELEPHONY_SERVICE) as TelephonyManager
        // networkOperator is empty unless the SIM is registered on a network.
        return tm.simState == TelephonyManager.SIM_STATE_READY && tm.networkOperator.isNotEmpty()
    }

    private fun sendSms(to: String, body: String, done: (Boolean) -> Unit) {
        val sms: SmsManager = if (Build.VERSION.SDK_INT >= 31) getSystemService(SmsManager::class.java) else @Suppress("DEPRECATION") SmsManager.getDefault()
        val parts = sms.divideMessage(body)
        val action = "edgeguard.SMS_SENT." + UUID.randomUUID()
        var pending = parts.size
        var ok = true
        var finished = false
        val handler = Handler(Looper.getMainLooper())
        lateinit var receiver: BroadcastReceiver
        fun finish(value: Boolean) {
            if (finished) return
            finished = true
            try { unregisterReceiver(receiver) } catch (_: Exception) {}
            done(value)
        }
        receiver = object : BroadcastReceiver() {
            override fun onReceive(context: Context?, intent: Intent?) {
                if (resultCode != Activity.RESULT_OK) ok = false
                pending -= 1
                if (pending <= 0) finish(ok)
            }
        }
        val filter = IntentFilter(action)
        if (Build.VERSION.SDK_INT >= 33) registerReceiver(receiver, filter, Context.RECEIVER_NOT_EXPORTED) else registerReceiver(receiver, filter)
        val intents = ArrayList<PendingIntent>()
        for (i in parts.indices) {
            val intent = Intent(action).setPackage(packageName)
            intents.add(PendingIntent.getBroadcast(this, i, intent, PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_ONE_SHOT))
        }
        try {
            sms.sendMultipartTextMessage(to, null, parts, intents, null)
        } catch (e: Exception) {
            finish(false)
            return
        }
        handler.postDelayed({ finish(false) }, 30_000)
    }
}
