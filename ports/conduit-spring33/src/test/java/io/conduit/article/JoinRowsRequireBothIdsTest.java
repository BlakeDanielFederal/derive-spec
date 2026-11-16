package io.conduit.article;

import io.conduit.support.PostgresIntegrationTest;
import io.conduit.support.SqlStates;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.catchThrowable;

/** RULE-022: articles_tags and articles_users rows require both ids (db/schema.rb:26-36). */
class JoinRowsRequireBothIdsTest extends PostgresIntegrationTest {

    @Test
    void articleTagRowMissingTagIdIsRejected() {
        Throwable thrown = catchThrowable(() -> jdbc.update("INSERT INTO articles_tags (article_id, tag_id) VALUES (1, NULL)"));
        assertThat(SqlStates.of(thrown)).isEqualTo(SqlStates.NOT_NULL_VIOLATION);
        Throwable noArticle = catchThrowable(() -> jdbc.update("INSERT INTO articles_tags (article_id, tag_id) VALUES (NULL, 1)"));
        assertThat(SqlStates.of(noArticle)).isEqualTo(SqlStates.NOT_NULL_VIOLATION);
        assertThat(count("articles_tags")).isZero();
    }

    @Test
    void favouriteRowMissingUserIdIsRejected() {
        Throwable thrown = catchThrowable(() -> jdbc.update("INSERT INTO articles_users (article_id, user_id) VALUES (1, NULL)"));
        assertThat(SqlStates.of(thrown)).isEqualTo(SqlStates.NOT_NULL_VIOLATION);
        Throwable noArticle = catchThrowable(() -> jdbc.update("INSERT INTO articles_users (article_id, user_id) VALUES (NULL, 1)"));
        assertThat(SqlStates.of(noArticle)).isEqualTo(SqlStates.NOT_NULL_VIOLATION);
        assertThat(count("articles_users")).isZero();
    }

    @Test
    void duplicateAndOrphanedPairsAreAllowedAsInLegacy() {
        // No foreign keys and no uniqueness on the join tables (design D5).
        jdbc.update("INSERT INTO articles_tags (article_id, tag_id) VALUES (424242, 434343), (424242, 434343)");
        jdbc.update("INSERT INTO articles_users (article_id, user_id) VALUES (424242, 434343), (424242, 434343)");
        assertThat(count("articles_tags")).isEqualTo(2);
        assertThat(count("articles_users")).isEqualTo(2);
    }
}
