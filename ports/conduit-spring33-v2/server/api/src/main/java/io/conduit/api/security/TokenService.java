package io.conduit.api.security;

import io.conduit.api.config.ConduitProperties;
import java.time.Clock;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import org.springframework.security.oauth2.jose.jws.MacAlgorithm;
import org.springframework.security.oauth2.jwt.JwsHeader;
import org.springframework.security.oauth2.jwt.JwtClaimsSet;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.JwtEncoderParameters;
import org.springframework.stereotype.Service;

/**
 * Issues access tokens (RULE-047, RULE-048): HS256 over the claims {@code user_id} and {@code exp},
 * which defaults to the configured lifetime (48 hours) from now, in whole epoch seconds.
 */
@Service
public class TokenService {

  /** Claim carrying the user's id, as in legacy tokens. */
  public static final String USER_ID = "user_id";

  private final JwtEncoder encoder;
  private final ConduitProperties properties;
  private final Clock clock;

  public TokenService(JwtEncoder encoder, ConduitProperties properties, Clock clock) {
    this.encoder = encoder;
    this.properties = properties;
    this.clock = clock;
  }

  /** A token for the user that expires after the configured lifetime. */
  public String issue(Long userId) {
    return issue(userId, clock.instant().plus(properties.tokenLifetime()));
  }

  /** A token for the user that expires at the given instant (truncated to whole seconds). */
  public String issue(Long userId, Instant expiresAt) {
    JwtClaimsSet claims =
        JwtClaimsSet.builder()
            .claim(USER_ID, userId)
            .expiresAt(expiresAt.truncatedTo(ChronoUnit.SECONDS))
            .build();
    JwsHeader header = JwsHeader.with(MacAlgorithm.HS256).build();
    return encoder.encode(JwtEncoderParameters.from(header, claims)).getTokenValue();
  }
}
