package io.conduit.api.controller;

import io.conduit.api.request.LoginRequest;
import io.conduit.api.response.LoginResponse;
import io.conduit.api.security.TokenService;
import io.conduit.core.model.User;
import io.conduit.core.service.UserService;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

/**
 * {@code POST /api/auth/login} (RULE-005): open, top-level email and password. A failure of any
 * kind (no body included) is the same 401, mapped by the exception advice.
 */
@RestController
public class AuthenticationController {

  private final UserService users;
  private final TokenService tokens;

  public AuthenticationController(UserService users, TokenService tokens) {
    this.users = users;
    this.tokens = tokens;
  }

  @PostMapping("/api/auth/login")
  public LoginResponse login(@RequestBody(required = false) LoginRequest request) {
    LoginRequest credentials = request == null ? new LoginRequest(null, null) : request;
    User user = users.login(credentials.email(), credentials.password());
    return LoginResponse.of(user, tokens.issue(user));
  }
}
