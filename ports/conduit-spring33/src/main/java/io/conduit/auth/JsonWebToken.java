package io.conduit.auth;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import io.conduit.config.SigningSecret;
import org.springframework.stereotype.Component;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Base64;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * Legacy {@code JsonWebToken} concern (app/controllers/concerns/json_web_token.rb) over the
 * {@code jwt} gem 2.6: HS256 tokens signed with the secret key base string.
 *
 * <ul>
 *   <li>{@link #encode(Map)} / {@link #encode(Map, Instant)} (RULE-053): sets {@code exp} to the
 *       expiry as integer epoch seconds (default now + 48 hours) <em>in the caller's map</em>
 *       (legacy mutates the payload hash), then signs. Header is {@code {"alg":"HS256"}} like the
 *       gem's.</li>
 *   <li>{@link #decode(String)} (RULE-007): verifies the signature with the secret key and the
 *       {@code exp}/{@code nbf} claims (no leeway), and returns only the payload. The gem's default
 *       accepted algorithm list is HS256 only, so any other {@code alg} (including {@code none}) is
 *       rejected; algorithm pinning beyond that is an open question (design D6) and not added.</li>
 * </ul>
 *
 * <p>Hand-rolled on the JDK's HmacSHA256 rather than a JWT library: the common Java libraries
 * refuse HMAC keys shorter than 256 bits, while legacy signs with whatever secret is configured.
 */
@Component
public class JsonWebToken {

    /** Legacy default expiry: {@code 48.hours.from_now}. */
    public static final Duration DEFAULT_LIFETIME = Duration.ofHours(48);

    private static final String HEADER_JSON = "{\"alg\":\"HS256\"}";
    private static final Base64.Encoder B64 = Base64.getUrlEncoder().withoutPadding();
    private static final Base64.Decoder B64D = Base64.getUrlDecoder();
    private static final TypeReference<LinkedHashMap<String, Object>> MAP = new TypeReference<>() { };

    private final byte[] key;
    private final ObjectMapper json;
    private final Clock clock;

    @org.springframework.beans.factory.annotation.Autowired
    public JsonWebToken(SigningSecret secret, ObjectMapper json) {
        this(secret, json, Clock.systemUTC());
    }

    JsonWebToken(SigningSecret secret, ObjectMapper json, Clock clock) {
        this.key = secret.key().getBytes(StandardCharsets.UTF_8);
        this.json = json;
        this.clock = clock;
    }

    /** Legacy {@code JsonWebToken.encode(payload)}: expiry 48 hours from now. */
    public String encode(Map<String, Object> payload) {
        return encode(payload, clock.instant().plus(DEFAULT_LIFETIME));
    }

    /** Legacy {@code JsonWebToken.encode(payload, exp)}: {@code payload[:exp] = exp.to_i}. */
    public String encode(Map<String, Object> payload, Instant exp) {
        payload.put("exp", exp.getEpochSecond());
        try {
            String signingInput = B64.encodeToString(HEADER_JSON.getBytes(StandardCharsets.UTF_8)) + "."
                    + B64.encodeToString(json.writeValueAsBytes(payload));
            return signingInput + "." + B64.encodeToString(sign(signingInput));
        } catch (JsonProcessingException e) {
            throw new IllegalArgumentException("payload is not serializable", e);
        }
    }

    /**
     * Legacy {@code JsonWebToken.decode(token)}: the verified payload (the header is discarded).
     *
     * @throws JwtDecodeException whenever the gem raises {@code JWT::DecodeError}
     */
    public Map<String, Object> decode(String token) {
        if (token == null) {
            throw new JwtDecodeException("Nil JSON web token");
        }
        String[] parts = token.split("\\.", -1);
        if (parts.length != 3) {
            throw new JwtDecodeException("Not enough or too many segments");
        }
        Map<String, Object> header = parseSegment(parts[0]);
        Map<String, Object> payload = parseSegment(parts[1]);
        if (!"HS256".equals(header.get("alg"))) {
            throw new JwtDecodeException("Expected a different algorithm");
        }
        byte[] signature;
        try {
            signature = B64D.decode(parts[2]);
        } catch (IllegalArgumentException e) {
            throw new JwtDecodeException("Invalid segment encoding", e);
        }
        if (!MessageDigest.isEqual(signature, sign(parts[0] + "." + parts[1]))) {
            throw new JwtDecodeException("Signature verification failed");
        }
        long now = clock.instant().getEpochSecond();
        if (payload.containsKey("exp") && toInt(payload.get("exp")) <= now) {
            throw new JwtDecodeException("Signature has expired");
        }
        if (payload.containsKey("nbf") && toInt(payload.get("nbf")) > now) {
            throw new JwtDecodeException("Signature nbf has not been reached");
        }
        return Collections.unmodifiableMap(payload);
    }

    private Map<String, Object> parseSegment(String segment) {
        try {
            Object value = json.readValue(B64D.decode(segment), Object.class);
            if (!(value instanceof Map)) {
                throw new JwtDecodeException("Invalid segment encoding");
            }
            return json.convertValue(value, MAP);
        } catch (IllegalArgumentException | java.io.IOException e) {
            throw new JwtDecodeException("Invalid segment encoding", e);
        }
    }

    private byte[] sign(String signingInput) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(key.length == 0 ? new byte[1] : key, "HmacSHA256"));
            return mac.doFinal(signingInput.getBytes(StandardCharsets.UTF_8));
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException("HmacSHA256 unavailable", e);
        }
    }

    /** Ruby {@code to_i} on a claim value: numbers truncate, strings parse their leading integer. */
    static long toInt(Object value) {
        if (value instanceof Number n) {
            return n.longValue();
        }
        if (value instanceof String s) {
            java.util.regex.Matcher m = java.util.regex.Pattern.compile("^\\s*([+-]?\\d+)").matcher(s);
            if (m.find()) {
                try {
                    return Long.parseLong(m.group(1));
                } catch (NumberFormatException overflow) {
                    return m.group(1).startsWith("-") ? Long.MIN_VALUE : Long.MAX_VALUE;
                }
            }
            return 0;
        }
        return 0;
    }
}
