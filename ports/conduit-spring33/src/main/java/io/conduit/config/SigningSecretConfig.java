package io.conduit.config;

import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/** Binds the signing secret and fails startup when it is blank (RULE-047, design D9). */
@Configuration
@EnableConfigurationProperties(SigningSecretProperties.class)
public class SigningSecretConfig {

    @Bean
    SigningSecret signingSecret(SigningSecretProperties properties) {
        return new SigningSecret(properties.secretKeyBase());
    }
}
