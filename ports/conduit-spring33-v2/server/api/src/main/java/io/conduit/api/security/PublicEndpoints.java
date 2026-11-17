package io.conduit.api.security;

import org.springframework.http.HttpMethod;
import org.springframework.security.web.util.matcher.AntPathRequestMatcher;
import org.springframework.security.web.util.matcher.OrRequestMatcher;
import org.springframework.security.web.util.matcher.RequestMatcher;

/**
 * The routes legacy leaves open (RULE-049): login, registration, profile show and the tag list
 * (also at the root-level {@code /tags}, RULE-052). Every other routed request needs a token.
 */
public final class PublicEndpoints {

  public static final RequestMatcher MATCHER =
      new OrRequestMatcher(
          AntPathRequestMatcher.antMatcher(HttpMethod.POST, "/api/auth/login"),
          AntPathRequestMatcher.antMatcher(HttpMethod.POST, "/api/users"),
          AntPathRequestMatcher.antMatcher(HttpMethod.GET, "/api/profiles/*"),
          AntPathRequestMatcher.antMatcher(HttpMethod.GET, "/api/tags"),
          AntPathRequestMatcher.antMatcher(HttpMethod.GET, "/tags"));

  private PublicEndpoints() {}
}
