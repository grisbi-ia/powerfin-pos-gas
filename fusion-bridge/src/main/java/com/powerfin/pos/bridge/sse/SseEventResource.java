package com.powerfin.pos.bridge.sse;

import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

import com.powerfin.pos.bridge.fusion.FusionTcpClient;

import io.quarkus.logging.Log;
import io.quarkus.scheduler.Scheduled;
import io.smallrye.mutiny.subscription.Cancellable;
import jakarta.ws.rs.GET;
import jakarta.ws.rs.Path;
import jakarta.ws.rs.Produces;
import jakarta.ws.rs.core.Context;
import jakarta.ws.rs.core.MediaType;
import jakarta.ws.rs.sse.Sse;
import jakarta.ws.rs.sse.SseEventSink;

/**
 * SSE stream of pump events for the POS clients.
 *
 * <p>Every browser connection used to be subscribed to the {@link StationEventBus}
 * permanently: the subscription was never cancelled when the client disconnected,
 * so each {@code EventSource} reconnect (the browser retries every ~3s while the
 * network is down, and every page reload opens a new one) leaked one
 * {@link SseEventSink} holding the whole RESTEasy request context
 * ({@code RoutingContext}, {@code Http1xServerConnection}, headers...).
 * Over weeks that filled the 256 MB heap and the bridge died with
 * {@code OutOfMemoryError}, leaving a process alive but with a dead event loop.
 * Observed in production (2026-11-21): 35.516 leaked server connections.
 *
 * <p>The fix keeps one registry of live sinks, cancels the bus subscription as
 * soon as a sink is closed or a write fails, sends a heartbeat so dead clients
 * are noticed promptly, and exposes the live count for monitoring.
 */
@Path("/api/events")
public class SseEventResource {

    /** How often a heartbeat is pushed to force detection of dead sinks. */
    private static final String HEARTBEAT_EVERY = "30s";

    /** A live SSE client: the sink plus the bus subscription it opened. */
    private record Client(Sse sse, Cancellable subscription) {}

    private final StationEventBus eventBus;
    private final FusionTcpClient tcpClient;

    /** Live sink → client registration. Bounded by the number of live clients. */
    private final Map<SseEventSink, Client> clients = new ConcurrentHashMap<>();

    public SseEventResource(StationEventBus eventBus, FusionTcpClient tcpClient) {
        this.eventBus = eventBus;
        this.tcpClient = tcpClient;
    }

    @GET
    @Produces(MediaType.SERVER_SENT_EVENTS)
    public void stream(@Context SseEventSink sink, @Context Sse sse) {
        if (sink == null || sse == null) return;

        // Initial connection status
        send(sink, sse, "INIT", "{\"fusionConnected\":" + tcpClient.isConnected() + "}");

        // Subscribe this client to the bus; kept so it can be cancelled on close
        Cancellable subscription = eventBus.getEventStream().subscribe().with(
            event -> send(sink, sse, event.eventType(), event.jsonData()),
            failure -> {
                Log.error("SSE stream error", failure);
                unregister(sink);
            }
        );

        Client previous = clients.put(sink, new Client(sse, subscription));
        if (previous != null) previous.subscription().cancel();

        // The peer may already be gone by the time we registered it
        if (sink.isClosed()) unregister(sink);
    }

    /** Number of live SSE clients (useful for health/monitoring). */
    public int activeStreams() {
        return clients.size();
    }

    /**
     * Drops closed sinks and pings the rest.
     *
     * <p>RESTEasy reports a disconnect asynchronously: a sink can stay "open"
     * from our side long after the browser left. The heartbeat makes the dead
     * ones fail fast, and the closed check reclaims the rest. Without this the
     * registry would still grow for clients whose async send failed silently.
     */
    @Scheduled(every = HEARTBEAT_EVERY)
    void sweepAndHeartbeat() {
        clients.forEach((sink, client) -> {
            if (sink.isClosed()) {
                unregister(sink);
                return;
            }
            sink.send(client.sse().newEventBuilder().name("PING").data("{}").build())
                .exceptionally(error -> {
                    unregister(sink);
                    return null;
                });
        });
        Log.debugf("SSE clients activos: %d", clients.size());
    }

    private void unregister(SseEventSink sink) {
        Client client = clients.remove(sink);
        if (client != null) client.subscription().cancel();
    }

    private void send(SseEventSink sink, Sse sse, String name, String data) {
        if (sink.isClosed()) {
            unregister(sink);
            return;
        }
        sink.send(sse.newEventBuilder().name(name).data(data).build())
            .exceptionally(error -> {
                unregister(sink);
                return null;
            });
    }
}
