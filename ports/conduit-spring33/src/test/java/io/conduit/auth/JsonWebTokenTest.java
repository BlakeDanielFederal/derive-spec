package io.conduit.auth;

import com.fasterxml.jackson.databind.ObjectMapper;
import io.conduit.config.SigningSecret;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Base64;
import java.util.HashMap;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

/** RULE-007 (decode) and RULE-053 (encode) of the legacy JsonWebToken concern. */
class JsonWebTokenTest {

    private static final Instant NOW = Instant.parse("2026-11-16T04:28:14.734Z");
    private final ObjectMapper json = new ObjectMapper();
    private final JsonWebToken jwt = new JsonWebToken(new SigningSecret("parity-local-secret"), json,
            Clock.fixed(NOW, ZoneOffset.UTC));

    private static Map<String, Object> payload(long userId) {
        Map<String, Object> p = new HashMap<>();
        p.put("user_id", userId);
        return p;
    }

    private Map<?, ?> rawClaims(String token) throws Exception {
        return json.readValue(Base64.getUrlDecoder().decode(token.split("\\.")[1]), Map.class);
    }

    // RULE-007

    @Test
    void validTokenReturnsItsClaims() {
        String token = jwt.encode(payload(7));
        Map<String, Object> claims = jwt.decode(token);
        assertThat(claims).containsEntry("user_id", 7).containsEntry("exp", (int) NOW.plus(Duration.ofHours(48)).getEpochSecond());
        assertThat(claims).containsOnlyKeys("user_id", "exp");
    }

    @Test
    void tamperedTokenIsRejected() {
        String token = jwt.encode(payload(7));
        String[] parts = token.split("\\.");
        String forgedPayload = Base64.getUrlEncoder().withoutPadding()
                .encodeToString("{\"user_id\":1,\"exp\":4102444800}".getBytes(StandardCharsets.UTF_8));
        assertThatThrownBy(() -> jwt.decode(parts[0] + "." + forgedPayload + "." + parts[2]))
                .isInstanceOf(JwtDecodeException.class);
        String otherKey = new JsonWebToken(new SigningSecret("another-secret"), json, Clock.fixed(NOW, ZoneOffset.UTC))
                .encode(payload(7));
        assertThatThrownBy(() -> jwt.decode(otherKey)).isInstanceOf(JwtDecodeException.class);
        String none = Base64.getUrlEncoder().withoutPadding().encodeToString("{\"alg\":\"none\"}".getBytes(StandardCharsets.UTF_8))
                + "." + parts[1] + ".";
        assertThatThrownBy(() -> jwt.decode(none)).isInstanceOf(JwtDecodeException.class);
        assertThatThrownBy(() -> jwt.decode("garbage")).isInstanceOf(JwtDecodeException.class);
        assertThatThrownBy(() -> jwt.decode(null)).isInstanceOf(JwtDecodeException.class);
    }

    @Test
    void expiredTokenIsRejected() {
        String expired = jwt.encode(payload(7), NOW.minusSeconds(1));
        assertThatThrownBy(() -> jwt.decode(expired)).isInstanceOf(JwtDecodeException.class);
        // exp <= now is already expired (jwt gem: exp.to_i <= Time.now.to_i - leeway)
        String expiringNow = jwt.encode(payload(7), NOW);
        assertThatThrownBy(() -> jwt.decode(expiringNow)).isInstanceOf(JwtDecodeException.class);
        String later = jwt.encode(payload(7), NOW.plusSeconds(2));
        assertThat(jwt.decode(later)).containsEntry("user_id", 7);
    }

    // RULE-053

    @Test
    void defaultExpiryIs48HoursAsIntegerEpochSeconds() throws Exception {
        Map<String, Object> p = payload(7);
        String token = jwt.encode(p);
        long expected = NOW.plus(Duration.ofHours(48)).getEpochSecond(); // fraction truncated
        assertThat(rawClaims(token).get("exp")).isEqualTo((int) expected);
        // legacy mutates the caller's payload: it gains the exp key
        assertThat(p).containsEntry("exp", expected);
        assertThat(token.split("\\.")[0]).isEqualTo("eyJhbGciOiJIUzI1NiJ9");
        assertThat(jwt.decode(token)).containsEntry("user_id", 7);
    }

    @Test
    void explicitExpiryOverridesDefault() throws Exception {
        Instant exp = NOW.plus(Duration.ofMinutes(5)).plusMillis(999);
        String token = jwt.encode(payload(7), exp);
        assertThat(rawClaims(token).get("exp")).isEqualTo((int) exp.getEpochSecond());
        assertThat(jwt.decode(token)).containsEntry("exp", (int) exp.getEpochSecond());
    }
}
