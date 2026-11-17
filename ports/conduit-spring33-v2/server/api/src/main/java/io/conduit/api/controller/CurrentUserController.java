package io.conduit.api.controller;

import io.conduit.api.request.UpdateUserRequest;
import io.conduit.api.request.UserParams;
import io.conduit.api.response.UserResponse;
import io.conduit.core.error.ValidationException;
import io.conduit.core.model.User;
import io.conduit.core.service.UserService;
import io.conduit.core.service.UserUpdate;
import jakarta.validation.Valid;
import java.util.List;
import java.util.Map;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

/**
 * The authenticated user's own account (RULE-026, RULE-055): GET and PUT /api/user only. The update
 * has no id, so it can only change the caller's account.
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

  /** Legacy requires the password on every update; without it the answer is 422. */
  @PutMapping("/api/user")
  public UserResponse update(
      @AuthenticationPrincipal User user, @Valid @RequestBody UpdateUserRequest request) {
    UserParams params = request.user();
    return UserResponse.of(
        users.update(
            user.getId(),
            new UserUpdate(
                params.username(),
                params.email(),
                params.password(),
                params.image(),
                params.bio())));
  }

  /**
   * A failed update answers 422 with the bare field map, {@code {"password": ["can't be blank"]}},
   * not wrapped in {@code errors} as on registration: that is the legacy contract of this route.
   */
  @ExceptionHandler(ValidationException.class)
  ResponseEntity<Map<String, List<String>>> invalidUpdate(ValidationException e) {
    return ResponseEntity.unprocessableEntity().body(e.getErrors());
  }
}
