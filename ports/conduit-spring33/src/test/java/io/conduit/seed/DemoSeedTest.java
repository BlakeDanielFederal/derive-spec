package io.conduit.seed;

import io.conduit.support.PostgresIntegrationTest;
import io.conduit.user.PasswordDigester;
import io.conduit.user.User;
import io.conduit.user.UserService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatCode;

/** RULE-045: seed demo users (db/seeds.rb:1-5), idempotent, dev/test profiles only. */
class DemoSeedTest extends PostgresIntegrationTest {

    @Autowired
    DemoUsersSeed seed;

    @Autowired
    UserService userService;

    @Autowired
    PasswordDigester digester;

    private List<Map<String, Object>> users() {
        return jdbc.queryForList("SELECT username, email, password_digest FROM users ORDER BY id");
    }

    @Test
    void seedRunOnEmptyData() {
        seed.run();
        List<Map<String, Object>> rows = users();
        assertThat(rows).extracting(r -> r.get("username")).containsExactly("John", "Steve", "Jenna");
        assertThat(rows).extracting(r -> r.get("email"))
                .containsExactly("john@email.com", "steve@email.com", "jenna@email.com");
        assertThat(rows).allSatisfy(r -> assertThat(digester.matches("secret", (String) r.get("password_digest"))).isTrue());
    }

    @Test
    void seedRunWhenADemoUserExists() {
        userService.create(new User("John", "john@email.com", "other-password"));
        String johnDigest = jdbc.queryForObject("SELECT password_digest FROM users WHERE username = 'John'", String.class);

        assertThatCode(seed::run).doesNotThrowAnyException();

        assertThat(users()).extracting(r -> r.get("username")).containsExactly("John", "Steve", "Jenna");
        assertThat(jdbc.queryForObject("SELECT password_digest FROM users WHERE username = 'John'", String.class))
                .isEqualTo(johnDigest);
    }

    @Test
    void seedRunTwiceCreatesNoDuplicates() {
        seed.run();
        assertThatCode(seed::run).doesNotThrowAnyException();
        assertThat(count("users")).isEqualTo(3);
    }

    @Test
    void demoUserBlockedByAnotherUsersEmailIsSkippedSilently() {
        // Legacy User.create skips a record that fails validation without raising.
        userService.create(new User("Someone", "steve@email.com", "pw"));
        assertThatCode(seed::run).doesNotThrowAnyException();
        assertThat(users()).extracting(r -> r.get("username")).containsExactly("Someone", "John", "Jenna");
    }
}
