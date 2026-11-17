package io.conduit.user;

import io.conduit.article.Article;
import io.conduit.article.ArticleRepository;
import io.conduit.comment.Comment;
import io.conduit.comment.CommentRepository;
import io.conduit.common.RecordInvalidException;
import io.conduit.common.RecordValidator;
import io.conduit.common.ValidationErrors;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.Objects;
import java.util.Optional;

/**
 * Saves users with the legacy User model's validations (app/models/user.rb). A failed validation
 * throws {@link RecordInvalidException} and nothing is written.
 */
@Service
public class UserService {

    private final UserRepository users;
    private final RecordValidator validator;
    private final PasswordDigester digester;
    private final ArticleRepository articles;
    private final CommentRepository comments;

    public UserService(UserRepository users, RecordValidator validator, PasswordDigester digester,
                       ArticleRepository articles, CommentRepository comments) {
        this.users = users;
        this.validator = validator;
        this.digester = digester;
        this.articles = articles;
        this.comments = comments;
    }

    /**
     * Legacy {@code user.destroy} (RULE-033, design D4), in the legacy order, in one transaction:
     * <ol>
     *   <li>{@code has_many :articles, dependent: :destroy}: each article is destroyed through the
     *       entity lifecycle, which removes its articles_tags and articles_users join rows (legacy
     *       HABTM destroy). Article {@code has_many :comments} has no dependent option, so an
     *       article that still has comments (anyone's, including this user's own) trips the
     *       comments.article_id foreign key and the whole destroy rolls back, as in legacy.</li>
     *   <li>{@code has_many :comments, dependent: :destroy}: each of the user's comments.</li>
     *   <li>HABTM :following / :followers: the user's followers rows in both directions.</li>
     * </ol>
     * Favourites the user gave (articles_users rows naming the user) are not removed: legacy User
     * declares no association for them (RULE-033 open question, kept as legacy).
     */
    @Transactional
    public void destroy(Long id) {
        User user = users.findById(id).orElseThrow(() -> new IllegalArgumentException("Couldn't find User with 'id'=" + id));
        for (Article article : articles.findByUserOrderByIdAsc(user)) {
            articles.delete(article);
            articles.flush();
        }
        for (Comment comment : comments.findByUserOrderByIdAsc(user)) {
            comments.delete(comment);
        }
        comments.flush();
        users.deleteFollowerRowsOf(id);
        users.delete(user);
        users.flush();
    }

    /**
     * Legacy {@code User#follow} (RULE-034): adds {@code target} to the user's followed set unless
     * it is already there, so a repeated follow creates no duplicate. Self-follow is not guarded
     * (legacy; open question RULE-028/RULE-034).
     */
    @Transactional
    public void follow(User follower, User target) {
        if (!follows(follower, target)) {
            users.insertFollow(follower.getId(), target.getId());
        }
    }

    /** Legacy {@code User#unfollow} (RULE-034): removes {@code target} from the followed set. */
    @Transactional
    public void unfollow(User follower, User target) {
        users.deleteFollow(follower.getId(), target.getId());
    }

    /** Legacy {@code User#does_follow_another_user} (RULE-034): read from the stored relationship. */
    @Transactional(readOnly = true)
    public boolean follows(User follower, User target) {
        return users.existsFollow(follower.getId(), target.getId());
    }

    @Transactional(readOnly = true)
    public Optional<User> findByUsername(String username) {
        return users.findByUsername(username);
    }

    @Transactional(readOnly = true)
    public Optional<User> find(Long id) {
        return users.findById(id);
    }

    /** Creates a new user (legacy User#save on a new record). */
    @Transactional
    public User create(User user) {
        ValidationErrors errors = validate(user);
        // validates :email, :username, uniqueness: true, on: :create (case-sensitive, as in legacy)
        if (users.existsByEmail(user.getEmail())) {
            errors.add("email", ValidationErrors.TAKEN);
        }
        if (users.existsByUsername(user.getUsername())) {
            errors.add("username", ValidationErrors.TAKEN);
        }
        return save(user, errors);
    }

    /**
     * Saves changes to an existing user (legacy User#save on a persisted record). Uniqueness is
     * not re-validated on update (legacy `on: :create`, design D3); the unique indexes on email
     * and username still reject a duplicate at the storage level.
     */
    @Transactional
    public User update(User user) {
        ValidationErrors errors = validate(user);
        return save(user, errors);
    }

    private User save(User user, ValidationErrors errors) {
        if (!errors.isEmpty()) {
            throw new RecordInvalidException(errors);
        }
        // Only the one-way digest is persisted (RULE-048); the plaintext stays transient.
        if (user.isPasswordAssigned()) {
            user.setPasswordDigest(digester.digest(user.getPassword()));
            user.markPasswordDigested();
        }
        return users.saveAndFlush(user);
    }

    /** Validations in the legacy declaration order: has_secure_password, then presence. */
    private ValidationErrors validate(User user) {
        ValidationErrors errors = new ValidationErrors();
        // has_secure_password: password present, at most 72 characters, confirmation if given.
        validator.validateProperties(errors, user, "password");
        String confirmation = user.getPasswordConfirmation();
        String password = user.getPassword();
        if (confirmation != null && password != null && !password.isBlank()
                && !Objects.equals(password, confirmation)) {
            errors.add("password_confirmation", "doesn't match Password");
        }
        // validates :username, :email, :password, presence: true
        validator.validateProperties(errors, user, "username", "email", "password");
        return errors;
    }
}
