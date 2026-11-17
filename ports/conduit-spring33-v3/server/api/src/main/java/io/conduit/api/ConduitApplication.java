package io.conduit.api;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

/** The Conduit API. Scans io.conduit so the persistence module's configuration is found. */
@SpringBootApplication(scanBasePackages = "io.conduit")
public class ConduitApplication {

  public static void main(String[] args) {
    SpringApplication.run(ConduitApplication.class, args);
  }
}
