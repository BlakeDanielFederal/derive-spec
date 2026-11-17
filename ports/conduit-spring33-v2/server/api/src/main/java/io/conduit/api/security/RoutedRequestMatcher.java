package io.conduit.api.security;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.security.web.util.matcher.RequestMatcher;
import org.springframework.web.HttpRequestMethodNotSupportedException;
import org.springframework.web.servlet.handler.HandlerMappingIntrospector;

/**
 * Matches requests that a controller handles (path and method). A request no controller handles is
 * left to Spring MVC, which answers it as an unknown route; legacy answers those 404 whether or not
 * a token is sent. A lookup that fails for any other reason counts as routed, so it stays
 * protected.
 */
public class RoutedRequestMatcher implements RequestMatcher {

  private final HandlerMappingIntrospector introspector;

  public RoutedRequestMatcher(HandlerMappingIntrospector introspector) {
    this.introspector = introspector;
  }

  @Override
  public boolean matches(HttpServletRequest request) {
    try {
      return introspector.getMatchableHandlerMapping(request) != null;
    } catch (HttpRequestMethodNotSupportedException e) {
      return false;
    } catch (Exception e) {
      return true;
    }
  }
}
