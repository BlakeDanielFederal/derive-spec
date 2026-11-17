package io.conduit.api.security;

import com.nimbusds.jose.jwk.source.ImmutableSecret;
import io.conduit.api.config.ConduitProperties;
import java.time.Duration;
import javax.crypto.SecretKey;
import javax.crypto.spec.SecretKeySpec;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jose.jws.MacAlgorithm;
import org.springframework.security.oauth2.jwt.JwtClaimValidator;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.JwtTimestampValidator;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.oauth2.jwt.NimbusJwtEncoder;

/**
 * Session tokens (RULE-001): HS256 with the configured secret (at least 256 bits, checked by {@link
 * ConduitProperties}). The decoder rejects a bad signature, an expired token (no clock skew, as in
 * legacy) and a token without a {@code user_id} claim.
 */
@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(ConduitProperties.class)
public class JwtConfiguration {

  @Bean
  JwtEncoder jwtEncoder(ConduitProperties properties) {
    return new NimbusJwtEncoder(new ImmutableSecret<>(signingKey(properties)));
  }

  @Bean
  JwtDecoder jwtDecoder(ConduitProperties properties) {
    NimbusJwtDecoder decoder =
        NimbusJwtDecoder.withSecretKey(signingKey(properties))
            .macAlgorithm(MacAlgorithm.HS256)
            .build();
    decoder.setJwtValidator(
        new DelegatingOAuth2TokenValidator<>(
            new JwtTimestampValidator(Duration.ZERO),
            new JwtClaimValidator<Object>(TokenService.USER_ID, id -> id != null)));
    return decoder;
  }

  @Bean
  TokenService tokenService(JwtEncoder jwtEncoder, ConduitProperties properties) {
    return new TokenService(jwtEncoder, properties);
  }

  private static SecretKey signingKey(ConduitProperties properties) {
    return new SecretKeySpec(properties.jwt().secretBytes(), "HmacSHA256");
  }
}
