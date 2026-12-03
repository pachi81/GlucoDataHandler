package de.michelinside.glucodatahandler.common

import android.util.Log as AndroidLog
import de.michelinside.glucodatahandler.common.receiver.NotificationReceiver
import de.michelinside.glucodatahandler.common.utils.Log
import de.michelinside.glucodatahandler.common.utils.Utils
import io.mockk.every
import io.mockk.mockkStatic
import org.junit.Assert
import org.junit.Before
import org.junit.Test

class RegexUnitTests {
    private fun getFloatFromRegex(regexVal: String, input: String, valueAtStart: Boolean = false): Float? {
        val regex = regexVal.toRegex(RegexOption.IGNORE_CASE)
        return Utils.parseRegexGroupValues(input, regex, valueAtStart)?.get(1)?.toFloatOrNull()
    }

    private fun testRegexValues(regexVal: String, validValues: Map<String, Float>, invalidValues: List<String>) {
        validValues.forEach { (value, expected) ->
            Assert.assertEquals(
                "Value '$value' with regex '$regexVal'",
                expected,
                getFloatFromRegex(regexVal, value)
            )
        }

        invalidValues.forEach { value ->
            Assert.assertNull(
                "Value '$value' with regex '$regexVal'",
                getFloatFromRegex(regexVal, value)
            )
        }
    }

    @Before
    fun setup() {
        mockkStatic(AndroidLog::class)
        every { AndroidLog.v(any(), any()) } returns 0
        every { AndroidLog.d(any(), any()) } returns 0
        every { AndroidLog.i(any(), any()) } returns 0
        every { AndroidLog.w(any(), any<String>()) } returns 0
        every { AndroidLog.e(any(), any()) } returns 0

        mockkStatic(Log::class)
        every { Log.v(any(), any()) } returns 0
        every { Log.d(any(), any()) } returns 0
        every { Log.i(any(), any()) } returns 0
        every { Log.w(any(), any()) } returns 0
        every { Log.e(any(), any()) } returns 0
    }

    @Test
    fun testGlucoseRegex() {
        val validValues = mapOf(
            "123" to 123F,
            "123.4" to 123.4F,
            "123 mg/dl" to 123F,
            "123 mg/dL" to 123F,
            "123.4 mmol/L" to 123.4F,
            "12,3 mmol/l" to 12.3F, // Comma pre-processed
            "Value: 45.6" to 45.6F,
            "89" to 89F,
            "5.0" to 5.0F,
            "5" to 5F, // Single digit
            "Time: 12:30 Value: 140" to 140F, // Should get 140
            "123.0" to 123F, // Matches 123, trailing dot ignored by toFloatOrNull
            "Timestamp 10:30 Glucose 10.1 Other 12345" to 10.1F,
            "Value is 6,5 mmol/l at 14:45" to 6.5F, // Comma pre-processed
            "65 mg/dl" to 65F,
            "100 mg" to 100F,
            "5,7" to 5.7F,
            "3.9" to 3.9F,
            "14.1 mmol/l" to 14.1F,
            "23 mmol" to 23F,
            "55 →" to 55F
        )

        val invalidValues = listOf(
            "",
            "abc",
            "12bc",
            "bc12",
            "21:45",   // timestamp should be ignored
            "123.456",
            "Value: 45.67",
            "BG:200", // Assumes no digit/colon before '200' if 'BG:' is the prefix
            "Time: 12:30", // Should not match 12 or 30
            "12:30",       // Should not match 12 or 30
            "ID:12345",      // Avoids longer numbers
            "Sensor7",
            "08:00",
            "Next check at 09:15",
            "No value here",
            "123abc",
            "432mg",
            "high",
            "4.1234 U",
            "4,1U",
            "12.324"
        )

        testRegexValues(NotificationReceiver.defaultGlucoseRegex, validValues, invalidValues)

        validValues.forEach { (value, _) ->
            Assert.assertNull(
                "Value '$value' with cob regex '${NotificationReceiver.defaultCobRegex}'",
                getFloatFromRegex(NotificationReceiver.defaultCobRegex, value)
            )
            Assert.assertNull(
                "Value '$value' with IOB regex '${NotificationReceiver.defaultIobRegex}'",
                getFloatFromRegex(NotificationReceiver.defaultIobRegex, value)
            )
        }
    }

    @Test
    fun testIobRegex() {
        val validValues = mutableMapOf(
            "IOB: 123 U" to 123F,
            "IOB: 123.4 U" to 123.4F,
            "IOB: 123.45 E" to 123.45F,
            "123 U" to 123F,
            "123.4 j" to 123.4F,
            "IOB: 4.1234 U" to 4.1234F,
            "IOB: 4,1 U" to 4.1F,
            "IOB: 12.0U" to 12.0F,
            "IOB: 0,0U" to 0.0F,
            "4U" to 4F,
            "4,12 U" to 4.12F,
            "4.123 E" to 4.123F,
            "4 j" to 4F,
            "4.123 IE" to 4.123F
        )

        val invalidValues = listOf(
            "",
            "abc",
            "12bc",
            "bc12",
            "21:45",
            "423",
            "43.4",
            "123 mg/dl",
            "123.4 mmol/l",
            "IOB: 4.1234",
            "IOB: 4,1",
            "IOB: 12.0",
            "IOB: 10:23",
            "4g",
            "5 G",
            "4.123 EU",
            "11.6 mmol",
            "123 mg/dl",
            "1.01 IE/h"
        )

        testRegexValues(NotificationReceiver.defaultIobRegex, validValues, invalidValues)
    }

    @Test
    fun testMinimedIobRegex() {
        val validValues = mutableMapOf(
            "IOB: 123 U" to 123F,
            "IOB: 123.4 U" to 123.4F,
            "IOB: 123.45 E" to 123.45F,
            "123 U" to 123F,
            "123.4 j" to 123.4F,
            "IOB: 4.1234 U" to 4.1234F,
            "IOB: 4,1 U" to 4.1F,
            "IOB: 12.0U" to 12.0F,
            "IOB: 0,0U" to 0.0F,
            "4U" to 4F,
            "4,12 U" to 4.12F,
            "4.123 Ü" to 4.123F,
            "4.123 ä" to 4.123F,
            "4 j" to 4F
        )

        val invalidValues = listOf(
            "",
            "abc",
            "12bc",
            "bc12",
            "21:45",
            "423",
            "43.4",
            "123 mg/dl",
            "123.4 mmol/l",
            "IOB: 4.1234",
            "IOB: 4,1",
            "IOB: 12.0",
            "IOB: 10:23",
            "4.123 EU",
            "11.6 mmol",
            "123 mg/dl"
        )
        testRegexValues(NotificationReceiver.minimedIobRegex, validValues, invalidValues)
    }


    @Test
    fun testCobRegex() {
        val validValues = mapOf(
            "COB: 12 g" to 12F,
            "COB: 3g" to 3F,
            "COB: 0 g" to 0F,
            "5 G" to 5F,
            "4g" to 4F,
        )

        val invalidValues = listOf(
            "abc",
            "COB: 12",
            "COB: 10:23",
            "4.983 U",
            "123",
            "11.6 mmol",
            "123 mg/dl"
        )
        testRegexValues(NotificationReceiver.defaultCobRegex, validValues, invalidValues)

    }


    @Test
    fun testRegexWithUnit() {

        val regex = NotificationReceiver.defaultGlucoseRegex
        val cobRegex = NotificationReceiver.defaultCobRegex
        val iobRegex = NotificationReceiver.defaultIobRegex

        val validValues = mapOf(
            "123 mg/dl" to 123F,
            "123 mg/dL" to 123F,
            "123.4 mmol/L" to 123.4F,
            "12,3 mmol/l" to 12.3F, // Comma pre-processed
            "Value is 6,5 mmol/l at 14:45" to 6.5F, // Comma pre-processed
            "65 mg/dl" to 65F,
            "100 mg" to 100F,
            "14.1 mmol/l" to 14.1F,
            "23 mmol" to 23F,
            " 11.6 mmol/L " to 11.6F
        )

        validValues.forEach { (value, expected) ->
            Assert.assertTrue(value.lowercase().contains("mmol") || value.lowercase().contains("mg"))
            Assert.assertEquals(
                "Value '$value' with regex '$regex'",
                expected,
                getFloatFromRegex(regex, value)
            )
            Assert.assertNull(
                "Value '$value' with cob regex '$cobRegex'",
                getFloatFromRegex(cobRegex, value)
            )
            Assert.assertNull(
                "Value '$value' with IOB regex '$iobRegex'",
                getFloatFromRegex(iobRegex, value)
            )
        }
    }

    @Test
    fun testValueAtStart() {
        val regex = NotificationReceiver.defaultGlucoseRegex.toRegex(RegexOption.IGNORE_CASE)
        val validValue = "50 mg/dl"
        val invalidValue = "Unter 50 mg/dl"

        Assert.assertNotNull(Utils.parseRegexGroupValues(validValue, regex, valueAtStart = true))
        Assert.assertNull(Utils.parseRegexGroupValues(invalidValue, regex, valueAtStart = true))
        Assert.assertNotNull(Utils.parseRegexGroupValues(invalidValue, regex, valueAtStart = false))

        Assert.assertEquals(
            "Value '$validValue' with regex '${NotificationReceiver.defaultGlucoseRegex}'",
            50f,
            getFloatFromRegex(NotificationReceiver.defaultGlucoseRegex, validValue, valueAtStart = true)
        )
        Assert.assertNull(
            "Value '$invalidValue' with regex '${NotificationReceiver.defaultGlucoseRegex}'",
            getFloatFromRegex(NotificationReceiver.defaultGlucoseRegex, invalidValue, valueAtStart = true)
        )
        Assert.assertEquals(
            "Value '$invalidValue' with regex '${NotificationReceiver.defaultGlucoseRegex}'",
            50f,
            getFloatFromRegex(NotificationReceiver.defaultGlucoseRegex, invalidValue, valueAtStart = false)
        )
    }

}