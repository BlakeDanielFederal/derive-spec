package io.conduit.common;

/**
 * An error that the legacy Rails code raises and never rescues (typically a NoMethodError on a
 * nil record), so legacy answers 500. The port throws it at the same point, after the same
 * writes, and lets it reach the container's error handling, which answers 500 as well.
 */
public class LegacyServerError extends RuntimeException {

    public LegacyServerError(String message) {
        super(message);
    }

    /** Legacy {@code NoMethodError: undefined method `<method>' for nil}. */
    public static LegacyServerError nilReceiver(String method) {
        return new LegacyServerError("undefined method `" + method + "' for nil");
    }
}
