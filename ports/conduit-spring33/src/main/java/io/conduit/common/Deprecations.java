package io.conduit.common;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import java.io.PrintStream;
import java.util.List;

/**
 * ActiveSupport::Deprecation as each environment configures it:
 * <ul>
 *   <li>production (RULE-078): {@code silence} - nothing is reported;</li>
 *   <li>development (RULE-075): {@code log} - written to the log at warn level;</li>
 *   <li>test (RULE-081): {@code stderr} - printed to standard error.</li>
 * </ul>
 * A deprecation whose message matches an entry of {@code conduit.deprecation.disallowed} gets
 * {@code disallowed-behavior} ({@code raise}) instead; the list is empty in every environment,
 * so nothing is ever raised.
 */
@Component
public class Deprecations {

    private static final Logger log = LoggerFactory.getLogger("io.conduit.deprecation");

    private final String behavior;
    private final String disallowedBehavior;
    private final List<String> disallowed;
    private final PrintStream stderr;

    @Autowired
    public Deprecations(@Value("${conduit.deprecation.behavior:log}") String behavior,
                        @Value("${conduit.deprecation.disallowed-behavior:raise}") String disallowedBehavior,
                        @Value("${conduit.deprecation.disallowed:}") List<String> disallowed) {
        this(behavior, disallowedBehavior, disallowed, null);
    }

    Deprecations(String behavior, String disallowedBehavior, List<String> disallowed, PrintStream stderr) {
        this.behavior = behavior;
        this.disallowedBehavior = disallowedBehavior;
        this.disallowed = disallowed.stream().filter(s -> !s.isBlank()).toList();
        this.stderr = stderr;
    }

    public String behavior() {
        return behavior;
    }

    public List<String> disallowed() {
        return disallowed;
    }

    public void warn(String message) {
        String text = "DEPRECATION WARNING: " + message;
        boolean isDisallowed = disallowed.stream().anyMatch(message::contains);
        apply(isDisallowed ? disallowedBehavior : behavior, text);
    }

    private void apply(String how, String text) {
        switch (how) {
            case "silence" -> { }
            case "log" -> log.warn(text);
            case "stderr" -> (stderr != null ? stderr : System.err).println(text);
            case "raise" -> throw new DeprecationException(text);
            default -> throw new IllegalStateException("Unknown deprecation behavior " + how);
        }
    }

    /** Legacy ActiveSupport::DeprecationException. */
    public static class DeprecationException extends RuntimeException {
        public DeprecationException(String message) {
            super(message);
        }
    }
}
