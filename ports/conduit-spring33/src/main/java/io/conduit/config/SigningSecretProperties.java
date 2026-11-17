package io.conduit.config;

import org.springframework.boot.context.properties.ConfigurationProperties;

/**
 * External signing-secret configuration (legacy secret_key_base). Bound in the default profile
 * from the CONDUIT_SECRET_KEY_BASE environment variable only.
 */
@ConfigurationProperties(prefix = "conduit.security")
public record SigningSecretProperties(String secretKeyBase) {
}
