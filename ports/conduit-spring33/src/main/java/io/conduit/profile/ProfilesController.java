package io.conduit.profile;

import io.conduit.auth.CurrentUser;
import io.conduit.auth.SkipAuthorization;
import io.conduit.common.LegacyServerError;
import io.conduit.user.User;
import io.conduit.user.UserService;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.LinkedHashMap;
import java.util.Map;

/**
 * Legacy ProfilesController (app/controllers/profiles_controller.rb) on the routes of
 * config/routes.rb:19-23. The {@code scope :profiles} block adds no path segment, so the
 * addresses are {@code /api/profiles/:username[/follow]} (RULE-037). Each also takes Rails'
 * optional {@code .:format} suffix; a username segment never contains a dot.
 *
 * <p>Legacy quirks kept (keep-by-default, design D4/D5): an unknown username raises (500) in
 * every action, self-follow is not guarded, and show always reports {@code following: false}
 * because it skips authorization and never loads the viewer (RULE-068).
 */
@RestController
public class ProfilesController {

    private static final String PROFILE = "/api/profiles/{username:[^.]+}";

    private final UserService users;

    public ProfilesController(UserService users) {
        this.users = users;
    }

    /** GET /api/profiles/:username (profiles#show; skips authorization). */
    @SkipAuthorization
    @GetMapping({PROFILE, PROFILE + ".{format:[^.]+}"})
    public Map<String, Object> show(@PathVariable String username) {
        return render(target(username), false);
    }

    /** POST /api/profiles/:username/follow (profiles#follow), RULE-028. */
    @PostMapping({PROFILE + "/follow", PROFILE + "/follow.{format:[^.]+}"})
    public Map<String, Object> follow(@CurrentUser User currentUser, @PathVariable String username) {
        User target = users.findByUsername(username)
                // following << nil raises before anything is written
                .orElseThrow(() -> new LegacyServerError("User(#...) expected, got nil which is an instance of NilClass"));
        users.follow(currentUser, target);
        return render(target, users.follows(currentUser, target));
    }

    /** DELETE /api/profiles/:username/follow (profiles#unfollow), RULE-028. */
    @DeleteMapping({PROFILE + "/follow", PROFILE + "/follow.{format:[^.]+}"})
    public Map<String, Object> unfollow(@CurrentUser User currentUser, @PathVariable String username) {
        User target = target(username);
        users.unfollow(currentUser, target);
        return render(target, users.follows(currentUser, target));
    }

    /** Legacy {@code set_user_by_params} + {@code @user.username} on a nil user. */
    private User target(String username) {
        return users.findByUsername(username).orElseThrow(() -> LegacyServerError.nilReceiver("username"));
    }

    /** Legacy {@code render_profile}: username, bio, image, following, in that order. */
    static Map<String, Object> render(User user, boolean following) {
        Map<String, Object> profile = new LinkedHashMap<>();
        profile.put("username", user.getUsername());
        profile.put("bio", user.getBio());
        profile.put("image", user.getImage());
        profile.put("following", following);
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("profile", profile);
        return out;
    }
}
