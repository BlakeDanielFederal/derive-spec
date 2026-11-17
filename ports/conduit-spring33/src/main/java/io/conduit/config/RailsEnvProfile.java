package io.conduit.config;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.env.EnvironmentPostProcessor;
import org.springframework.core.Ordered;
import org.springframework.core.env.ConfigurableEnvironment;
import org.springframework.core.env.MapPropertySource;

import java.util.Map;

/**
 * RULE-083: an explicitly configured RAILS_ENV selects the matching profile (development ->
 * {@code dev}, test -> {@code test}, production -> the default profile), unless profiles were
 * chosen some other way (spring.profiles.active / @ActiveProfiles), which win.
 *
 * <p>Deliberate deviation (operator decision): with RAILS_ENV unset the port runs its default,
 * production-like profile; legacy Puma falls back to development.
 *
 * <p>Runs before the config-data processor so the profile-specific files are loaded.
 */
public class RailsEnvProfile implements EnvironmentPostProcessor, Ordered {

    static final String SOURCE = "railsEnvProfile";

    @Override
    public void postProcessEnvironment(ConfigurableEnvironment environment, SpringApplication application) {
        String railsEnv = environment.getProperty("RAILS_ENV");
        if (railsEnv == null || environment.getActiveProfiles().length > 0
                || environment.containsProperty("spring.profiles.active")) {
            return;
        }
        String profile = profileFor(railsEnv);
        if (profile != null) {
            environment.getPropertySources().addLast(
                    new MapPropertySource(SOURCE, Map.of("spring.profiles.active", profile)));
        }
    }

    /** The Spring profile for a Rails environment name; null for production (default profile). */
    static String profileFor(String railsEnv) {
        return switch (railsEnv.trim()) {
            case "development" -> "dev";
            case "test" -> "test";
            default -> null;
        };
    }

    @Override
    public int getOrder() {
        // Before ConfigDataEnvironmentPostProcessor (HIGHEST_PRECEDENCE + 10).
        return Ordered.HIGHEST_PRECEDENCE + 5;
    }
}
