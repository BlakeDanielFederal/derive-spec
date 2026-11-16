package io.conduit.config;

/**
 * The key used to sign tokens: the configured secret key base as a string (legacy
 * {@code Rails.application.secrets.secret_key_base.to_s}, RULE-047).
 *
 * <p>Deliberate deviation (design D9): legacy silently signs with an empty key when the secret is
 * missing; here startup fails instead.
 */
public final class SigningSecret {

    private final String key;

    public SigningSecret(String secretKeyBase) {
        if (secretKeyBase == null || secretKeyBase.isBlank()) {
            throw new IllegalStateException("No signing secret configured: set conduit.security.secret-key-base "
                    + "(environment variable CONDUIT_SECRET_KEY_BASE). Refusing to sign tokens with an empty key.");
        }
        this.key = secretKeyBase;
    }

    public String key() {
        return key;
    }

    @Override
    public String toString() {
        return "SigningSecret[****]";
    }
}
