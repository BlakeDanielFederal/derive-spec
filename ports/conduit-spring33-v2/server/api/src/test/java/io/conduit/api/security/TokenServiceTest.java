package io.conduit.api.security;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.fasterxml.jackson.databind.ObjectMapper;
import io.conduit.api.config.ConduitProperties;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtException;
import org.springframework.security.oauth2.jwt.JwtValidationException;

/** RULE-047 signing, RULE-048 lifetime and RULE-006 verification of issued tokens. */
class TokenServiceTest {

  static final String SECRET = "token-test-signing-secret-0123456789abcdef";
  static final Instant NOW = Instant.parse("2026-11-17T10:15:30.700Z");

  final JwtConfig config = new JwtConfig();
  final ConduitProperties properties = properties(SECRET);
  final JwtDecoder decoder = config.jwtDecoder(properties);
  final TokenService tokens =
      new TokenService(config.jwtEncoder(properties), properties, Clock.fixed(NOW, ZoneOffset.UTC));

  static ConduitProperties properties(String secret) {
    return new ConduitProperties(
        secret,
        Duration.ofHours(48),
        4,
        new ConduitProperties.Cors(List.of()),
        new ConduitProperties.Seed(null));
  }

  @Test
  void tokenCarriesUserIdAndIsSignedHs256WithTheSecret() throws Exception {
    String token = tokens.issue(42L);
    Jwt jwt = decoder.decode(token);
    assertThat(jwt.getHeaders()).containsEntry("alg", "HS256");
    assertThat(jwt.<Object>getClaim("user_id")).isEqualTo(42L);
    // The signed payload carries exactly these two claims (the decoder derives an iat on read).
    String payload =
        new String(java.util.Base64.getUrlDecoder().decode(token.split("\\.")[1]), UTF_8);
    assertThat(new ObjectMapper().readTree(payload).fieldNames())
        .toIterable()
        .containsExactlyInAnyOrder("user_id", "exp");
  }

  @Test
  void tokenDoesNotVerifyAgainstAnotherSecret() {
    String token = tokens.issue(42L);
    JwtDecoder other = config.jwtDecoder(properties("another-signing-secret-0123456789abcdef!!"));
    assertThatThrownBy(() -> other.decode(token)).isInstanceOf(JwtException.class);
  }

  @Test
  void tamperedSignatureIsRejected() {
    String token = tokens.issue(42L);
    assertThatThrownBy(() -> decoder.decode(token + "x")).isInstanceOf(JwtException.class);
    assertThatThrownBy(() -> decoder.decode("not.a.jwt")).isInstanceOf(JwtException.class);
  }

  @Test
  void defaultExpiryIs48HoursInWholeEpochSeconds() {
    Jwt jwt = decoderAt(NOW).decode(tokens.issue(42L));
    assertThat(jwt.getExpiresAt()).isEqualTo(Instant.parse("2026-11-19T10:15:30Z"));
  }

  @Test
  void explicitExpiryOverridesTheDefault() {
    Instant expiry = Instant.parse("2026-11-17T12:00:00Z");
    Jwt jwt = decoderAt(NOW).decode(tokens.issue(42L, expiry));
    assertThat(jwt.getExpiresAt()).isEqualTo(expiry);
  }

  @Test
  void expiredTokenIsRejected() {
    String token = tokens.issue(42L, Instant.now().minusSeconds(5));
    assertThatThrownBy(() -> decoder.decode(token)).isInstanceOf(JwtValidationException.class);
  }

  @Test
  void startupRefusesAShortSecret() {
    assertThat(properties("too-short").isSecretLongEnough()).isFalse();
  }

  /** A decoder whose expiry check runs at the frozen instant of the issuing service. */
  private JwtDecoder decoderAt(Instant instant) {
    return config.jwtDecoder(properties, Clock.fixed(instant, ZoneOffset.UTC));
  }
}
