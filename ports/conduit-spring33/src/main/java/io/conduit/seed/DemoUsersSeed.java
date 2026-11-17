package io.conduit.seed;

import io.conduit.common.RecordInvalidException;
import io.conduit.user.User;
import io.conduit.user.UserRepository;
import io.conduit.user.UserService;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

import java.util.List;

/**
 * Demo seed data (legacy db/seeds.rb, RULE-045): three users sharing one demo password.
 *
 * <p>WARNING: the demo password below is public demo data. It is NOT for real environments and
 * this component only exists under the dev and test profiles, never under production.
 *
 * <p>Idempotent: a demo user whose username or email already exists is skipped, and a demo user
 * that fails validation is skipped silently, as legacy {@code User.create} did.
 */
@Component
@Profile(DemoUsersSeed.PROFILES)
public class DemoUsersSeed {

    /** dev or test, and never together with a production profile. */
    static final String PROFILES = "(dev | test) & !(prod | production)";

    /** Demo-only password (legacy seeds.rb). Not for real environments. */
    static final String DEMO_PASSWORD = "secret";

    record DemoUser(String username, String email) {
    }

    static final List<DemoUser> DEMO_USERS = List.of(
            new DemoUser("John", "john@email.com"),
            new DemoUser("Steve", "steve@email.com"),
            new DemoUser("Jenna", "jenna@email.com"));

    private static final Logger log = LoggerFactory.getLogger(DemoUsersSeed.class);

    private final UserRepository users;
    private final UserService userService;

    public DemoUsersSeed(UserRepository users, UserService userService) {
        this.users = users;
        this.userService = userService;
    }

    public void run() {
        for (DemoUser demo : DEMO_USERS) {
            if (users.existsByUsername(demo.username()) || users.existsByEmail(demo.email())) {
                continue;
            }
            try {
                userService.create(new User(demo.username(), demo.email(), DEMO_PASSWORD));
            } catch (RecordInvalidException skipped) {
                log.debug("Demo user {} skipped: {}", demo.username(), skipped.getErrors());
            }
        }
    }
}
