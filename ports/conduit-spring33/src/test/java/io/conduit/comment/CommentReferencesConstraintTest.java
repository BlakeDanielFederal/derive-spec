package io.conduit.comment;

import io.conduit.article.ArticleRepository;
import io.conduit.support.PostgresIntegrationTest;
import io.conduit.support.SqlStates;
import io.conduit.user.UserRepository;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.dao.DataIntegrityViolationException;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.catchThrowable;

/** RULE-021: comments.article_id / user_id NOT NULL with foreign keys, no cascade (db/schema.rb:75-76). */
class CommentReferencesConstraintTest extends PostgresIntegrationTest {

    @Autowired
    CommentRepository comments;

    @Autowired
    UserRepository users;

    @Autowired
    ArticleRepository articles;

    CommentFixture fx;

    @BeforeEach
    void fixture() {
        fx = new CommentFixture(users, articles);
    }

    private Throwable insertComment(Object articleId, Object userId) {
        return catchThrowable(() -> jdbc.update(
                "INSERT INTO comments (body, article_id, user_id, created_at, updated_at) VALUES ('x', ?, ?, now(), now())",
                articleId, userId));
    }

    @Test
    void commentWithMissingArticleReferenceIsRejected() {
        Throwable missing = catchThrowable(() -> comments.saveAndFlush(new Comment(null, fx.author, "x")));
        assertThat(missing).isInstanceOf(DataIntegrityViolationException.class);
        assertThat(SqlStates.of(missing)).isEqualTo(SqlStates.NOT_NULL_VIOLATION);
        Throwable unknown = insertComment(999999L, fx.author.getId());
        assertThat(SqlStates.of(unknown)).isEqualTo(SqlStates.FOREIGN_KEY_VIOLATION);
        assertThat(count("comments")).isZero();
    }

    @Test
    void commentWithMissingAuthorReferenceIsRejected() {
        Throwable missing = catchThrowable(() -> comments.saveAndFlush(new Comment(fx.article, null, "x")));
        assertThat(missing).isInstanceOf(DataIntegrityViolationException.class);
        assertThat(SqlStates.of(missing)).isEqualTo(SqlStates.NOT_NULL_VIOLATION);
        Throwable unknown = insertComment(fx.article.getId(), 999999L);
        assertThat(SqlStates.of(unknown)).isEqualTo(SqlStates.FOREIGN_KEY_VIOLATION);
        assertThat(count("comments")).isZero();
    }

    @Test
    void deletingAnArticleThatHasCommentsIsBlocked() {
        comments.saveAndFlush(new Comment(fx.article, fx.author, "x"));
        Throwable thrown = catchThrowable(() -> jdbc.update("DELETE FROM articles WHERE id = ?", fx.article.getId()));
        assertThat(SqlStates.of(thrown)).isEqualTo(SqlStates.FOREIGN_KEY_VIOLATION);
        assertThat(count("articles")).isOne();
        assertThat(count("comments")).isOne();
    }

    @Test
    void deletingAUserWhoHasCommentsIsBlocked() {
        jdbc.update("INSERT INTO users (username, email, created_at, updated_at) VALUES ('c', 'c@x.io', now(), now())");
        Long commenter = jdbc.queryForObject("SELECT id FROM users WHERE username = 'c'", Long.class);
        insertComment(fx.article.getId(), commenter);
        Throwable thrown = catchThrowable(() -> jdbc.update("DELETE FROM users WHERE id = ?", commenter));
        assertThat(SqlStates.of(thrown)).isEqualTo(SqlStates.FOREIGN_KEY_VIOLATION);
    }
}
