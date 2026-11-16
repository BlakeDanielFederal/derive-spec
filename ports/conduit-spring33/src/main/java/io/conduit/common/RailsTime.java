package io.conduit.common;

import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;

/** Rails' JSON encoding of a UTC timestamp: ISO-8601 with milliseconds and Z ("2026-11-16T04:28:14.034Z"). */
public final class RailsTime {

    private static final DateTimeFormatter JSON = DateTimeFormatter.ofPattern("yyyy-MM-dd'T'HH:mm:ss.SSS'Z'");

    private RailsTime() {
    }

    public static String json(LocalDateTime utc) {
        return utc == null ? null : JSON.format(utc);
    }
}
