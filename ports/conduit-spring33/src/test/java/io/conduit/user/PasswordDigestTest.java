package io.conduit.user;

import io.conduit.support.PostgresIntegrationTest;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.crypto.bcrypt.BCrypt;

import static org.assertj.core.api.Assertions.assertThat;

/** RULE-048: only a bcrypt password_digest is stored (db/schema.rb:65). */
class PasswordDigestTest extends PostgresIntegrationTest {

    @Autowired
    UserService userService;

    @Autowired
    PasswordDigester digester;

    @Test
    void userCredentialsPersistedAsDigestOnly() {
        Long id = userService.create(new User("jake", "jake@example.com", "jakejake")).getId();
        String digest = jdbc.queryForObject("SELECT password_digest FROM users WHERE id = ?", String.class, id);

        assertThat(digest).isNotEqualTo("jakejake").startsWith("$2a$");
        assertThat(BCrypt.checkpw("jakejake", digest)).isTrue();
        assertThat(digester.matches("jakejake", digest)).isTrue();
        assertThat(digester.matches("wrong", digest)).isFalse();

        assertThat(jdbc.queryForList("SELECT column_name FROM information_schema.columns WHERE table_name = 'users'",
                String.class)).contains("password_digest").doesNotContain("password", "password_confirmation");
        // The plaintext appears in no column of the row.
        assertThat(jdbc.queryForList("SELECT CAST(u.* AS text) FROM users u", String.class))
                .noneMatch(row -> row.contains("jakejake"));
    }

    @Test
    void costFollowsConfigurationLikeRailsMinCostInTests() {
        String digest = digester.digest("secret");
        assertThat(digest).startsWith("$2a$04$");
    }

    @Test
    void updatingWithANewPasswordReplacesTheDigest() {
        User created = userService.create(new User("jake", "jake@example.com", "first"));
        String before = created.getPasswordDigest();
        User loaded = userService.find(created.getId()).orElseThrow();
        loaded.setPassword("second");
        userService.update(loaded);
        String after = jdbc.queryForObject("SELECT password_digest FROM users WHERE id = ?", String.class, created.getId());
        assertThat(after).isNotEqualTo(before);
        assertThat(digester.matches("second", after)).isTrue();
    }

    @Test
    void digestIsCompatibleWithLegacyBcryptRubyDigests() {
        // bcrypt-ruby ($2a$) digests verify unchanged, so migrated legacy rows keep working.
        String legacyStyle = BCrypt.hashpw("secret", BCrypt.gensalt("$2a", 4));
        assertThat(digester.matches("secret", legacyStyle)).isTrue();
    }
}
