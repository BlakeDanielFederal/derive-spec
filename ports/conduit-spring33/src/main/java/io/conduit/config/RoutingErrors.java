package io.conduit.config;

import jakarta.servlet.http.HttpServletResponse;
import org.springframework.web.HttpRequestMethodNotSupportedException;
import org.springframework.web.bind.annotation.ControllerAdvice;
import org.springframework.web.bind.annotation.ExceptionHandler;

import java.io.IOException;

/**
 * Rails routing has no 405: a path that is routed for other verbs only is simply unrouted
 * (ActionController::RoutingError, 404), e.g. GET /api/articles/:slug/favorite.
 */
@ControllerAdvice
public class RoutingErrors {

    @ExceptionHandler(HttpRequestMethodNotSupportedException.class)
    public void methodNotRouted(HttpServletResponse response) throws IOException {
        response.sendError(HttpServletResponse.SC_NOT_FOUND);
    }
}
