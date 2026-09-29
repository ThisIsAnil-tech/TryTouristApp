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
    companion object {
        /** Lets SmsGatewayReceiver wake the Dart side when a packet arrives while the app runs. */
        var channel: MethodChannel? = null
    }

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        channel = MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "edgeguard/telephony")
        channel!!.setMethodCallHandler { call, result ->
            when (call.method) {
                "hasCellularService" -> result.success(hasCellularService())
                "sendSms" -> sendSms(call.argument<String>("to")!!, call.argument<String>("body")!!) { ok -> result.success(ok) }
                "sendSmsTimed" -> sendSmsTimed(call.argument<String>("to")!!, call.argument<String>("body")!!) { r -> result.success(r) }
                "smsParts" -> {
                    val sms: SmsManager = if (Build.VERSION.SDK_INT >= 31) getSystemService(SmsManager::class.java) else @Suppress("DEPRECATION") SmsManager.getDefault()
                    result.success(sms.divideMessage(call.argument<String>("body")!!).size)
                }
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

    /** Field experiment A8: epoch-ms times at which the radio reported every part sent and the carrier
     *  returned a delivery report for every part (null if none arrived within 120 s). */
    private fun sendSmsTimed(to: String, body: String, done: (Map<String, Any?>) -> Unit) {
        val sms: SmsManager = if (Build.VERSION.SDK_INT >= 31) getSystemService(SmsManager::class.java) else @Suppress("DEPRECATION") SmsManager.getDefault()
        val parts = sms.divideMessage(body)
        val tag = UUID.randomUUID().toString()
        val sentAction = "edgeguard.SMS_T_SENT.$tag"
        val deliveredAction = "edgeguard.SMS_T_DELIVERED.$tag"
        val start = System.currentTimeMillis()
        var sentLeft = parts.size
        var deliveredLeft = parts.size
        var sentOk = true
        var sentAt: Long? = null
        var deliveredAt: Long? = null
        var finished = false
        val handler = Handler(Looper.getMainLooper())
        val receivers = ArrayList<BroadcastReceiver>()
        fun finish() {
            if (finished) return
            finished = true
            receivers.forEach { try { unregisterReceiver(it) } catch (_: Exception) {} }
            done(mapOf("sent" to (sentOk && sentAt != null), "start_ms" to start, "sent_ms" to sentAt, "delivered_ms" to deliveredAt,
                "parts" to parts.size, "chars" to body.length))
        }
        fun register(action: String, onEach: (Int) -> Unit) {
            val r = object : BroadcastReceiver() {
                override fun onReceive(context: Context?, intent: Intent?) = onEach(resultCode)
            }
            receivers.add(r)
            val f = IntentFilter(action)
            if (Build.VERSION.SDK_INT >= 33) registerReceiver(r, f, Context.RECEIVER_NOT_EXPORTED) else registerReceiver(r, f)
        }
        register(sentAction) { code ->
            if (code != Activity.RESULT_OK) sentOk = false
            sentLeft -= 1
            if (sentLeft <= 0) {
                sentAt = System.currentTimeMillis()
                if (!sentOk) finish()
            }
        }
        register(deliveredAction) { _ ->
            deliveredLeft -= 1
            if (deliveredLeft <= 0) {
                deliveredAt = System.currentTimeMillis()
                finish()
            }
        }
        val sent = ArrayList<PendingIntent>()
        val delivered = ArrayList<PendingIntent>()
        for (i in parts.indices) {
            sent.add(PendingIntent.getBroadcast(this, 1000 + i, Intent(sentAction).setPackage(packageName), PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_ONE_SHOT))
            delivered.add(PendingIntent.getBroadcast(this, 2000 + i, Intent(deliveredAction).setPackage(packageName), PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_ONE_SHOT))
        }
        try {
            sms.sendMultipartTextMessage(to, null, parts, sent, delivered)
        } catch (e: Exception) {
            sentOk = false
            finish()
            return
        }
        handler.postDelayed({ finish() }, 120_000)
    }
}
