package io.conduit.api;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

/** Conduit API server. */
@SpringBootApplication(scanBasePackages = {"io.conduit.api", "io.conduit.persistence.config"})
@ConfigurationPropertiesScan
public class ConduitApplication {

  public static void main(String[] args) {
    SpringApplication.run(ConduitApplication.class, args);
  }
}
