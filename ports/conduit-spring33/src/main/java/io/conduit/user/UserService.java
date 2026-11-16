package io.conduit.user;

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

    public UserService(UserRepository users, RecordValidator validator, PasswordDigester digester) {
        this.users = users;
        this.validator = validator;
        this.digester = digester;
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
