package io.conduit.auth;

import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

/**
 * Opts a controller, or one handler method, out of the default-on authorization step (legacy
 * {@code skip_before_action :authorize_request} / {@code only: [...]}, RULE-054, design D2).
 *
 * <p>On a class it exempts every handler of that controller (legacy TagsController,
 * AuthenticationController); on a method it exempts that action only (legacy
 * {@code only: [:create]} in UsersController, {@code only: [:show]} in ProfilesController).
 * Every handler without it requires a valid token: a forgotten opt-out fails closed.
 */
@Documented
@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.TYPE, ElementType.METHOD})
public @interface SkipAuthorization {
}
