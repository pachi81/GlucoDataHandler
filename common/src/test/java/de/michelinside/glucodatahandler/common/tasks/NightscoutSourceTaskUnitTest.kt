package de.michelinside.glucodatahandler.common.tasks

import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Test

class NightscoutSourceTaskUnitTest {

    @Test
    fun sensorStartTime_usesLaterEvent() {
        assertEquals(2000L, NightscoutSourceTask.parseSensorStartTime(JSONObject(
            """{"sage":{"Sensor Start":{"found":true,"treatmentDate":1000},"Sensor Change":{"found":true,"treatmentDate":2000},"min":"Sensor Change"}}""")))
        assertEquals(3000L, NightscoutSourceTask.parseSensorStartTime(JSONObject(
            """{"sage":{"Sensor Start":{"found":true,"treatmentDate":3000},"Sensor Change":{"found":true,"treatmentDate":2000},"min":"Sensor Start"}}""")))
    }

    @Test
    fun sensorStartTime_ignoresEventNotFound() {
        assertEquals(1000L, NightscoutSourceTask.parseSensorStartTime(JSONObject(
            """{"sage":{"Sensor Start":{"found":true,"treatmentDate":1000},"Sensor Change":{"found":false,"treatmentDate":2000}}}""")))
        assertEquals(0L, NightscoutSourceTask.parseSensorStartTime(JSONObject(
            """{"sage":{"Sensor Start":{"found":false},"Sensor Change":{"found":false}}}""")))
    }

    @Test
    fun cannulaStartTime() {
        assertEquals(1700000000000L, NightscoutSourceTask.parseCannulaStartTime(JSONObject(
            """{"cage":{"found":true,"treatmentDate":1700000000000,"age":10}}""")))
        assertEquals(0L, NightscoutSourceTask.parseCannulaStartTime(JSONObject(
            """{"cage":{"found":false,"treatmentDate":null}}""")))
    }

    @Test
    fun missingOrInvalidData() {
        assertEquals(0L, NightscoutSourceTask.parseSensorStartTime(JSONObject("{}")))
        assertEquals(0L, NightscoutSourceTask.parseCannulaStartTime(JSONObject("{}")))
        assertEquals(0L, NightscoutSourceTask.parseCannulaStartTime(JSONObject(
            """{"cage":{"found":true,"treatmentDate":"yesterday"}}""")))
    }
}
