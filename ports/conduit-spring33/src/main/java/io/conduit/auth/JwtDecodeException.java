package io.conduit.auth;

/**
 * A token could not be accepted (legacy {@code JWT::DecodeError} and its subclasses: malformed
 * token, bad signature, unexpected algorithm, expired or immature token, nil token).
 */
public class JwtDecodeException extends RuntimeException {

    public JwtDecodeException(String message) {
        super(message);
    }

    public JwtDecodeException(String message, Throwable cause) {
        super(message, cause);
    }
}
