package io.conduit.web;

import org.junit.jupiter.api.Test;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;

/** RULE-064: parameter-name fragments masked by substring, at any depth, appended to existing filters. */
class ParameterFilterTest {

    private final ParameterFilter filter = ParameterFilter.withLegacyFragments(List.of());

    // RULE-064 Password parameter
    @Test
    void passwordParameter() {
        assertThat(filter.filter(Map.of("password", "hunter2"))).containsEntry("password", "[FILTERED]");
    }

    // RULE-064 Partial name match - every fragment
    @Test
    void partialNameMatch() {
        Map<String, Object> params = new LinkedHashMap<>();
        for (String name : List.of("password_confirmation", "client_secret", "auth_token", "api_key", "encrypted_x",
                "salt_value", "certificate_pem", "otp_attempt", "ssn_last4", "PASSWORD", "Api_Key")) {
            params.put(name, "v");
        }
        assertThat(filter.filter(params).values()).allMatch("[FILTERED]"::equals);
    }

    // RULE-064 Non-sensitive parameter
    @Test
    void nonSensitiveParameter() {
        assertThat(filter.filter(Map.of("username", "alice", "email", "a@example.com", "keyword", "k")))
                .containsEntry("username", "alice").containsEntry("email", "a@example.com")
                .containsEntry("keyword", "k"); // "key" without the underscore is not a fragment
    }

    @Test
    void nestedParametersAreMasked() {
        Map<String, Object> params = Map.of("user", Map.of("email", "a@example.com", "password", "x",
                "devices", List.of(Map.of("push_token", "t", "name", "phone"))));
        @SuppressWarnings("unchecked")
        Map<String, Object> user = (Map<String, Object>) filter.filter(params).get("user");
        assertThat(user).containsEntry("password", "[FILTERED]").containsEntry("email", "a@example.com");
        assertThat(user.get("devices")).isEqualTo(List.of(Map.of("push_token", "[FILTERED]", "name", "phone")));
    }

    @Test
    void existingFiltersAreKept() {
        ParameterFilter configured = ParameterFilter.withLegacyFragments(List.of("credit_card"));
        assertThat(configured.fragments()).startsWith("credit_card").containsAll(ParameterFilter.LEGACY_FRAGMENTS);
        assertThat(configured.filter(Map.of("credit_card_number", "4111", "password", "x")))
                .containsEntry("credit_card_number", "[FILTERED]").containsEntry("password", "[FILTERED]");
    }
}
