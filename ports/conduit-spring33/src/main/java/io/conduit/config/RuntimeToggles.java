package io.conduit.config;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.env.EnvironmentPostProcessor;
import org.springframework.core.Ordered;
import org.springframework.core.env.ConfigurableEnvironment;
import org.springframework.core.env.MapPropertySource;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * Boot-time switches the legacy environment files compute from ENV and the file system, resolved
 * once when the application starts and exposed as {@code conduit.runtime.*} properties (lowest
 * precedence, so any explicit property wins):
 *
 * <ul>
 *   <li>RULE-059: {@code RAILS_SERVE_STATIC_FILES} present (non-blank) -> static files served in
 *       the default (production) profile.</li>
 *   <li>RULE-079: {@code RAILS_LOG_TO_STDOUT} present -> logs go to standard output instead of the
 *       log file.</li>
 *   <li>RULE-080: {@code CI} present -> the test profile loads everything at boot.</li>
 *   <li>RULE-074: {@code tmp/caching-dev.txt} exists at boot -> development uses an in-memory cache
 *       and serves static files with {@code Cache-Control: public, max-age=172800}; otherwise
 *       development uses the null cache.</li>
 *   <li>RULE-082/083: the resolved environment name and the development worker timeout.</li>
 * </ul>
 *
 * "Present" is Ruby's {@code String#present?}: set and not only whitespace.
 */
public class RuntimeToggles implements EnvironmentPostProcessor, Ordered {

    static final String SOURCE = "conduitRuntimeToggles";
    public static final String DEV_CACHING_MARKER = "tmp/caching-dev.txt";
    static final long DEV_STATIC_MAX_AGE_SECONDS = 2L * 86400;   // 2.days
    static final long DEV_WORKER_TIMEOUT_SECONDS = 3600;

    @Override
    public void postProcessEnvironment(ConfigurableEnvironment env, SpringApplication application) {
        Map<String, Object> props = new LinkedHashMap<>();
        boolean dev = hasProfile(env, "dev");

        boolean serveStatic = present(env.getProperty("RAILS_SERVE_STATIC_FILES"));
        props.put("conduit.runtime.serve-static-files", serveStatic);

        boolean stdout = present(env.getProperty("RAILS_LOG_TO_STDOUT"));
        props.put("conduit.runtime.log-to-stdout", stdout);
        props.put("conduit.runtime.console-log-threshold", stdout ? "TRACE" : "OFF");
        props.put("conduit.runtime.file-log-threshold", stdout ? "OFF" : "TRACE");

        boolean ci = present(env.getProperty("CI"));
        props.put("conduit.runtime.ci", ci);
        props.put("conduit.runtime.lazy-unless-ci", !ci);

        Path root = Path.of(env.getProperty("conduit.runtime.root", "."));
        boolean devCaching = dev && Files.exists(root.resolve(DEV_CACHING_MARKER));
        props.put("conduit.runtime.dev-caching", devCaching);
        if (dev) {
            props.put("spring.cache.type", devCaching ? "simple" : "none");
            if (devCaching) {
                props.put("spring.web.resources.cache.cachecontrol.max-age", DEV_STATIC_MAX_AGE_SECONDS + "s");
                props.put("spring.web.resources.cache.cachecontrol.cache-public", "true");
            }
        }

        String environmentName = resolvedEnvironment(env);
        props.put("conduit.server.environment", environmentName);
        if ("development".equals(environmentName)) {
            props.put("conduit.server.worker-timeout", DEV_WORKER_TIMEOUT_SECONDS + "s");
        }

        env.getPropertySources().addLast(new MapPropertySource(SOURCE, props));
    }

    /**
     * RAILS_ENV when it is set (even blank, like {@code ENV.fetch}); otherwise the environment the
     * active profile stands for. Deviation (operator decision): unset with no profile resolves to
     * production, where legacy Puma resolves to development.
     */
    static String resolvedEnvironment(ConfigurableEnvironment env) {
        String railsEnv = env.getProperty("RAILS_ENV");
        if (railsEnv != null) {
            return railsEnv;
        }
        if (hasProfile(env, "dev")) {
            return "development";
        }
        if (hasProfile(env, "test")) {
            return "test";
        }
        return "production";
    }

    static boolean hasProfile(ConfigurableEnvironment env, String profile) {
        return Arrays.asList(env.getActiveProfiles()).contains(profile);
    }

    /** Ruby {@code present?} on an ENV value: not nil and not whitespace-only. */
    public static boolean present(String value) {
        return value != null && !value.isBlank();
    }

    @Override
    public int getOrder() {
        // After ConfigDataEnvironmentPostProcessor, so the active profiles are known.
        return Ordered.LOWEST_PRECEDENCE;
    }
}
