package io.conduit.user;

import io.conduit.support.PostgresIntegrationTest;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;

/** RULE-085: image and bio are optional (db/migrate/20221220075745_create_users.rb:15-16). */
class OptionalProfileFieldsTest extends PostgresIntegrationTest {

    @Autowired
    UserService userService;

    @Test
    void userWithoutImageOrBioIsAccepted() {
        User created = userService.create(new User("jake", "jake@example.com", "secret"));
        Map<String, Object> row = jdbc.queryForMap("SELECT image, bio FROM users WHERE id = ?", created.getId());
        assertThat(row.get("image")).isNull();
        assertThat(row.get("bio")).isNull();

        User loaded = userService.find(created.getId()).orElseThrow();
        loaded.setImage("");
        loaded.setBio("");
        loaded.setPassword("secret"); // legacy requires the password on every save (RULE-009)
        userService.update(loaded);
        row = jdbc.queryForMap("SELECT image, bio FROM users WHERE id = ?", created.getId());
        assertThat(row.get("image")).isEqualTo("");
        assertThat(row.get("bio")).isEqualTo("");
    }

    @Test
    void imageAndBioColumnsAreNullable() {
        assertThat(jdbc.queryForList("SELECT is_nullable FROM information_schema.columns "
                + "WHERE table_name = 'users' AND column_name IN ('image', 'bio')", String.class))
                .containsExactly("YES", "YES");
    }
}
