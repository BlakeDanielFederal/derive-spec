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

/** RULE-015: Article title unique on creation only (app/models/article.rb:5). */
class ArticleTitleUniquenessTest extends PostgresIntegrationTest {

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
    void duplicateTitleOnCreateIsRejected() {
        articleService.create(new Article(author, "How to train", "D", "B"));
        RecordInvalidException ex = catchThrowableOfType(
                () -> articleService.create(new Article(author, "How to train", "D2", "B2")),
                RecordInvalidException.class);
        assertThat(ex).isNotNull();
        assertThat(ex.getErrors().on("title")).containsExactly("has already been taken");
        assertThat(count("articles")).isOne();
    }

    @Test
    void updateMayChangeTitleToADuplicate() {
        // Legacy gap kept (design D3): uniqueness is checked on create only and no index backs it.
        articleService.create(new Article(author, "First", "D", "B"));
        Article second = articleService.create(new Article(author, "Second", "D", "B"));
        Article loaded = articles.findById(second.getId()).orElseThrow();
        loaded.setTitle("First");
        articleService.update(loaded);
        assertThat(jdbc.queryForObject("SELECT count(*) FROM articles WHERE title = 'First'", Long.class)).isEqualTo(2);
    }
}
