package io.conduit.api.security;

import io.conduit.api.error.ErrorBodies;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.web.AuthenticationEntryPoint;

/**
 * Answers an unauthenticated request with the legacy 401 body {@code {"errors":"Unauthorized"}}.
 *
 * <p>A request that matches no route answers 404 instead, as legacy does: its router rejects an
 * unknown path (or an unknown method on a known path) before any authentication runs.
 */
public class LegacyAuthenticationEntryPoint implements AuthenticationEntryPoint {

  private final RouteLookup routes;

  public LegacyAuthenticationEntryPoint(RouteLookup routes) {
    this.routes = routes;
  }

  @Override
  public void commence(
      HttpServletRequest request, HttpServletResponse response, AuthenticationException exception)
      throws IOException {
    if (!routes.exists(request)) {
      ErrorBodies.write(response, HttpStatus.NOT_FOUND, ErrorBodies.notFoundJson());
      return;
    }
    response.setStatus(HttpStatus.UNAUTHORIZED.value());
    response.setContentType(MediaType.APPLICATION_JSON_VALUE);
    response.getWriter().write(ErrorBodies.unauthorizedJson());
  }
}
