package io.conduit.comment;

import io.conduit.article.ArticleRepository;
import io.conduit.common.RecordInvalidException;
import io.conduit.support.PostgresIntegrationTest;
import io.conduit.user.UserRepository;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.catchThrowableOfType;

/** RULE-017: Comment belongs to a user and an article (app/models/comment.rb:4-5). */
class CommentAssociationValidationTest extends PostgresIntegrationTest {

    @Autowired
    CommentService commentService;

    @Autowired
    UserRepository users;

    @Autowired
    ArticleRepository articles;

    CommentFixture fx;

    @BeforeEach
    void fixture() {
        fx = new CommentFixture(users, articles);
    }

    @Test
    void commentWithoutUserIsRejected() {
        RecordInvalidException ex = catchThrowableOfType(
                () -> commentService.create(new Comment(fx.article, null, "Nice")), RecordInvalidException.class);
        assertThat(ex).isNotNull();
        assertThat(ex.getErrors().asMap()).containsOnlyKeys("user");
        assertThat(ex.getErrors().on("user")).containsExactly("must exist");
        assertThat(count("comments")).isZero();
    }

    @Test
    void commentWithoutArticleIsRejected() {
        RecordInvalidException ex = catchThrowableOfType(
                () -> commentService.create(new Comment(null, fx.author, "Nice")), RecordInvalidException.class);
        assertThat(ex).isNotNull();
        assertThat(ex.getErrors().asMap()).containsOnlyKeys("article");
        assertThat(ex.getErrors().on("article")).containsExactly("must exist");
        assertThat(count("comments")).isZero();
    }

    @Test
    void errorsFollowLegacyDeclarationOrder() {
        RecordInvalidException ex = catchThrowableOfType(
                () -> commentService.create(new Comment(null, null, "")), RecordInvalidException.class);
        assertThat(ex.getErrors().asMap().keySet()).containsExactly("body", "user", "article");
    }
}
