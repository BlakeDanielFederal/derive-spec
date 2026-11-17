package io.conduit.api.security;

import com.nimbusds.jose.jwk.source.ImmutableSecret;
import io.conduit.api.config.ConduitProperties;
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.Duration;
import javax.crypto.SecretKey;
import javax.crypto.spec.SecretKeySpec;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.jose.jws.MacAlgorithm;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.JwtTimestampValidator;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.oauth2.jwt.NimbusJwtEncoder;

/**
 * HS256 token signing and verification with the application secret ({@code conduit.secret}, at
 * least 256 bits, validated at startup). Verification checks the signature and the {@code exp}
 * claim with no clock-skew leeway.
 */
@Configuration(proxyBeanMethods = false)
public class JwtConfig {

  @Bean
  Clock clock() {
    return Clock.systemUTC();
  }

  @Bean
  public JwtEncoder jwtEncoder(ConduitProperties properties) {
    return new NimbusJwtEncoder(new ImmutableSecret<>(secretKey(properties)));
  }

  @Bean
  public JwtDecoder jwtDecoder(ConduitProperties properties) {
    return jwtDecoder(properties, Clock.systemUTC());
  }

  /** A decoder whose expiry check reads the given clock. */
  public JwtDecoder jwtDecoder(ConduitProperties properties, Clock clock) {
    NimbusJwtDecoder decoder =
        NimbusJwtDecoder.withSecretKey(secretKey(properties))
            .macAlgorithm(MacAlgorithm.HS256)
            .build();
    JwtTimestampValidator expiry = new JwtTimestampValidator(Duration.ZERO);
    expiry.setClock(clock);
    decoder.setJwtValidator(expiry);
    return decoder;
  }

  private static SecretKey secretKey(ConduitProperties properties) {
    return new SecretKeySpec(properties.secret().getBytes(StandardCharsets.UTF_8), "HmacSHA256");
  }
}
