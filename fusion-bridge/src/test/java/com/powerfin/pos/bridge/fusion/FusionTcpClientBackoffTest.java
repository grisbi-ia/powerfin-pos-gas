package com.powerfin.pos.bridge.fusion;

import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

/**
 * Backoff de reconexión del TCP con el Wayne.
 *
 * Regresión real (NEOGUAYAS Naranjal, 2026-12-06 04:00): el cálculo era
 * {@code (long) Math.pow(2, attempts) * 5_000L} y la multiplicación desbordaba
 * un {@code long} en el intento ~55 → delay **negativo** →
 * {@code vertx.setTimer()} lanzaba "Cannot schedule a timer with delay < 1 ms"
 * y el bucle de reconexión moría para siempre. El POS mostró "Sin conexión con
 * Fusion Bridge" durante 18 h con el surtidor encendido y alcanzable.
 */
class FusionTcpClientBackoffTest {

    @Test
    void firstAttemptWaitsTheBaseDelay() {
        assertEquals(5_000L, FusionTcpClient.reconnectDelayMs(0));
    }

    @Test
    void backoffGrowsExponentially() {
        assertEquals(10_000L, FusionTcpClient.reconnectDelayMs(1));
        assertEquals(20_000L, FusionTcpClient.reconnectDelayMs(2));
        assertEquals(40_000L, FusionTcpClient.reconnectDelayMs(3));
    }

    @Test
    void clampsToTheMaximum() {
        assertEquals(60_000L, FusionTcpClient.reconnectDelayMs(4));
        assertEquals(60_000L, FusionTcpClient.reconnectDelayMs(20));
    }

    @Test
    void neverOverflowsAtHighAttempts() {
        // El caso que rompía producción: intento 55 y más allá.
        for (int attempts : new int[]{55, 56, 64, 1_000, Integer.MAX_VALUE}) {
            long delay = FusionTcpClient.reconnectDelayMs(attempts);
            assertEquals(60_000L, delay, "attempt " + attempts);
            assertTrue(delay > 0, "delay must be schedulable (attempt " + attempts + ")");
        }
    }

    @Test
    void negativeAttemptsAreTreatedAsZero() {
        assertEquals(5_000L, FusionTcpClient.reconnectDelayMs(-1));
    }
}
