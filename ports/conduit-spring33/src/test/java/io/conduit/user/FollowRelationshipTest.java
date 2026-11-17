package io.conduit.user;

import io.conduit.support.PostgresIntegrationTest;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.transaction.support.TransactionTemplate;

import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;

/** RULE-038: follow relationship recorded in the followers table (db/schema.rb:48-53). */
class FollowRelationshipTest extends PostgresIntegrationTest {

    @Autowired
    UserRepository users;

    @Autowired
    TransactionTemplate tx;

    @Test
    void userFollowsAnotherUser() {
        Long follower = users.saveAndFlush(new User("follower", "follower@example.com", null)).getId();
        Long followed = users.saveAndFlush(new User("followed", "followed@example.com", null)).getId();

        tx.executeWithoutResult(s -> {
            User f = users.findById(follower).orElseThrow();
            f.getFollowing().add(users.findById(followed).orElseThrow());
        });

        List<Map<String, Object>> rows = jdbc.queryForList("SELECT id, follower_id, following_id FROM followers");
        assertThat(rows).hasSize(1);
        assertThat(rows.get(0).get("id")).isNotNull();
        assertThat(((Number) rows.get(0).get("follower_id")).longValue()).isEqualTo(follower);
        assertThat(((Number) rows.get(0).get("following_id")).longValue()).isEqualTo(followed);

        // lookup by either id
        assertThat(jdbc.queryForObject("SELECT count(*) FROM followers WHERE follower_id = ?", Long.class, follower)).isOne();
        assertThat(jdbc.queryForObject("SELECT count(*) FROM followers WHERE following_id = ?", Long.class, followed)).isOne();
        tx.executeWithoutResult(s -> assertThat(users.findById(follower).orElseThrow().getFollowing())
                .extracting(User::getId).containsExactly(followed));
    }

    @Test
    void bothFollowerColumnsAreIndexed() {
        List<String> indexes = jdbc.queryForList(
                "SELECT indexname FROM pg_indexes WHERE tablename = 'followers' ORDER BY indexname", String.class);
        assertThat(indexes).contains("index_followers_on_follower_id", "index_followers_on_following_id");
    }

    @Test
    void followerIdsAreNullableWithoutForeignKeysOrTimestamps() {
        jdbc.update("INSERT INTO followers (follower_id, following_id) VALUES (NULL, NULL), (777777, 888888)");
        assertThat(count("followers")).isEqualTo(2);
        assertThat(jdbc.queryForList("SELECT column_name FROM information_schema.columns WHERE table_name = 'followers'",
                String.class)).doesNotContain("created_at", "updated_at");
    }
}
