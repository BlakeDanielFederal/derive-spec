package io.conduit.api.controller;

import io.conduit.api.error.LoginFailedException;
import io.conduit.api.request.LoginRequest;
import io.conduit.api.response.LoginResponse;
import io.conduit.api.security.TokenService;
import io.conduit.core.service.UserService;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

/** Credential login (RULE-005, RULE-053). */
@RestController
public class AuthController {

  private final UserService users;
  private final TokenService tokens;

  public AuthController(UserService users, TokenService tokens) {
    this.users = users;
    this.tokens = tokens;
  }

  /** Missing credentials fail like wrong ones: 401 {@code {"error":"Unauthorized"}}. */
  @PostMapping("/api/auth/login")
  public LoginResponse login(@RequestBody(required = false) LoginRequest request) {
    if (request == null) {
      throw new LoginFailedException();
    }
    return users
        .authenticate(request.email(), request.password())
        .map(user -> LoginResponse.of(user, tokens.issue(user.getId())))
        .orElseThrow(LoginFailedException::new);
  }
}
