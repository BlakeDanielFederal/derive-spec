package io.conduit.api.security;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import io.conduit.api.config.ConduitProperties;
import io.conduit.core.model.User;
import java.lang.reflect.Field;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtException;
import org.springframework.security.oauth2.jwt.JwtValidationException;

/** RULE-001: tokens carry user_id and exp 48 hours after issuance, HS256 with the secret. */
class TokenServiceTest {

  static final String SECRET = "unit-test-signing-secret-0123456789abcdef";
  static final Instant NOW = Instant.parse("2026-11-17T12:00:00Z");

  private final JwtConfiguration config = new JwtConfiguration();

  static ConduitProperties properties(String secret) {
    return new ConduitProperties(
        new ConduitProperties.Jwt(secret, Duration.ofHours(48)), null, null);
  }

  static User user(long id) {
    User user = new User("jo", "jo@example.com", "digest");
    try {
      Field field = io.conduit.core.model.BaseEntity.class.getDeclaredField("id");
      field.setAccessible(true);
      field.set(user, id);
    } catch (ReflectiveOperationException e) {
      throw new IllegalStateException(e);
    }
    return user;
  }

  /** The raw claims of the token as sent, without the decoder's additions. */
  private static java.util.Map<String, Object> payload(String token) {
    try {
      return com.nimbusds.jwt.SignedJWT.parse(token).getJWTClaimsSet().toJSONObject();
    } catch (java.text.ParseException e) {
      throw new IllegalStateException(e);
    }
  }

  private TokenService tokens(String secret, Instant at) {
    ConduitProperties props = properties(secret);
    return new TokenService(config.jwtEncoder(props), props, Clock.fixed(at, ZoneOffset.UTC));
  }

  @Test
  void tokenIssuedAtLogin_carriesUserIdAndExpiry48HoursLater_signedHs256() {
    String token = tokens(SECRET, Instant.now()).issue(user(7));

    Jwt jwt = config.jwtDecoder(properties(SECRET)).decode(token);

    assertThat(jwt.getHeaders()).containsEntry("alg", "HS256");
    assertThat(payload(token)).containsOnlyKeys("user_id", "exp");
    assertThat(jwt.<Object>getClaim("user_id")).isEqualTo(7L);
    assertThat(Duration.between(Instant.now(), jwt.getExpiresAt()))
        .isBetween(Duration.ofHours(48).minusMinutes(1), Duration.ofHours(48));
  }

  @Test
  void expiryIsEpochSecondsExactly48HoursAfterIssuance() {
    String token = tokens(SECRET, NOW).issue(user(7));

    assertThat(payload(token))
        .containsEntry("exp", NOW.plus(Duration.ofHours(48)).getEpochSecond())
        .containsEntry("user_id", 7L);
  }

  @Test
  void tokenSignedWithAnotherSecret_isRejected() {
    String token = tokens("another-signing-secret-0123456789abcdef", Instant.now()).issue(user(7));

    JwtDecoder decoder = config.jwtDecoder(properties(SECRET));

    assertThatThrownBy(() -> decoder.decode(token)).isInstanceOf(JwtException.class);
  }

  @Test
  void expiredTokenPresented_isRejectedAsInvalid() {
    Instant longAgo = Instant.now().minus(Duration.ofHours(48)).minusSeconds(5);
    String token = tokens(SECRET, longAgo).issue(user(7));

    JwtDecoder decoder = config.jwtDecoder(properties(SECRET));

    assertThatThrownBy(() -> decoder.decode(token)).isInstanceOf(JwtValidationException.class);
  }
}
