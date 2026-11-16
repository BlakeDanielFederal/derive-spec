package io.conduit.user;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.security.crypto.bcrypt.BCrypt;
import org.springframework.stereotype.Component;

import java.nio.charset.StandardCharsets;
import java.util.Arrays;

/**
 * One-way bcrypt digest of a password (legacy has_secure_password / bcrypt-ruby, RULE-048).
 * Produces {@code $2a$} digests at the configured cost (legacy default 12; Rails uses the minimum
 * cost in its test environment). Like bcrypt-ruby, only the first 72 bytes of the password count.
 */
@Component
public class PasswordDigester {

    static final int MAX_BYTES = 72;

    private final int cost;

    public PasswordDigester(@Value("${conduit.password.bcrypt-cost:12}") int cost) {
        this.cost = cost;
    }

    public String digest(String password) {
        return BCrypt.hashpw(bytes(password), BCrypt.gensalt("$2a", cost));
    }

    public boolean matches(String password, String digest) {
        if (password == null || digest == null || digest.isEmpty()) {
            return false;
        }
        try {
            return BCrypt.checkpw(bytes(password), digest);
        } catch (IllegalArgumentException invalidDigest) {
            return false;
        }
    }

    private static byte[] bytes(String password) {
        byte[] raw = password.getBytes(StandardCharsets.UTF_8);
        return raw.length > MAX_BYTES ? Arrays.copyOf(raw, MAX_BYTES) : raw;
    }
}
