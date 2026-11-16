package io.conduit.user;

import io.conduit.support.PostgresIntegrationTest;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import static org.assertj.core.api.Assertions.assertThat;

/** RULE-034: User#follow / #unfollow / #does_follow_another_user (app/models/user.rb:25-35). */
class FollowUsersTest extends PostgresIntegrationTest {

    @Autowired
    UserService userService;

    @Autowired
    UserRepository users;

    private User user(String name) {
        return users.saveAndFlush(new User(name, name + "@example.com", null));
    }

    private long rows(User follower, User following) {
        Long n = jdbc.queryForObject("SELECT count(*) FROM followers WHERE follower_id = ? AND following_id = ?",
                Long.class, follower.getId(), following.getId());
        return n == null ? 0 : n;
    }

    @Test
    void firstFollowAddsTheTarget() {
        User jake = user("jake");
        User anne = user("anne");
        assertThat(userService.follows(jake, anne)).isFalse();

        userService.follow(jake, anne);

        assertThat(rows(jake, anne)).isOne();
        assertThat(userService.follows(jake, anne)).isTrue();
        // the relationship is one-way
        assertThat(userService.follows(anne, jake)).isFalse();
    }

    @Test
    void repeatedFollowIsIgnored() {
        User jake = user("jake");
        User anne = user("anne");
        userService.follow(jake, anne);
        userService.follow(jake, anne);

        assertThat(rows(jake, anne)).isOne();
        assertThat(count("followers")).isOne();
        assertThat(userService.follows(jake, anne)).isTrue();
    }

    @Test
    void unfollowRemovesTheTarget() {
        User jake = user("jake");
        User anne = user("anne");
        User bob = user("bob");
        userService.follow(jake, anne);
        userService.follow(jake, bob);

        userService.unfollow(jake, anne);

        assertThat(rows(jake, anne)).isZero();
        assertThat(userService.follows(jake, anne)).isFalse();
        // other relationships are untouched
        assertThat(userService.follows(jake, bob)).isTrue();
        // unfollowing someone not followed changes nothing
        userService.unfollow(jake, anne);
        assertThat(count("followers")).isOne();
    }
}
