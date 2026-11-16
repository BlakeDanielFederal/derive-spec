package io.conduit.comment;

import io.conduit.common.RecordInvalidException;
import io.conduit.common.RecordValidator;
import io.conduit.common.RubyInteger;
import io.conduit.common.ValidationErrors;
import io.conduit.user.User;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.Optional;

/**
 * Saves comments with the legacy Comment model's validations (app/models/comment.rb). A failed
 * validation throws {@link RecordInvalidException} and nothing is written.
 */
@Service
public class CommentService {

    private final CommentRepository comments;
    private final RecordValidator validator;

    public CommentService(CommentRepository comments, RecordValidator validator) {
        this.comments = comments;
        this.validator = validator;
    }

    /**
     * Legacy {@code @current_user.comments.destroy(params[:id])} (RULE-024): the id (cast like an
     * ActiveRecord integer, {@code "7abc"} is 7) is looked up among the user's own comments only.
     * False when it is not there (legacy RecordNotFound); nothing is deleted then.
     */
    @Transactional
    public boolean destroyOwn(User user, String id) {
        Optional<Comment> own = RubyInteger.toI(id).flatMap(n -> comments.findByIdAndUser(n, user));
        own.ifPresent(comments::delete);
        comments.flush();
        return own.isPresent();
    }

    /** Legacy Comment#save on a new record. */
    @Transactional
    public Comment create(Comment comment) {
        ValidationErrors errors = new ValidationErrors();
        // validates :body, presence: true, on: :create
        validator.validateProperties(errors, comment, "body");
        // belongs_to :user / belongs_to :article (required by default under load_defaults 7.0)
        if (comment.getUser() == null) {
            errors.add("user", ValidationErrors.MUST_EXIST);
        }
        if (comment.getArticle() == null) {
            errors.add("article", ValidationErrors.MUST_EXIST);
        }
        if (!errors.isEmpty()) {
            throw new RecordInvalidException(errors);
        }
        return comments.saveAndFlush(comment);
    }
}
