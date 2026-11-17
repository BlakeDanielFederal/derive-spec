package io.conduit.config;

import io.conduit.common.Deprecations;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.WebApplicationType;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.core.env.Environment;

import java.util.List;

/**
 * Child-process probe for the production logging tests (RULE-076/078/079): boots a bare
 * SpringApplication with the real application.yml (default profile) - so logging is configured
 * exactly as in production - writes a debug line, a request-tagged info line and a deprecation,
 * then exits. Run by {@link ProductionLoggingTest} in its own JVM so the test JVM's logging is not
 * reconfigured.
 */
public final class LogProbe {

    public static final String DEBUG_LINE = "probe-debug-line";
    public static final String INFO_LINE = "probe-info-line";
    public static final String DEPRECATION = "probe-deprecated-api";
    public static final String REQUEST_ID = "probe-req-42";

    private LogProbe() {
    }

    public static void main(String[] args) {
        SpringApplication app = new SpringApplication(LogProbe.class);
        app.setWebApplicationType(WebApplicationType.NONE);
        app.setBannerMode(org.springframework.boot.Banner.Mode.OFF);
        try (ConfigurableApplicationContext ctx = app.run(args)) {
            Environment env = ctx.getEnvironment();
            Logger log = LoggerFactory.getLogger("io.conduit.probe");
            log.debug(DEBUG_LINE);
            MDC.put("request_id", REQUEST_ID);
            log.info(INFO_LINE);
            MDC.remove("request_id");
            new Deprecations(env.getProperty("conduit.deprecation.behavior"),
                    env.getProperty("conduit.deprecation.disallowed-behavior"), List.of())
                    .warn(DEPRECATION);
        }
    }
}
