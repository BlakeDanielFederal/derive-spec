package io.conduit.api.security;

import io.conduit.api.config.ConduitProperties;
import io.conduit.core.model.User;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import org.springframework.security.oauth2.jose.jws.MacAlgorithm;
import org.springframework.security.oauth2.jwt.JwsHeader;
import org.springframework.security.oauth2.jwt.JwtClaimsSet;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.JwtEncoderParameters;

/**
 * Issues session tokens (RULE-001): claims {@code user_id} and {@code exp} (epoch seconds, the
 * configured lifetime after issuance, 48 hours by default), signed HS256 with the secret.
 */
public class TokenService {

  /** The claim naming the authenticated user. */
  public static final String USER_ID = "user_id";

  private final JwtEncoder encoder;
  private final Duration lifetime;
  private final Clock clock;

  public TokenService(JwtEncoder encoder, ConduitProperties properties) {
    this(encoder, properties, Clock.systemUTC());
  }

  public TokenService(JwtEncoder encoder, ConduitProperties properties, Clock clock) {
    this.encoder = encoder;
    this.lifetime = properties.jwt().tokenLifetime();
    this.clock = clock;
  }

  public String issue(User user) {
    Instant now = clock.instant();
    JwtClaimsSet claims =
        JwtClaimsSet.builder().claim(USER_ID, user.getId()).expiresAt(now.plus(lifetime)).build();
    JwsHeader header = JwsHeader.with(MacAlgorithm.HS256).build();
    return encoder.encode(JwtEncoderParameters.from(header, claims)).getTokenValue();
  }
}
