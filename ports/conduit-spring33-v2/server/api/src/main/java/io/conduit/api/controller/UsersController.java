package io.conduit.api.controller;

import io.conduit.api.request.RegisterUserRequest;
import io.conduit.api.request.UserParams;
import io.conduit.api.response.UserResponse;
import io.conduit.core.service.UserRegistration;
import io.conduit.core.service.UserService;
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

/**
 * Registration (RULE-027, RULE-054). Legacy routes only create and show on the users resource and
 * has no show action, so nothing else is mapped: other requests get 404.
 */
@RestController
public class UsersController {

  private final UserService users;

  public UsersController(UserService users) {
    this.users = users;
  }

  /** 201 with the user and no token; 422 {@code {"errors": {...}}} when a rule fails. */
  @PostMapping("/api/users")
  @ResponseStatus(HttpStatus.CREATED)
  public UserResponse register(@Valid @RequestBody RegisterUserRequest request) {
    UserParams user = request.user();
    return UserResponse.of(
        users.register(
            new UserRegistration(
                user.username(), user.email(), user.password(), null, user.image(), user.bio())));
  }
}
