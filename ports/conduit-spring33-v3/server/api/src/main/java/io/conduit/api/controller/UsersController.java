package io.conduit.api.controller;

import io.conduit.api.request.RegisterUserRequest;
import io.conduit.api.response.UserResponse;
import io.conduit.core.error.ValidationException;
import io.conduit.core.model.User;
import io.conduit.core.service.UserService;
import jakarta.validation.Valid;
import java.net.URI;
import java.util.List;
import java.util.Map;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.support.ServletUriComponentsBuilder;

/**
 * {@code POST /api/users}, open sign-up (RULE-038): 201 with the public user and a Location, and no
 * token (the client logs in separately).
 */
@RestController
public class UsersController {

  private final UserService users;

  public UsersController(UserService users) {
    this.users = users;
  }

  @PostMapping("/api/users")
  public ResponseEntity<UserResponse> register(@Valid @RequestBody RegisterUserRequest request) {
    User user = users.register(request.user().toNewUser());
    URI location =
        ServletUriComponentsBuilder.fromCurrentRequestUri()
            .path("/{id}")
            .buildAndExpand(user.getId())
            .toUri();
    return ResponseEntity.created(location).body(UserResponse.of(user));
  }

  /**
   * Sign-up is the one endpoint whose 422 wraps the field map in {@code errors}; everywhere else
   * the map is the body (the advice's shape).
   */
  @ExceptionHandler(ValidationException.class)
  ResponseEntity<Map<String, Map<String, List<String>>>> invalid(ValidationException e) {
    return ResponseEntity.unprocessableEntity().body(Map.of("errors", e.errors()));
  }
}
