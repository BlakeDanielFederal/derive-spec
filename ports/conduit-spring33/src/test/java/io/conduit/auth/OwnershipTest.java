package io.conduit.auth;

import io.conduit.article.Article;
import io.conduit.user.User;
import org.junit.jupiter.api.Test;
import org.springframework.test.util.ReflectionTestUtils;

import static org.assertj.core.api.Assertions.assertThat;

/** RULE-049: ApplicationController#owner? compares the record's user_id with the current user's id. */
class OwnershipTest {

    private static User user(long id) {
        User user = new User("u" + id, "u" + id + "@example.com", null);
        ReflectionTestUtils.setField(user, "id", id);
        return user;
    }

    @Test
    void matchingUser() {
        Article article = new Article(user(7), "T", "D", "B");
        // a different instance with the same id still owns it: ids are compared, not objects
        assertThat(Ownership.owner(article, user(7))).isTrue();
    }

    @Test
    void differentUser() {
        Article article = new Article(user(7), "T", "D", "B");
        assertThat(Ownership.owner(article, user(8))).isFalse();
    }
}
