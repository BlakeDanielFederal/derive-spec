package io.conduit.api.controller;

import io.conduit.api.request.UpdateUserRequest;
import io.conduit.api.response.UserResponse;
import io.conduit.core.model.User;
import io.conduit.core.service.UserService;
import jakarta.validation.Valid;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

/**
 * The authenticated user's own account: {@code GET /api/user} (RULE-043) and {@code PUT /api/user}
 * (RULE-016). The target is always the token's user; no id is taken from the request.
 *
 * <p>API note (legacy contract, pending SME confirmation): every update must send the password, and
 * an update failing validation answers 422 with the bare field map, e.g. {@code {"password":["can't
 * be blank"]}}, without the {@code errors} envelope that sign-up uses.
 */
@RestController
public class CurrentUserController {

  private final UserService users;

  public CurrentUserController(UserService users) {
    this.users = users;
  }

  @GetMapping("/api/user")
  public UserResponse current(@AuthenticationPrincipal User user) {
    return UserResponse.of(user);
  }

  @PutMapping("/api/user")
  public UserResponse update(
      @AuthenticationPrincipal User user, @Valid @RequestBody UpdateUserRequest request) {
    return UserResponse.of(users.update(user.getId(), request.user().toChanges()));
  }
}
