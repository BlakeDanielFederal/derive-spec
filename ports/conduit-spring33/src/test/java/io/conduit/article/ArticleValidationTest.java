package io.conduit.article;

import io.conduit.common.RecordInvalidException;
import io.conduit.support.PostgresIntegrationTest;
import io.conduit.user.User;
import io.conduit.user.UserRepository;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.catchThrowableOfType;

/** RULE-014: Article requires title, description and body on create and update (app/models/article.rb:4). */
class ArticleValidationTest extends PostgresIntegrationTest {

    @Autowired
    ArticleService articleService;

    @Autowired
    ArticleRepository articles;

    @Autowired
    UserRepository users;

    User author;

    @BeforeEach
    void author() {
        author = users.saveAndFlush(new User("author", "author@example.com", null));
    }

    @Test
    void missingTitleOnCreateIsRejected() {
        RecordInvalidException ex = catchThrowableOfType(
                () -> articleService.create(new Article(author, "  ", "D", "B")), RecordInvalidException.class);
        assertThat(ex).isNotNull();
        assertThat(ex.getErrors().asMap()).containsOnlyKeys("title");
        assertThat(ex.getErrors().on("title")).containsExactly("can't be blank");
        assertThat(count("articles")).isZero();
    }

    @Test
    void missingBodyOnUpdateIsRejected() {
        Long id = articleService.create(new Article(author, "T", "D", "B")).getId();
        Article loaded = articles.findById(id).orElseThrow();
        loaded.setBody("");
        RecordInvalidException ex = catchThrowableOfType(
                () -> articleService.update(loaded), RecordInvalidException.class);
        assertThat(ex).isNotNull();
        assertThat(ex.getErrors().asMap()).containsOnlyKeys("body");
        assertThat(jdbc.queryForObject("SELECT body FROM articles WHERE id = ?", String.class, id)).isEqualTo("B");
    }

    @Test
    void missingDescriptionIsRejected() {
        RecordInvalidException ex = catchThrowableOfType(
                () -> articleService.create(new Article(author, "T", null, "B")), RecordInvalidException.class);
        assertThat(ex).isNotNull();
        assertThat(ex.getErrors().on("description")).containsExactly("can't be blank");
        assertThat(count("articles")).isZero();
    }

    @Test
    void eachMissingFieldGetsItsOwnErrorInLegacyOrder() {
        RecordInvalidException ex = catchThrowableOfType(
                () -> articleService.create(new Article(author, null, null, null)), RecordInvalidException.class);
        assertThat(ex.getErrors().asMap().keySet()).containsExactly("title", "description", "body");
    }

    @Test
    void articleWithoutAuthorFailsValidationBeforeStorage() {
        // belongs_to :user is required by default under load_defaults 7.0.
        RecordInvalidException ex = catchThrowableOfType(
                () -> articleService.create(new Article(null, "T", "D", "B")), RecordInvalidException.class);
        assertThat(ex).isNotNull();
        assertThat(ex.getErrors().on("user")).containsExactly("must exist");
    }
}
