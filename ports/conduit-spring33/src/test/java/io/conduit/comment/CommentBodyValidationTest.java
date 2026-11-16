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

/** RULE-016: Comment body required on creation (app/models/comment.rb:2). */
class CommentBodyValidationTest extends PostgresIntegrationTest {

    @Autowired
    CommentService commentService;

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

    @Test
    void blankCommentBodyIsRejected() {
        RecordInvalidException ex = catchThrowableOfType(
                () -> commentService.create(new Comment(fx.article, fx.author, " ")), RecordInvalidException.class);
        assertThat(ex).isNotNull();
        assertThat(ex.getErrors().on("body")).containsExactly("can't be blank");
        assertThat(count("comments")).isZero();
    }

    @Test
    void bodyIsNotRequiredAtTheStorageLevel() {
        // Only the create validation requires a body; the column is nullable (legacy gap kept).
        Comment saved = commentService.create(new Comment(fx.article, fx.author, "Nice"));
        jdbc.update("UPDATE comments SET body = NULL WHERE id = ?", saved.getId());
        assertThat(jdbc.queryForObject("SELECT body FROM comments WHERE id = ?", String.class, saved.getId())).isNull();
    }
}
