package io.conduit.api.config;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.bind.DefaultValue;

/**
 * Application settings, bound from {@code conduit.*} and validated at startup: binding fails (and
 * the application does not start) when the signing secret is blank or shorter than 256 bits.
 *
 * @param jwt token signing settings
 * @param cors allowed cross-origin settings
 * @param seed demo seed settings (only read by the dev/test seed runner)
 */
@ConfigurationProperties("conduit")
public record ConduitProperties(Jwt jwt, @DefaultValue Cors cors, @DefaultValue Seed seed) {

  /** Minimum HS256 key size: 256 bits. */
  public static final int MIN_SECRET_BYTES = 32;

  public ConduitProperties {
    if (jwt == null) {
      throw new IllegalArgumentException("conduit.jwt.secret must be set");
    }
  }

  /**
   * @param secret HS256 signing secret, at least 32 bytes (UTF-8)
   * @param tokenLifetime how long an issued token stays valid (legacy: 48 hours)
   */
  public record Jwt(String secret, @DefaultValue("48h") Duration tokenLifetime) {
    public Jwt {
      if (secret == null || secret.isBlank()) {
        throw new IllegalArgumentException("conduit.jwt.secret must be set");
      }
      if (secret.getBytes(StandardCharsets.UTF_8).length < MIN_SECRET_BYTES) {
        throw new IllegalArgumentException(
            "conduit.jwt.secret must be at least 256 bits (" + MIN_SECRET_BYTES + " bytes)");
      }
      if (tokenLifetime == null || tokenLifetime.isNegative() || tokenLifetime.isZero()) {
        throw new IllegalArgumentException("conduit.jwt.token-lifetime must be positive");
      }
    }

    public byte[] secretBytes() {
      return secret.getBytes(StandardCharsets.UTF_8);
    }

    @Override
    public String toString() {
      return "Jwt[secret=<redacted>, tokenLifetime=" + tokenLifetime + "]";
    }
  }

  /**
   * @param allowedOrigins origins allowed to call the API from a browser; empty means none
   */
  public record Cors(@DefaultValue List<String> allowedOrigins) {}

  /**
   * @param password shared password of the demo users; set only in dev and test
   */
  public record Seed(String password) {
    @Override
    public String toString() {
      return "Seed[password=<redacted>]";
    }
  }
}
