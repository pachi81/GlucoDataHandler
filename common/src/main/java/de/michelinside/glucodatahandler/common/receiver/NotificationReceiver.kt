package de.michelinside.glucodatahandler.common.receiver

import android.app.Notification
import android.content.ComponentName
import android.content.Context
import android.content.SharedPreferences
import android.content.pm.PackageManager
import android.os.Bundle
import android.os.Handler
import android.provider.Settings
import android.service.notification.NotificationListenerService
import android.service.notification.StatusBarNotification
import android.view.View
import android.view.ViewGroup
import android.widget.RemoteViews
import android.widget.TextView
import de.michelinside.glucodatahandler.common.Constants
import de.michelinside.glucodatahandler.common.GlucoDataService
import de.michelinside.glucodatahandler.common.R
import de.michelinside.glucodatahandler.common.ReceiveData
import de.michelinside.glucodatahandler.common.SourceState
import de.michelinside.glucodatahandler.common.SourceStateData
import de.michelinside.glucodatahandler.common.notifier.DataSource
import de.michelinside.glucodatahandler.common.utils.GlucoDataUtils
import de.michelinside.glucodatahandler.common.utils.Log
import de.michelinside.glucodatahandler.common.utils.PackageUtils
import de.michelinside.glucodatahandler.common.utils.Utils
import java.math.RoundingMode
import kotlin.math.abs


class NotificationReceiver : NotificationListenerService(), NamedReceiver {
    private var parsedTextViews = mutableListOf<String>()
    private var lastValueNotificationTime = 0L
    private var lastNewValueTime = 0L
    private var lastIobNotificationTime = 0L
    private var updateOnlyChangedValue = false
    private var lastValue = Float.NaN
    private var waitForAdditionalNotification: Handler? = null
    private var waitForAdditionalNotificationRunnable: Runnable? = null
    private var multiValueNotificationPackage: String? = null  // notification updates several times within 0s for new values
    private var onGoingNotificationPackage = ""
    private var lastValueChanged = false
    private var waitForAdditionalIobNotification: Handler? = null
    private var waitForAdditionalIobNotificationRunnable: Runnable? = null
    private var waitForManualCheckNotification: Handler? = null
    private var waitForManualCheckNotificationRunnable: Runnable? = null
    private val trendRegex = "([→↗↑↘↓⇈⇊])".toRegex()
    private val receivedNotifications = mutableListOf<StatusBarNotification>()
    private val intervalCheckTimeSpan = 10 // seconds -> from interval-timespan until interval+timespan
    private var isOutOfSync = true  // initially out of sync to accept first notifications
    private val minNotificationInterval = 2 // seconds -> minimum interval between notifications in out-of-sync mode
    private var lastValueNotificationKey: String? = null

    companion object {
        private val LOG_ID = "GDH.NotificationReceiver"
        val oldGlucoseRegexes = mutableSetOf(
            "(\\d*\\.?\\d+)",
            "(?:^|\\s)(\\d*\\.?\\d+)(?=\\s|\$)",
            "(?:^|\\s)(\\d{1,3}(?:\\.\\d{1,3})?)(?=\\s|${'$'})",
            """(?:^|\s)(\d+(\.\d)?)(?=\s|\p{S}|$)""",
            """(?:^|\s)(\d*\.?\d+)(?=\s|\p{S}|$)""",
            """(?:^|\s)(\d*\.?\d+)(?=\s|\p{S}|$) (mg|mmol)"""  // workaround for medtronic before version 2.3
        )
        val oldIobRegexes = mutableSetOf(
            "IOB: (\\d*\\.?\\d+) U",
            "(\\d*\\.?\\d+) U",
            "(\\d*\\.?\\d+)\\s?[Uu]",
            """(\d*\.?\d+)\s?[a-fh-z]\b""",
            """(\d*\.?\d+)\s?[UuE]"""     // workaround for medtronic before version 2.3
        )
        val oldCobRegexes = mutableSetOf(
            "(\\d+)\\s?[Gg]",
            """(\d+)\s?g\b"""
        )

        const val defaultGlucoseRegex = """(?:^|\s)(\d+(\.\d)?)(?=\s|\p{S}|$)"""
        const val minimedGoGlucoseRegex = """^[\p{S}\s]*(\d+(\.\d)?)(?=\s|\p{S}|$)"""
        const val defaultIobRegex = """(\d*\.?\d+)\s?([a-fh-z]\b|ie$)"""
        const val minimedIobRegex = """(\d*\.?\d+)\s?(ie|i\.e\.|[^\d\s])$"""
        const val defaultCobRegex = """(\d+)\s?g\b"""

        private var lastNotificationTime = 0L
        private var lastRestartListenerTime = 0L
        private var isConnected = false

        fun checkPermission(context: Context, checkListener: Boolean): Boolean {
            val notificationListeners = Settings.Secure.getString(context.contentResolver, "enabled_notification_listeners")
            if(!notificationListeners.contains(context.packageName)) {
                Log.w(LOG_ID, "Permission not granted!")
                return false
            }
            if(checkListener) {
                checkListener(context)
            }
            return true
        }

        fun verifyNotificationReceiver(context: Context) {
            val sharedPref = GlucoDataService.sharedPref?: context.getSharedPreferences(Constants.SHARED_PREF_TAG, MODE_PRIVATE)
            if(sharedPref.contains(Constants.SHARED_PREF_SOURCE_NOTIFICATION_ENABLED) && sharedPref.getBoolean(Constants.SHARED_PREF_SOURCE_NOTIFICATION_ENABLED, false)) {
                Log.d(LOG_ID, "Verify notification receiver triggered. connected=$isConnected - last notification=${Utils.getUiTimeStamp(lastNotificationTime)}")
                checkPermission(context, true)
            }
        }

        private fun checkListener(context: Context) {
            if(lastNotificationTime == 0L) {  // not yet created!
                Log.i(LOG_ID, "Initial check, setting last notification time to 9 min ago")
                lastNotificationTime = System.currentTimeMillis() - 540000L
                return
            }
            Log.d(LOG_ID, "Check listener is working: connected=$isConnected - last notification=${
                Utils.getUiTimeStamp(
                    lastNotificationTime
                )
            }")
            if((!isConnected || Utils.getElapsedTimeMinute(lastNotificationTime, RoundingMode.HALF_UP) >= 10)
                && Utils.getElapsedTimeMinute(lastRestartListenerTime, RoundingMode.HALF_UP) >= 30) {
                Log.w(LOG_ID, "Notification listener might not be working (connected: $isConnected) - last notification received at ${
                    Utils.getUiTimeStamp(lastNotificationTime)} - last restart at ${Utils.getUiTimeStamp(lastRestartListenerTime)} - try to restart it")
                lastRestartListenerTime = System.currentTimeMillis()  // prevent too many restarts
                restartListener(context)
            }
        }

        private fun restartListener(context: Context) {
            try {
                Log.w(LOG_ID, "Restarting notification listener service")
                val pm = context.packageManager
                val componentName =
                    ComponentName(context, NotificationReceiver::class.java)

                pm.setComponentEnabledSetting(
                    componentName,
                    PackageManager.COMPONENT_ENABLED_STATE_DISABLED, PackageManager.DONT_KILL_APP
                )

                pm.setComponentEnabledSetting(
                    componentName,
                    PackageManager.COMPONENT_ENABLED_STATE_ENABLED, PackageManager.DONT_KILL_APP
                )

                requestRebind(componentName)
            } catch (exc: Exception) {
                Log.e(LOG_ID, "Exception in restartListener: " + exc.toString())
            }
        }
    }

    private fun toRegex(regex: String): Regex {
        return regex.toRegex(setOf(RegexOption.IGNORE_CASE))
    }

    private fun getRegex(key: String, defaultRegex: String): Regex {
        val sharedPref = GlucoDataService.sharedPref?: applicationContext.getSharedPreferences(Constants.SHARED_PREF_TAG, MODE_PRIVATE)
        val regex = sharedPref.getString(key, defaultRegex)
        if(regex.isNullOrEmpty())
            return toRegex(defaultRegex)
        return toRegex(regex)
    }

    private fun getIobRegex(packageName: String, sharedPref: SharedPreferences?): Regex {
        val regexValue = sharedPref?.getString(Constants.SHARED_PREF_SOURCE_NOTIFICATION_READER_IOB_APP_REGEX, "")
        if(!regexValue.isNullOrEmpty())
            return toRegex(regexValue)

        if(packageName.lowercase().startsWith("com.medtronic."))  // MiniMed
            return toRegex(minimedIobRegex)
        return toRegex(defaultIobRegex)
    }

    fun getGlucoseRegex(packageName: String): Regex {
        val sharedPref = applicationContext.getSharedPreferences(Constants.SHARED_PREF_TAG, MODE_PRIVATE)
        val regexString = sharedPref.getString(Constants.SHARED_PREF_SOURCE_NOTIFICATION_READER_APP_REGEX, "")
        if(!regexString.isNullOrEmpty())
            return toRegex(regexString)
        if(packageName.lowercase().startsWith("com.minimed.diabetes.smartmdi.")) { // MiniMed GO (not the same one as MiniMed Mobile from Medtronic
            return toRegex(minimedGoGlucoseRegex)
        }
        return toRegex(defaultGlucoseRegex)
    }

    private val iobRegex: Regex get() {
        return getRegex(Constants.SHARED_PREF_SOURCE_NOTIFICATION_READER_IOB_APP_REGEX, defaultIobRegex)
    }

    private val cobRegex: Regex get() {
        return getRegex(Constants.SHARED_PREF_SOURCE_NOTIFICATION_READER_COB_APP_REGEX, defaultCobRegex)
    }

    override fun getName(): String {
        return LOG_ID
    }

    private fun startWaitThread(sbn: StatusBarNotification, waitTime: Long = 3000) {
        stopWaitThread()
        receivedNotifications.add(sbn)
        Log.i(LOG_ID, "Start wait thread for $waitTime ms")
        val handler = Handler(applicationContext.mainLooper)
        val runnable = Runnable {
            Log.d(LOG_ID,"Wait thread timed out parsing last notifications")
            waitForAdditionalNotificationRunnable = null
            parseValueNotificationList(receivedNotifications)
            receivedNotifications.clear()
        }
        waitForAdditionalNotificationRunnable = runnable
        waitForAdditionalNotification = handler
        handler.postDelayed(runnable, waitTime)
    }

    private fun stopWaitThread() {
        if (waitForAdditionalNotificationRunnable != null) {
            Log.d(LOG_ID, "Stop running wait thread!")
            waitForAdditionalNotification?.removeCallbacks(waitForAdditionalNotificationRunnable!!)
            waitForAdditionalNotificationRunnable = null
            waitForAdditionalNotification = null
            Log.i(LOG_ID, "Wait thread stopped!")
        }
    }

    private fun startIobWaitThread(sbn: StatusBarNotification, waitTime: Long = 1000) {
        stopIobWaitThread()
        Log.i(LOG_ID, "Start IOB wait thread for $waitTime ms")
        val handler = Handler(applicationContext.mainLooper)
        val runnable = Runnable {
            waitForAdditionalIobNotificationRunnable = null
            val diffTime = (sbn.postTime - ReceiveData.iobCobTime)/1000 // in seconds
            Log.i(LOG_ID, "Handle wait IOB notification - diff: $diffTime")
            parseIobCobValue(sbn)
        }
        waitForAdditionalIobNotificationRunnable = runnable
        waitForAdditionalIobNotification = handler
        handler.postDelayed(runnable, waitTime)
    }

    private fun stopIobWaitThread() {
        if (waitForAdditionalIobNotificationRunnable != null) {
            Log.d(LOG_ID, "Stop running IOB wait thread!")
            waitForAdditionalIobNotification?.removeCallbacks(waitForAdditionalIobNotificationRunnable!!)
            waitForAdditionalIobNotificationRunnable = null
            waitForAdditionalIobNotification = null
            Log.i(LOG_ID, "IOB wait thread stopped!")
        }
    }

    private fun checkNotificationManual() {
        if(lastValueNotificationKey.isNullOrEmpty())
            return
        getActiveNotifications(arrayOf(lastValueNotificationKey)).forEach { sbn ->
            Log.i(LOG_ID, "Checking active notification for key $lastValueNotificationKey")
            val sharedPref = applicationContext.getSharedPreferences(Constants.SHARED_PREF_TAG, MODE_PRIVATE)
            if (validGlucoseNotification(sbn, sharedPref)) {
                parseValue(sbn)
                return@forEach
            }
        }

    }

    private fun startWaitManualCheckThread(waitTime: Long = 2000) {
        stopWaitManualThread()
        Log.i(LOG_ID, "Start wait manual check thread for $waitTime ms with key $lastValueNotificationKey")
        if(lastValueNotificationKey.isNullOrEmpty())
            return
        val handler = Handler(applicationContext.mainLooper)
        val runnable = Runnable {
            waitForManualCheckNotificationRunnable = null
            checkNotificationManual()
        }
        waitForManualCheckNotificationRunnable = runnable
        waitForManualCheckNotification = handler
        handler.postDelayed(runnable, waitTime)
    }

    private fun stopWaitManualThread() {
        if (waitForManualCheckNotificationRunnable != null) {
            Log.d(LOG_ID, "Stop running wait manual check thread!")
            waitForManualCheckNotification?.removeCallbacks(waitForManualCheckNotificationRunnable!!)
            waitForManualCheckNotificationRunnable = null
            waitForManualCheckNotification = null
            Log.i(LOG_ID, "IOB wait thread stopped!")
        }
    }

    private fun hasOngoingNotification(packageName: String): Boolean {
        if(PackageUtils.isDexcomG7App(packageName)) // G7 foreground has disabled ongoing flag
            return (onGoingNotificationPackage == packageName)  // new app versions provide an ongoing notification
        if(packageName.lowercase().startsWith("com.senseonics."))  // Eversense 365 CGM has no ongoing
            return false

        // apps supporting ongoing notifications
        if(PackageUtils.isDexcomApp(packageName))  // Dexcom G6 has ongoing
            return true
        if(packageName.lowercase().startsWith("com.camdiab."))  // CamAPS FX
            return true
        if(packageName.lowercase().startsWith("com.medtronic."))  // MiniMed
            return true
        if(packageName.lowercase().startsWith("com.signos."))  // Signos (uses Dexcom Sensor)
            return true
        if(packageName.lowercase().startsWith("com.gluroo."))  // Gluroo
            return true
        if(packageName.lowercase().startsWith("com.microtech.aidexx.diaexport."))  // DiaExpert
            return true
        if(packageName.lowercase().startsWith("com.isens.csair"))  // Caresense Air
            return true
        if(packageName.lowercase().startsWith("com.diabeloop.dblg2"))  // DBLG2
            return true

        if(onGoingNotificationPackage == packageName)
            return true
        // default (unknown app): also allow no ongoing notifications
        return false
    }

    // returns true, if the notification is only updated by a new value, so no special handing is needed
    private fun hasRegularNotification(packageName: String): Boolean {
        if(packageName.lowercase().startsWith("com.camdiab."))  // CamAPS FX
            return true
        if(packageName.lowercase().startsWith("com.signos."))  // Signos (uses Dexcom Sensor)
            return true
        if(packageName.lowercase().startsWith("com.isens.csair"))  // Caresense Air
            return true
        if(packageName.lowercase().startsWith("com.diabeloop.dblg2"))  // DBLG2
            return true
        return false
    }

    private fun hasBigContentViewData(packageName: String): Boolean {
        if(PackageUtils.receiverFilterContains(packageName))
            return false  // all these apps has the value in the normal view...
        return true
    }

    private fun getInterval(packageName: String, sharedPref: SharedPreferences): Int {
        if(hasRegularNotification(packageName))
            return 0
        if(PackageUtils.isDexcomApp(packageName))
            return 5
        if(packageName.lowercase().startsWith("com.senseonics."))  // Eversense 365 CGM has 5 min interval
            return 5
        if(packageName.lowercase().startsWith("com.medtronic."))  // MiniMed has 5 min interval
            return 5
        if(packageName.lowercase().startsWith("com.microtechmd.cgms")) // Aidex has 5 minute interval
            return 5
        if(packageName.lowercase().startsWith("com.sinocare.ican.health"))  // iCan has 3 minute interval
            return 3
        if(packageName.lowercase().startsWith("com.microtech.aidexx.diaexport.")) { // DiaExpert has 1 minute interval (irregular)
            return if(sharedPref.getInt(Constants.SHARED_PREF_SOURCE_NOTIFICATION_READER_INTERVAl, 0) == 1) 1 else 0
        }
        // else
        return sharedPref.getInt(Constants.SHARED_PREF_SOURCE_NOTIFICATION_READER_INTERVAl, 5)
    }

    private fun hasValueWithUnit(packageName: String, sharedPref: SharedPreferences): Boolean {
        if(packageName.lowercase().startsWith("com.medtronic."))  // MiniMed shows the value in notification
            return true
        if(packageName.lowercase().startsWith("com.signos."))  // Signos (uses Dexcom Sensor)
            return true
        if(PackageUtils.isDexcomApp(packageName))
            return false
        if(packageName.lowercase().startsWith("com.sinocare.ican.health"))
            return false
        if(packageName.lowercase().startsWith("com.microtech.aidexx.diaexport."))
            return false
        if(packageName.lowercase().startsWith("com.diabeloop.dblg2"))  // DBLG2
            return false
        return sharedPref.getBoolean(Constants.SHARED_PREF_SOURCE_NOTIFICATION_READER_VALUE_WITH_UNIT, false)
    }


    // returns true, if there are several IOB notifications
    private fun hasIrregularIobNotification(packageName: String): Boolean {
        if(packageName.lowercase().startsWith("com.gluroo."))  // Gluroo
            return true
        return false
    }


    private fun isSpecialNotification(sbn: StatusBarNotification): Boolean {
        // some apps also provides foreground notifications, which should be ignored...
        if(PackageUtils.isDexcomApp(sbn.packageName)) {
            /* special Dexcom handling (only for G7!)
               - value notification is updated quite often and all must be ignored, until the "Dexcom app is running" notification is received
               - this can be detected using the title of the notification -> null: value -> not null: foreground
               - value notifications with an update of 30s must be ignored
               - value notification with an update of 0s should be used, even with 50s diff as after a long disconnect, a new value can come within this time frame
               - foreground notifications will normally updated direct before value notification (less 1s diff), but can also update in the mean time, for example during connection lost (keep 250s diff)
             */
            val extras = sbn.notification?.extras
            val title: String? = if(!sbn.isOngoing && PackageUtils.isDexcomG7App(sbn.packageName)) extras?.getCharSequence("android.title")?.toString() else null
            if(title != null) {
                val text = extras?.getCharSequence("android.text")?.toString()
                if(text != null) {
                    Log.i(LOG_ID, "Dexcom notification with title '$title' and text '$text' - ignore it!")
                    return true
                }
                Log.i(LOG_ID, "Dexcom foreground notification updated with title '${title}' and text '${text}' at ${Utils.getUiTimeStamp(sbn.postTime)} -> ignore and wait for next value notification")
                //lastDexcomForegroundTime = sbn.postTime
                return true
            }
        }
        if(sbn.packageName.lowercase().startsWith("com.signos.")) {
            /* special Signos handling
               - Signos has 2 notification, one foreground showing "Reconnecting ..." in text and the when time is and older timestamp
                  GDH.NotificationReceiver: New notification from com.signos.core - ongoing: true (flags: 106, prio: 0) - posted: 12:47:43 PM (1758991663788) - when 3:03:41 AM (1758956621129) - diff notify: 326, diff recv value: 327
                  GDH.NotificationReceiver: extracted title `Signos` and text `Reconnecting ...`
               - the value notification contains the value in the text element and the posted and when time are nearly the same
                   GDH.NotificationReceiver: New notification from com.signos.core - ongoing: true (flags: 98, prio: 0) - posted: 12:47:43 PM (1758991663822) - when 12:47:43 PM (1758991663821) - diff notify: 326, diff recv value: 327
                   GDH.NotificationReceiver: extracted title `Signos` and text `114 mg/dL`
             */
            val extras = sbn.notification?.extras
            val text = extras?.getCharSequence("android.text")?.toString()
            if(text != null && text.contains(" ...")) {
                Log.i(LOG_ID, "Signos notification with text '$text' - ignore it!")
                return true
            }
        }
        if(packageName.lowercase().startsWith("com.diabeloop.dblg2")) { // DBLG2
            /*
            DBLG2 has a foreground notification, which is triggered every 5 minutes.
            The value notification is only triggered, if the value has been changed,
            so this notification is used to trigger the check of the notification manually
             */
            val extras = sbn.notification?.extras
            val title: String? = extras?.getCharSequence("android.title")?.toString()
            val text = extras?.getCharSequence("android.text")?.toString()
            if(!title.isNullOrEmpty() && !text.isNullOrEmpty()) {
                Log.i(LOG_ID, "DBGL2 foreground notification updated with title '${title}' and text '${text}' at ${Utils.getUiTimeStamp(sbn.postTime)} -> ignore and wait for next value notification")
                startWaitManualCheckThread()  // wait for the next notification, which should contain the value, otherwise poll manually
                return true
            }
        }
        return false
    }

    private fun validIobCobNotification(sbn: StatusBarNotification, sharedPref: SharedPreferences): Boolean {
        if (sbn.packageName == sharedPref.getString(Constants.SHARED_PREF_SOURCE_NOTIFICATION_READER_IOB_APP, "") &&
            (sharedPref.getBoolean(Constants.SHARED_PREF_SOURCE_NOTIFICATION_READER_IOB_ENABLED, true) || sharedPref.getBoolean(Constants.SHARED_PREF_SOURCE_NOTIFICATION_READER_COB_ENABLED, false))) {
            val diffValueTime = (sbn.postTime - ReceiveData.iobCobTime)/1000 // in seconds
            val diffNotifyTime = (sbn.postTime - lastIobNotificationTime)/1000 // in seconds
            Log.i(LOG_ID, "New IOB notification from ${sbn.packageName} - ongoing: ${sbn.isOngoing} (flags: ${sbn.notification?.flags}, prio: ${sbn.notification?.priority}, id=${sbn.id}, tag=${sbn.tag}, channel=${sbn.notification.channelId}, key=${sbn.key}) - posted: ${Utils.getUiTimeStamp(sbn.postTime)} (${sbn.postTime}) - when ${Utils.getUiTimeStamp(sbn.notification.`when`)} (${sbn.notification.`when`}) - diff notify: $diffNotifyTime, diff recv value: $diffValueTime")
            if(diffNotifyTime <= 0L)
                return false
            if(sbn.isOngoing || !hasOngoingNotification(sbn.packageName)) {
                stopIobWaitThread()
                if(hasIrregularIobNotification(sbn.packageName)) {
                    startIobWaitThread(sbn)
                    return false
                }
                return true
            }
        }
        return false
    }

    private fun validGlucoseNotification(sbn: StatusBarNotification, sharedPref: SharedPreferences): Boolean {
        if (sbn.packageName == sharedPref.getString(Constants.SHARED_PREF_SOURCE_NOTIFICATION_READER_APP, "")) {
            if(lastValueNotificationKey == sbn.key) {
                stopWaitManualThread()
            }
            updateOnlyChangedValue = false
            val minDiff = 50
            val diffValueTime = (sbn.postTime - ReceiveData.time)/1000 // in seconds
            val diffNotifyTime = (sbn.postTime - lastValueNotificationTime)/1000 // in seconds
            Log.i(LOG_ID, "New notification from ${sbn.packageName} - ongoing: ${sbn.isOngoing} (flags: ${sbn.notification?.flags}, prio: ${sbn.notification?.priority}, id=${sbn.id}, tag=${sbn.tag}, channel=${sbn.notification.channelId}, key=${sbn.key}) - posted: ${Utils.getUiTimeStamp(sbn.postTime)} (${sbn.postTime}) - when ${Utils.getUiTimeStamp(sbn.notification.`when`)} (${sbn.notification.`when`}) - diff notify: $diffNotifyTime, diff recv value: $diffValueTime - outOfSync: $isOutOfSync")
            if(diffNotifyTime <= 0L)
                return false
            if(!sbn.isOngoing && hasOngoingNotification(sbn.packageName))
                return false
            if(isSpecialNotification(sbn))
                return false
            val interval = getInterval(sbn.packageName, sharedPref)
            val intervalTimeSec = interval * 60

            // Handle out-of-sync mode: accept all notifications with minimum interval, regardless of value changes
            if(isOutOfSync && interval >= 3) {
                Log.i(LOG_ID, "Out of sync mode active - checking minimum interval of ${minNotificationInterval}s (diff: $diffNotifyTime)")
                if(diffNotifyTime >= minNotificationInterval) {
                    // In out-of-sync mode, ignore duplicate values like in normal mode
                    updateOnlyChangedValue = diffValueTime<=(intervalTimeSec-intervalCheckTimeSpan)
                    Log.d(LOG_ID, "Trigger notification check in out of sync mode after ${diffValueTime}s - updateOnlyChangedValue: $updateOnlyChangedValue")
                    return true
                }
                Log.i(LOG_ID, "Ignoring notification - minimum interval not reached")
                return false
            }

            // Normal sync mode
            if(interval > 1) {
                Log.i(LOG_ID, "Handle $interval min notification - lastValueChanged: $lastValueChanged - diff: $diffValueTime")
                stopWaitThread()

                // Check if out-of-sync should be activated: time jump > interval + 1 minute
                val outOfSyncThreshold = intervalTimeSec + 60
                if(diffValueTime > outOfSyncThreshold) {
                    Log.i(LOG_ID, "Activating out-of-sync mode! Time jump detected: $diffValueTime > $outOfSyncThreshold")
                    isOutOfSync = true
                    return true
                }

                /*
                    - time to ignore notifications: 60s if the last value was not a new one and 180s if the last value was a new one
                    - until 250s only update for changed values
                    - after 250s wait until 315s for a newer notification if the value has not changed - if there is no new one, use this one
                    - after 310s use the value
                 */
                val ignoreTime = if(lastValueChanged) (intervalTimeSec-60) else 60
                if(diffValueTime<=ignoreTime) {
                    Log.i(LOG_ID, "Ignoring notification")
                    return false
                }
                if(diffValueTime<=(intervalTimeSec-intervalCheckTimeSpan)) {
                    Log.i(LOG_ID, "Check for changed value only")
                    updateOnlyChangedValue = true
                    return true
                }
                if(diffValueTime>=intervalTimeSec+intervalCheckTimeSpan)  // use this value
                    return true
                // within the timespan wait for new notification to use the last one, which should contain the new value
                val waitTime = intervalTimeSec+intervalCheckTimeSpan+5 // use 5s extra delay
                Log.i(LOG_ID, "Check for changed value and wait for newer notification until $waitTime s")
                startWaitThread(sbn, (waitTime-diffValueTime)*1000)   // wait for the case, the value is the same and there is no newer notification
                updateOnlyChangedValue=true
                return true
            } else if(interval == 1) {
                val diffLastValueTime = (sbn.postTime - lastNewValueTime)/1000 // in seconds
                Log.i(LOG_ID, "Handle irregular one minute notification - diff last new value: $diffLastValueTime")
                if(diffLastValueTime <= 1L)
                    return false
                if(diffLastValueTime < minDiff) {
                    Log.i(LOG_ID, "Check for changed value only")
                    updateOnlyChangedValue = true
                    return true
                }
            }

            if(diffValueTime < minDiff) {
                Log.i(LOG_ID, "Ignoring notification out of interval - diff: $diffValueTime < $minDiff")
                return false
            }
            return true
        }
        return false
    }

    override fun onListenerConnected() {
        super.onListenerConnected()
        isConnected = true
        Log.i(LOG_ID, "Listener service connected.")
    }

    override fun onListenerDisconnected() {
        super.onListenerDisconnected()
        isConnected = false
        Log.e(LOG_ID, "Listener service disconnected!")
    }

    override fun onCreate() {
        super.onCreate()
        lastNotificationTime = if(ReceiveData.source == DataSource.NOTIFICATION) ReceiveData.time else System.currentTimeMillis()
        Log.i(LOG_ID, "Listener service created.")
    }

    override fun onDestroy() {
        super.onDestroy()
        isConnected = false
        Log.e(LOG_ID, "Listener service destroyed!")
    }

    override fun onNotificationPosted(statusBarNotification: StatusBarNotification?) {
        try {
            if (isRegistered()) {
                statusBarNotification?.let { sbn ->
                    lastNotificationTime = System.currentTimeMillis()
                    Log.d(LOG_ID, "New notification posted from ${sbn.packageName} - ongoing: ${sbn.isOngoing} (flags: ${sbn.notification?.flags}, prio: ${sbn.notification?.priority}, id=${sbn.id}, tag=${sbn.tag}, channel=${sbn.notification.channelId}, key=${sbn.key}) - posted: ${Utils.getUiTimeStamp(sbn.postTime)} (${sbn.postTime}) - when ${Utils.getUiTimeStamp(sbn.notification.`when`)} (${sbn.notification.`when`})")
                    if(sbn.packageName == applicationContext.packageName)
                        return  // ignore notification from own app
                    if(sbn.notification.flags and Notification.FLAG_GROUP_SUMMARY != 0) {
                        Log.d(LOG_ID, "Ignoring Android group summary notifications")
                        return // ignoring system grouped notifications
                    }
                    val sharedPref = applicationContext.getSharedPreferences(Constants.SHARED_PREF_TAG, MODE_PRIVATE)
                    if (validGlucoseNotification(sbn, sharedPref)) {
                        parseValue(sbn)
                    }
                    if (validIobCobNotification(sbn, sharedPref)) {
                        parseIobCobValue(sbn)
                    }
                }
            }
        } catch (e: Exception) {
            Log.e(LOG_ID, "Exception in onNotificationPosted: " + e.message + "\n" + e.stackTraceToString())
        }
    }

    private fun extractTrendValue(value: String?): Float {
        if(!value.isNullOrEmpty()) {
            trendRegex.find(value.trim())?.groupValues?.get(1)?.let { symbol ->
                val rate = GlucoDataUtils.getRateFromSymbol(symbol)
                if(!rate.isNaN()) {
                    Log.i(LOG_ID, "Found trend symbol '$symbol' with value: $rate")
                    return rate
                } else {
                    Log.w(LOG_ID, "Unknown trend symbol '$symbol'")
                }
            }
        }
        return Float.NaN
    }


    private fun parseTrendValue(sbn: StatusBarNotification): Float {
        val extras = sbn.notification?.extras
        val title = extras?.getCharSequence("android.title")?.toString()
        val text = extras?.getCharSequence("android.text")?.toString()
        Log.d(LOG_ID, "Check title '$title' and text '$text' for trend value")
        val rate = extractTrendValue(title)
        if(!rate.isNaN())
            return rate
        return extractTrendValue(text)
    }

    private fun parseValueNotificationList(list: MutableList<StatusBarNotification>) {
        Log.i(LOG_ID, "parse ${list.size} value notifications")
        list.asReversed().forEach { sbn ->
            val diffTime = (sbn.postTime - ReceiveData.time)/1000 // in seconds
            Log.i(LOG_ID, "Handle wait value notification - diff: $diffTime")
            if(diffTime > 50) {
                if(multiValueNotificationPackage == null)
                    multiValueNotificationPackage = ""  // set to not receiving any additional notification for not trigger delay thread each time!
                updateOnlyChangedValue = diffTime < 250
                if(parseValue(sbn, sbn == list.first()))
                    return
            } else {
                return // all other notifications are older
            }
        }
    }

    private fun parseValue(sbn: StatusBarNotification, setError: Boolean = true): Boolean {
        try {
            val regex = getGlucoseRegex(sbn.packageName)
            Log.i(LOG_ID, "using regex $regex")
            val value = parseValueFromNotification(sbn, false, regex)
            if(!value.isNaN()) {
                lastValueNotificationTime = sbn.postTime
                val rate = parseTrendValue(sbn)
                handleGlucoseValue(value, rate, sbn)
                return true
            } else if(setError) {
                if(parsedTextViews.isNotEmpty()) {
                    SourceStateData.setError(DataSource.NOTIFICATION, applicationContext.resources.getString(R.string.source_no_valid_value) + "\n${parsedTextViews.distinct()}")
                } else {
                    SourceStateData.setError(DataSource.NOTIFICATION, applicationContext.resources.getString(R.string.missing_data))
                }
            } else {
                Log.w(LOG_ID, "No valid value found in notification (channel=${sbn.notification.channelId}):\n${parsedTextViews.distinct()}")
            }
        } catch (e: Exception) {
            Log.e(LOG_ID, "Exception in parseValue: " + e.message + "\n" + e.stackTraceToString())
            SourceStateData.setError(DataSource.NOTIFICATION, e.message?:"Exception occurred")
        }
        return false
    }

    private fun parseIobCobValue(sbn: StatusBarNotification) {
        try {
            val sharedPref = applicationContext.getSharedPreferences(Constants.SHARED_PREF_TAG, MODE_PRIVATE)
            val iobValue = parseIobValue(sbn, sharedPref)
            val cobValue = parseCobValue(sbn, sharedPref)
            if(!iobValue.isNaN() || !cobValue.isNaN())
                handleIobCobValue(iobValue, cobValue, sbn.postTime)
            else if(parsedTextViews.isNotEmpty()) {
                SourceStateData.setError(DataSource.NOTIFICATION_IOB, applicationContext.resources.getString(R.string.invalid_iob_value) + "\n${parsedTextViews.distinct()}")
            } else {
                SourceStateData.setError(DataSource.NOTIFICATION_IOB, applicationContext.resources.getString(R.string.missing_data))
            }
        } catch (e: Exception) {
            Log.e(LOG_ID, "Exception in parseIobCobValue: " + e.message + "\n" + e.stackTraceToString())
            SourceStateData.setError(DataSource.NOTIFICATION_IOB, e.message?:"Exception occurred")
        }
    }

    private fun parseIobValue(sbn: StatusBarNotification, sharedPref: SharedPreferences): Float {
        if(sharedPref.getBoolean(Constants.SHARED_PREF_SOURCE_NOTIFICATION_READER_IOB_ENABLED, true)) {
            val regex = getIobRegex(sbn.packageName, sharedPref)
            Log.i(LOG_ID, "using IOB regex $regex")
            return parseValueFromNotification(sbn, true, regex)

        }
        return Float.NaN
    }

    private fun parseCobValue(sbn: StatusBarNotification, sharedPref: SharedPreferences): Float {
        if(sharedPref.getBoolean(Constants.SHARED_PREF_SOURCE_NOTIFICATION_READER_COB_ENABLED, true)) {
            val regex = cobRegex
            Log.i(LOG_ID, "using COB regex $regex")
            return parseValueFromNotification(sbn, true, regex)
        }
        return Float.NaN
    }

    private fun hasUnit(value: String?): Boolean {
        if(!value.isNullOrEmpty()) {
            return value.lowercase().contains("mmol") || value.lowercase().contains("mg")
        }
        return false
    }

    private fun parseString(value: String?, regex: Regex, isIobCob: Boolean, needsUnit: Boolean): Float? {
        try {
            Log.d(LOG_ID, "Parsing string '$value' with regex '$regex' (isIobCob: $isIobCob - needsUnit: $needsUnit)")
            if(!value.isNullOrEmpty()) {
                if(needsUnit) {
                    if(!isIobCob && !hasUnit(value)) {
                        Log.d(LOG_ID, "Ignoring value $value without unit")
                        return null
                    } else if(isIobCob && hasUnit(value)) {
                        Log.d(LOG_ID, "Ignoring value $value with unit for IOB/COB")
                        return null
                    }
                }
                Utils.parseRegexGroupValues(value, regex)?.get(1)?.toFloatOrNull()?.let {
                    if(!isIobCob && !needsUnit) {
                        // check value not being an IOB or COB value
                        if(Utils.parseRegexGroupValues(value, iobRegex) != null) {
                            Log.i(LOG_ID, "Found IOB value: $it in $value ($iobRegex)- ignore for glucose value")
                            return null
                        }
                        if(Utils.parseRegexGroupValues(value, cobRegex) != null) {
                            Log.i(LOG_ID, "Found COB value: $it in $value ($cobRegex) - ignore for glucose value")
                            return null
                        }
                    }
                    if(isValidValue(it, isIobCob)) {
                        Log.i(LOG_ID, "Found value: $it using regex in $value")
                        return it
                    }
                }
            }
        } catch (ex: Exception) {
            Log.e(LOG_ID, "Error parsing string '$value' with regex '$regex' (isIobCob: $isIobCob): ${ex.message}")
        }
        return null
    }

    private fun isValidValue(value: Float, isIobCob: Boolean): Boolean {
        if(isIobCob)
            return !value.isNaN()
        // else check for valid glucose value
        // first check, if it is no IOB or COB value:
        return GlucoDataUtils.isGlucoseValid(value)
    }

    private fun parseValueFromNotification(sbn: StatusBarNotification, isIobCob: Boolean, regex: Regex): Float {
        parsedTextViews.clear()
        val extras = sbn.notification?.extras
        // Extract data from notification extras as needed
        val title = extras?.getCharSequence("android.title")?.toString()
        val text = extras?.getCharSequence("android.text")?.toString()
        val needsUnit = hasValueWithUnit(sbn.packageName, GlucoDataService.sharedPref!!)
        Log.i(LOG_ID, "extracted title `$title` and text `$text` check for unit: $needsUnit")

        if(!title.isNullOrEmpty()) {
            parseString(title, regex, isIobCob, needsUnit)?.let {
                return it
            }
            parsedTextViews.add(title)
        }
        if(!text.isNullOrEmpty()) {
            parseString(text, regex, isIobCob, needsUnit)?.let {
                return it
            }
            parsedTextViews.add(text)
        }

        // Try processing different RemoteViews
        val glucoseValue = processRemoteViews(sbn.notification.contentView, isIobCob, regex, needsUnit)
        if(!glucoseValue.isNaN() || !hasBigContentViewData(sbn.packageName))
            return glucoseValue
        Log.i(LOG_ID, "Could not find value in content view - check big content view")
        return processRemoteViews(sbn.notification.bigContentView, isIobCob, regex, needsUnit)
    }

    private fun parseTextView(textView: TextView, isIobCob: Boolean, regex: Regex?, needsUnit: Boolean): Float {
        try {
            Log.v(LOG_ID, "Processing TextView: ${textView.text} - isIobCob: $isIobCob")
            if(!textView.text.isNullOrEmpty()) {
                val text = textView.text.toString().replace(",", ".").trim()
                if(regex!=null) {
                    parseString(text, regex, isIobCob, needsUnit)?.let {
                        return it
                    }
                } else {
                    text.toFloatOrNull()?.let {
                        if(isValidValue(it, isIobCob)) {
                            Log.i(LOG_ID, "Found value: $it in $textView")
                            return it
                        }
                    }
                }
                parsedTextViews.add(text)
            }
        } catch (e: Exception) {
            Log.e(LOG_ID, "Error parsing TextView: ${e.message}")
        }
        return Float.NaN
    }

    private fun parseTextViews(textViews: ArrayList<TextView>, isIobCob: Boolean, needsUnit: Boolean): Float {
        // Examine each TextView
        for (textView in textViews) {
            try {
                Log.v(LOG_ID, "Processing TextView: ${textView.text} - isIobCob: $isIobCob")
                if(!textView.text.isNullOrEmpty()) {
                    val value = parseTextView(textView, isIobCob, null, needsUnit)  // check everything without regex
                    if(!value.isNaN())
                        return value
                }
            } catch (e: Exception) {
                Log.e(LOG_ID, "Error processing TextView: ${e.message}")
            }
        }
        return Float.NaN
    }

    private fun processRemoteViews(remoteViews: RemoteViews?, isIobCob: Boolean, regex: Regex, needsUnit: Boolean): Float {
        if (remoteViews == null) {
            Log.i(LOG_ID, "No RemoteViews found")
            return Float.NaN
        }

        try {
            // Apply the RemoteViews to get the actual View hierarchy
            val context = applicationContext
            val applied = remoteViews.apply(context, null)
            val root = applied.rootView

            // Collect all TextViews
            val textViews = ArrayList<TextView>()
            val derivedTextViews = ArrayList<TextView>()
            var glucoseValue = findTextViews(root, textViews, derivedTextViews, isIobCob, regex, needsUnit)
            if(!glucoseValue.isNaN() || isIobCob)  // IOB only with regex
                return glucoseValue

            Log.i(LOG_ID, "Found ${textViews.size} text views: $textViews and ${derivedTextViews.size} derived text views: $derivedTextViews")

            glucoseValue = parseTextViews(textViews, isIobCob, needsUnit)
            if(glucoseValue.isNaN()) {
                glucoseValue = parseTextViews(derivedTextViews, isIobCob, needsUnit)
            }
            return glucoseValue

        } catch (e: Exception) {
            Log.e(LOG_ID, "Error processing RemoteViews: ${e.message}")
        }
        return Float.NaN
    }

    private fun findTextViews(view: View, textViews: MutableList<TextView>, derivedTextViews: MutableList<TextView>, isIobCob: Boolean, regex: Regex, needsUnit: Boolean): Float {
        Log.v(LOG_ID, "findTextViews in view $view")
        when (view) {
            is TextView -> {
                if(view.javaClass.name == TextView::class.java.name) {
                    Log.d(LOG_ID, "Found TextView: $view: '${view.text}'")
                    val value = parseTextView(view, isIobCob, regex, needsUnit)
                    if(!value.isNaN())  // found
                        return value
                    textViews.add(view)
                } else {
                    Log.d(LOG_ID, "Found derived TextView: ${view.javaClass.name} with value '${view.text}'")
                    val value = parseTextView(view, isIobCob, regex, needsUnit)
                    if(!value.isNaN())  // found
                        return value
                    derivedTextViews.add(view)
                }
            }
            is ViewGroup -> {
                for (i in 0 until view.childCount) {
                    val value = findTextViews(view.getChildAt(i), textViews, derivedTextViews, isIobCob, regex, needsUnit)
                    if(!value.isNaN())  // found
                        return value
                }
            }
        }
        return Float.NaN
    }

    private fun validGlucoseValue(value: Float): Boolean {
        val mgVal = if (GlucoDataUtils.isMmolValue(value)) GlucoDataUtils.mmolToMg(value).toInt() else value.toInt()
        if(mgVal >= Constants.GLUCOSE_MIN_VALUE && mgVal <= Constants.GLUCOSE_MAX_VALUE) {
            if(ReceiveData.getElapsedTimeMinute(RoundingMode.HALF_UP) > 0) {
                val delta = (mgVal - ReceiveData.rawValue).toFloat() / ReceiveData.getElapsedTimeMinute(RoundingMode.HALF_UP)
                // In out-of-sync mode, allow larger delta values since sensor was out of reach
                val maxDelta = when {
                    isOutOfSync -> 100F  // larger tolerance during out-of-sync recovery
                    updateOnlyChangedValue -> 10F
                    else -> 40F
                }
                if(abs(delta) > maxDelta) {
                    Log.i(LOG_ID, "Ignoring value notification with delta: $delta (max: $maxDelta)")
                    return false
                }
            }
            return GlucoDataUtils.isGlucoseValid(value)
        }
        return false
    }

    private fun handleGlucoseValue(glucoseValue: Float, rate: Float, sbn: StatusBarNotification) {
        Log.i(LOG_ID, "Extracted glucose value: $glucoseValue and rate $rate from time: ${Utils.getUiTimeStamp(sbn.postTime)} - outOfSync: $isOutOfSync (channel=${sbn.notification.channelId})")
        if(updateOnlyChangedValue && glucoseValue == lastValue) {
            Log.i(LOG_ID, "Ignoring value notification with same value: $glucoseValue")
        } else if (validGlucoseValue(glucoseValue)) {
            stopWaitThread()
            receivedNotifications.clear()
            lastValueChanged = lastValue != glucoseValue
            lastNewValueTime = sbn.postTime
            lastValueNotificationKey = sbn.key
            lastValue = glucoseValue
            val glucoExtras = Bundle()
            glucoExtras.putString(ReceiveData.SERIAL, PackageUtils.getAppName(applicationContext, sbn.packageName))
            glucoExtras.putLong(ReceiveData.TIME, sbn.postTime)
            if (GlucoDataUtils.isMmolValue(glucoseValue)) {
                glucoExtras.putInt(ReceiveData.MGDL, GlucoDataUtils.mmolToMg(glucoseValue).toInt())
                glucoExtras.putFloat(ReceiveData.GLUCOSECUSTOM, glucoseValue)
            } else {
                glucoExtras.putInt(ReceiveData.MGDL, glucoseValue.toInt())
            }
            // getting the trendline is pretty difficult. NaN here just means no trendline
            glucoExtras.putFloat(ReceiveData.RATE, rate)
            glucoExtras.putInt(ReceiveData.ALARM, 0)
            ReceiveData.handleIntent(applicationContext, DataSource.NOTIFICATION, glucoExtras)
            SourceStateData.setState(DataSource.NOTIFICATION, SourceState.NONE)
            
            // Deactivate out-of-sync mode only when value has changed and was successfully processed
            if(isOutOfSync && lastValueChanged) {
                Log.i(LOG_ID, "Value changed detected in out-of-sync mode - deactivating out-of-sync")
                isOutOfSync = false
            }
            
            if(sbn.isOngoing && !hasOngoingNotification(sbn.packageName)) {
                Log.i(LOG_ID, "Valid glucose value received with ongoing notification from ${sbn.packageName}")
                onGoingNotificationPackage = sbn.packageName
            }
        } else {
            SourceStateData.setError(
                DataSource.NOTIFICATION,
                applicationContext.resources.getString(R.string.invalid_glucose_value, glucoseValue.toString())
            )
        }
    }

    private fun handleIobCobValue(iobValue: Float, cobValue: Float, time: Long) {
        val diffValueTime = (time - lastIobNotificationTime)/1000 //seconds
        if(iobValue.isNaN() && cobValue.isNaN())
            return
        if(iobValue == ReceiveData.iob && cobValue == ReceiveData.cob && diffValueTime <= 250) {
            Log.i(LOG_ID, "Ignoring IOB/COB notification with same value: IOB=$iobValue, COB=$cobValue - diff: $diffValueTime")
            return
        }
        Log.i(LOG_ID, "Extracted iob value: $iobValue, cob value: $cobValue from time: ${Utils.getUiTimeStamp(time)} - diff: $diffValueTime")
        lastIobNotificationTime = time
        val glucoExtras = Bundle()
        glucoExtras.putLong(ReceiveData.IOBCOB_TIME, time)
        glucoExtras.putFloat(ReceiveData.IOB, iobValue)
        glucoExtras.putFloat(ReceiveData.COB, cobValue)

        ReceiveData.handleIobCob(applicationContext, DataSource.NOTIFICATION_IOB, glucoExtras)
        SourceStateData.setState(DataSource.NOTIFICATION_IOB, SourceState.NONE)
    }
}