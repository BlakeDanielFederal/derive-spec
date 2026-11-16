package io.conduit.config;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Configuration;

import java.time.Duration;

/**
 * The resolved server defaults of legacy config/puma.rb (RULE-082/083/084), as they apply to this
 * process: {@code environment} (RAILS_ENV, else the active profile), {@code workerTimeout}
 * (3600 s when the environment is development, otherwise absent so the server default governs).
 * Port, threads and pidfile are applied through server.port, server.tomcat.threads.* and
 * spring.pid.file in application.yml.
 */
@Configuration
@EnableConfigurationProperties(ServerDefaults.Properties.class)
public class ServerDefaults {

    @ConfigurationProperties(prefix = "conduit.server")
    public record Properties(String environment, Duration workerTimeout) {
    }
}
