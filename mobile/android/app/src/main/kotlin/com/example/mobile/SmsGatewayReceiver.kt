package com.example.mobile

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.os.Handler
import android.os.Looper
import android.provider.Telephony
import org.json.JSONArray
import org.json.JSONObject

/**
 * SMS gateway mode (Field tools): when this phone is the gateway, incoming signed Edge Guard packets
 * ("EG1|...") are queued in the app's shared preferences, and the Dart side forwards them to the server
 * over this phone's internet. Queuing works even when the app is not open; forwarding needs the app
 * (or its monitoring foreground service) to be running.
 */
class SmsGatewayReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action != Telephony.Sms.Intents.SMS_RECEIVED_ACTION) return
        val prefs = context.getSharedPreferences("FlutterSharedPreferences", Context.MODE_PRIVATE)
        if (!prefs.getBoolean("flutter.sms_gateway_enabled", false)) return
        val parts = Telephony.Sms.Intents.getMessagesFromIntent(intent) ?: return
        // A long packet arrives as several segments in one broadcast; join them per sender.
        val bodies = LinkedHashMap<String, StringBuilder>()
        for (m in parts) {
            val from = m.originatingAddress ?: "unknown"
            bodies.getOrPut(from) { StringBuilder() }.append(m.messageBody ?: "")
        }
        val now = System.currentTimeMillis()
        var queued = false
        synchronized(LOCK) {
            val inbox = try { JSONArray(prefs.getString(INBOX, "[]")) } catch (_: Exception) { JSONArray() }
            for ((from, body) in bodies) {
                val text = body.toString().trim()
                if (!text.startsWith("EG1|")) continue
                inbox.put(JSONObject().put("from", from).put("body", text).put("rx_ms", now))
                queued = true
            }
            if (queued) prefs.edit().putString(INBOX, inbox.toString()).apply()
        }
        if (queued) Handler(Looper.getMainLooper()).post { MainActivity.channel?.invokeMethod("smsGatewayInbox", null) }
    }

    companion object {
        const val INBOX = "flutter.sms_gateway_inbox"
        private val LOCK = Any()
    }
}
