package io.conduit.api.security;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.web.HttpRequestMethodNotSupportedException;
import org.springframework.web.servlet.mvc.method.annotation.RequestMappingHandlerMapping;
import org.springframework.web.util.ServletRequestPathUtils;

/** Tells whether a request matches one of the application's controller routes (path and method). */
public class RouteLookup {

  private final RequestMappingHandlerMapping mapping;

  public RouteLookup(RequestMappingHandlerMapping mapping) {
    this.mapping = mapping;
  }

  public boolean exists(HttpServletRequest request) {
    boolean parsedHere = !ServletRequestPathUtils.hasParsedRequestPath(request);
    if (parsedHere) {
      ServletRequestPathUtils.parseAndCache(request);
    }
    try {
      return mapping.getHandler(request) != null;
    } catch (HttpRequestMethodNotSupportedException e) {
      return false;
    } catch (Exception e) {
      // The path and method matched; another condition (media type, params) did not.
      return true;
    } finally {
      if (parsedHere) {
        ServletRequestPathUtils.clearParsedRequestPath(request);
      }
    }
  }
}
