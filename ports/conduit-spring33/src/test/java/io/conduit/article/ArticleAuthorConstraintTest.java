package io.conduit.article;

import io.conduit.support.PostgresIntegrationTest;
import io.conduit.support.SqlStates;
import io.conduit.user.User;
import io.conduit.user.UserRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.dao.DataIntegrityViolationException;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.catchThrowable;

/** RULE-012: articles.user_id NOT NULL with a foreign key to users, no cascade (db/schema.rb:74). */
class ArticleAuthorConstraintTest extends PostgresIntegrationTest {

    @Autowired
    ArticleRepository articles;

    @Autowired
    UserRepository users;

    @Test
    void articleWithoutAuthorIsRejected() {
        Throwable thrown = catchThrowable(() -> articles.saveAndFlush(new Article(null, "T", "D", "B")));
        assertThat(thrown).isInstanceOf(DataIntegrityViolationException.class);
        assertThat(SqlStates.of(thrown)).isEqualTo(SqlStates.NOT_NULL_VIOLATION);
        assertThat(count("articles")).isZero();
    }

    @Test
    void articleWithUnknownAuthorIsRejected() {
        Throwable thrown = catchThrowable(() -> jdbc.update(
                "INSERT INTO articles (title, description, body, user_id, created_at, updated_at) "
                        + "VALUES ('T', 'D', 'B', 999999, now(), now())"));
        assertThat(thrown).isInstanceOf(DataIntegrityViolationException.class);
        assertThat(SqlStates.of(thrown)).isEqualTo(SqlStates.FOREIGN_KEY_VIOLATION);
        assertThat(count("articles")).isZero();
    }

    @Test
    void deletingAnAuthorWhoHasArticlesIsBlocked() {
        User author = users.saveAndFlush(new User("author", "author@example.com", null));
        articles.saveAndFlush(new Article(author, "T", "D", "B"));
        Throwable thrown = catchThrowable(() -> jdbc.update("DELETE FROM users WHERE id = ?", author.getId()));
        assertThat(thrown).isInstanceOf(DataIntegrityViolationException.class);
        assertThat(SqlStates.of(thrown)).isEqualTo(SqlStates.FOREIGN_KEY_VIOLATION);
        assertThat(count("users")).isOne();
        assertThat(count("articles")).isOne();
    }
}
