package io.conduit.api.config;

import jakarta.validation.Valid;
import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.bind.DefaultValue;
import org.springframework.validation.annotation.Validated;

/**
 * Application settings ({@code conduit.*}), validated at startup: the context fails to start when
 * the token signing secret is blank or shorter than 256 bits.
 *
 * @param secret HS256 signing secret, at least 32 bytes (set CONDUIT_SECRET in production)
 * @param tokenLifetime lifetime of issued tokens (legacy: 48 hours)
 * @param passwordCost BCrypt cost factor for password digests
 * @param cors CORS settings (legacy has none; empty means no cross-origin access)
 * @param seed demo seed settings, read only by the dev/test seed runner
 */
@Validated
@ConfigurationProperties("conduit")
public record ConduitProperties(
    @NotBlank String secret,
    @DefaultValue("48h") Duration tokenLifetime,
    @DefaultValue("12") @Min(4) @Max(31) int passwordCost,
    @Valid @DefaultValue Cors cors,
    @Valid @DefaultValue Seed seed) {

  /** Minimum signing-secret length for HS256: 256 bits. */
  public static final int MIN_SECRET_BYTES = 32;

  @AssertTrue(message = "conduit.secret must be at least 256 bits (32 bytes) long")
  public boolean isSecretLongEnough() {
    return secret == null || secret.getBytes(StandardCharsets.UTF_8).length >= MIN_SECRET_BYTES;
  }

  /** CORS settings. */
  public record Cors(@DefaultValue List<String> allowedOrigins) {}

  /** Demo seed settings: the shared password of the demo users (dev/test configuration only). */
  public record Seed(String password) {}
}
