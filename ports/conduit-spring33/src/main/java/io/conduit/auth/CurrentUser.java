package io.conduit.auth;

import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

/**
 * Injects the authenticated user (legacy {@code @current_user}) into a handler parameter of type
 * {@link io.conduit.user.User}. It is {@code null} on handlers marked {@link SkipAuthorization}
 * (legacy leaves {@code @current_user} nil there).
 */
@Documented
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.PARAMETER)
public @interface CurrentUser {
}
